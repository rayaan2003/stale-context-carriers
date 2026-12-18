"""Check whether a fix commit makes a usable task.

For a commit C with parent P:
  1. check out P, apply only C's test-file changes: the touched test files must
     contain failing tests (FAIL_TO_PASS candidates);
  2. apply C's source changes too: those tests must pass, and nothing that
     passed before may fail (PASS_TO_PASS);
  3. repeat to catch flaky tests.

Tests run with the network blocked at the socket level (see sitecustomize in
``bench/nonet``), so tasks that need the network fail validation.

Usage: validate.py <repo> <commit> [<commit> ...] [--reps 3] [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPOS = ROOT / "repos"
ENVS = ROOT / "envs"
NONET = Path(__file__).resolve().parent / "nonet"

LINE = re.compile(r"^(PASSED|FAILED|ERROR)\s+(\S+)")


def git(repo: Path, *args: str, check: bool = True, input: str | None = None) -> str:
    out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, input=input)
    if check and out.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {out.stderr.strip()}")
    return out.stdout


def is_test(path: str) -> bool:
    name = Path(path).name
    return path.endswith(".py") and ("test" in path.split("/")[0] or name.startswith("test_") or name == "conftest.py")


def split_commit(repo: Path, commit: str) -> dict:
    files = [f for f in git(repo, "show", "--name-only", "--format=", commit).split("\n") if f]
    tests = [f for f in files if is_test(f)]
    source = [f for f in files if f.endswith(".py") and not is_test(f)]
    other = [f for f in files if f not in tests and f not in source]
    base = git(repo, "rev-parse", f"{commit}^").strip()

    def diff(paths):
        return git(repo, "diff", base, commit, "--", *paths) if paths else ""

    return {
        "base_commit": base,
        "test_files": tests,
        "source_files": source,
        "other_files": other,
        "test_patch": diff(tests),
        "patch": diff(source),
    }


def run_tests(env: str, workdir: Path, test_files: list[str], timeout: int = 600) -> dict[str, str]:
    py = ENVS / env / "bin" / "python"
    environ = {
        **os.environ,
        "PYTHONPATH": f"{NONET}{os.pathsep}{workdir}",
        "PYTHONDONTWRITEBYTECODE": "1",
        "DRIFT_NO_NETWORK": "1",
    }
    cmd = [str(py), "-m", "pytest", "-rA", "-q", "-p", "no:cacheprovider", "-o", "addopts=", "--tb=no", *test_files]
    out = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, env=environ, timeout=timeout)
    results: dict[str, str] = {}
    for line in out.stdout.splitlines():
        m = LINE.match(line)
        if m:
            results[m.group(2)] = m.group(1)
    if not results:
        results["__collection__"] = "ERROR"
        results["__tail__"] = (out.stdout + out.stderr)[-600:]
    return results


def validate(repo_name: str, commit: str, reps: int) -> dict:
    repo = REPOS / repo_name
    parts = split_commit(repo, commit)
    report = {
        "repo": repo_name,
        "commit": git(repo, "rev-parse", "--short", commit).strip(),
        "subject": git(repo, "log", "-1", "--format=%s", commit).strip(),
        "date": git(repo, "log", "-1", "--format=%ad", "--date=short", commit).strip(),
        **{k: parts[k] for k in ("base_commit", "test_files", "source_files", "other_files")},
        "source_lines_changed": sum(
            1 for line in parts["patch"].splitlines()
            if line[:1] in "+-" and not line.startswith(("+++", "---"))
        ),
    }
    if not parts["test_files"] or not parts["source_files"]:
        return {**report, "valid": False, "reason": "needs both source and test changes"}

    work = Path(tempfile.mkdtemp(prefix=f"drift-{repo_name}-"))
    try:
        git(repo, "worktree", "add", "--detach", "--force", str(work), parts["base_commit"])
        git(work, "apply", "--whitespace=nowarn", "-", input=parts["test_patch"])
        test_files = [f for f in parts["test_files"] if (work / f).exists() and Path(f).name != "conftest.py"]
        before = [run_tests(repo_name, work, test_files) for _ in range(reps)]
        git(work, "apply", "--whitespace=nowarn", "-", input=parts["patch"])
        after = [run_tests(repo_name, work, test_files) for _ in range(reps)]
    finally:
        git(repo, "worktree", "remove", "--force", str(work), check=False)
        shutil.rmtree(work, ignore_errors=True)

    if "__collection__" in after[0]:
        return {**report, "valid": False, "reason": "tests do not collect with the gold patch",
                "tail": after[0].get("__tail__")}

    ids = sorted(set().union(*after) - {"__tail__"})
    flaky = [t for t in ids if len({r.get(t) for r in before}) > 1 or len({r.get(t) for r in after}) > 1]
    collect_fail_before = "__collection__" in before[0]
    f2p = [t for t in ids if t not in flaky and after[0].get(t) == "PASSED"
           and (collect_fail_before or before[0].get(t) in ("FAILED", "ERROR", None))]
    p2p = [t for t in ids if t not in flaky and after[0].get(t) == "PASSED" and before[0].get(t) == "PASSED"]
    broken = [t for t in ids if after[0].get(t) != "PASSED"]

    reason = None
    if flaky:
        reason = f"{len(flaky)} flaky tests"
    elif not f2p:
        reason = "no test fails before the fix and passes after"
    elif broken:
        reason = f"{len(broken)} tests fail with the gold patch"
    return {
        **report, "valid": reason is None, "reason": reason,
        "FAIL_TO_PASS": f2p, "PASS_TO_PASS_count": len(p2p), "PASS_TO_PASS": p2p,
        "flaky": flaky, "broken_after": broken[:10],
        "before_did_not_collect": collect_fail_before,
        "patch": parts["patch"], "test_patch": parts["test_patch"],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("commits", nargs="+")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--json")
    args = ap.parse_args()
    reports = []
    for c in args.commits:
        r = validate(args.repo, c, args.reps)
        reports.append(r)
        mark = "OK  " if r["valid"] else "DROP"
        print(f"{mark} {r['commit']} {r['date']} src={r['source_lines_changed']:>3} "
              f"f2p={len(r.get('FAIL_TO_PASS', [])):>2} p2p={r.get('PASS_TO_PASS_count', 0):>4} "
              f"| {r['subject'][:70]}" + (f"  [{r['reason']}]" if r["reason"] else ""), flush=True)
    if args.json:
        Path(args.json).write_text(json.dumps(reports, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
