"""Task loading and freezing.

A task is authored as ``tasks/<id>.yaml`` (prompt, fact, carrier anchors, checker
patterns). ``freeze`` validates it in Docker and writes ``tasks/frozen/<id>.json``
with the SWE-bench style fields: base_commit, patch, test_patch, FAIL_TO_PASS,
PASS_TO_PASS.

Usage: tasks.py freeze [<task id> ...]
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"
FROZEN = TASKS / "frozen"
REPOS = ROOT / "repos"

sys.path.insert(0, str(ROOT))
from bench.sandbox import test_results  # noqa: E402


def git(repo: Path, *args: str, input: str | None = None) -> str:
    out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, input=input)
    if out.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {out.stderr.strip()}")
    return out.stdout


TEST_DIRS = {"tests", "test", "testing"}
NON_SOURCE_DIRS = {"docs", "doc", "tools", "benchmarks", "benchmarking", "scripts", "examples", "fuzzing", "sphinx", "contrib"}


def is_test(path: str) -> bool:
    p = Path(path)
    if p.suffix != ".py":
        return False
    return (bool(set(p.parts[:-1]) & TEST_DIRS) or "test" in p.parts[0] or p.name.startswith("test_")
            or p.name.endswith("_test.py") or p.name == "conftest.py")


def is_source(path: str) -> bool:
    p = Path(path)
    return p.suffix == ".py" and not is_test(path) and len(p.parts) > 1 and p.parts[0] not in NON_SOURCE_DIRS


def export(repo: str, commit: str, dest: Path) -> None:
    """Write the tree of ``commit`` into ``dest`` with no git metadata."""
    dest.mkdir(parents=True, exist_ok=True)
    archive = subprocess.run(["git", "-C", str(REPOS / repo), "archive", commit], capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive.stdout, check=True)


def apply_patch(workdir: Path, patch: str, context: int | None = None) -> None:
    extra = [f"-C{context}"] if context is not None else []
    out = subprocess.run(["git", "apply", "--whitespace=nowarn", *extra, "-"], cwd=workdir, input=patch,
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"patch does not apply: {out.stderr.strip()}")


def load_yaml(task_id: str) -> dict:
    return yaml.safe_load((TASKS / f"{task_id}.yaml").read_text())


def load(task_id: str) -> dict:
    """Authored YAML merged with the frozen validation record."""
    return {**load_yaml(task_id), **json.loads((FROZEN / f"{task_id}.json").read_text())}


def all_ids() -> list[str]:
    return sorted(p.stem for p in TASKS.glob("*.yaml"))


def validate_commit(repo: str, commit: str, reps: int = 3) -> dict:
    """Split a fix commit and check it in Docker. Raises RuntimeError if it is not a usable task."""
    repo_dir = REPOS / repo
    commit = git(repo_dir, "rev-parse", commit).strip()
    base = git(repo_dir, "rev-parse", f"{commit}^").strip()
    files = [f for f in git(repo_dir, "show", "--name-only", "--format=", commit).split("\n") if f]
    tests = [f for f in files if is_test(f)]
    source = [f for f in files if is_source(f)]
    if not tests or not source:
        raise RuntimeError("needs both source and test changes")
    test_patch = git(repo_dir, "diff", base, commit, "--", *tests)
    patch = git(repo_dir, "diff", base, commit, "--", *source)
    run_files = [f for f in tests if Path(f).name != "conftest.py" and Path(f).name != "__init__.py"]

    (ROOT / "scratch").mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="drift-validate-", dir=ROOT / "scratch"))
    try:
        export(repo, base, work)
        apply_patch(work, test_patch)
        run_files = [f for f in run_files if (work / f).exists()]
        before = [test_results(repo, work, run_files) for _ in range(reps)]
        apply_patch(work, patch)
        after = [test_results(repo, work, run_files) for _ in range(reps)]
    finally:
        shutil.rmtree(work, ignore_errors=True)

    if "__collection__" in after[0]:
        raise RuntimeError(f"tests do not collect with the gold patch: {after[0].get('__tail__')}")
    ids = sorted(set().union(*after))
    flaky = [t for t in ids if len({r.get(t) for r in before}) > 1 or len({r.get(t) for r in after}) > 1]
    no_collect = "__collection__" in before[0]
    f2p = [t for t in ids if t not in flaky and after[0][t] == "PASSED"
           and (no_collect or before[0].get(t) in ("FAILED", "ERROR", None))]
    p2p = [t for t in ids if t not in flaky and after[0][t] == "PASSED" and before[0].get(t) == "PASSED"]
    bad = [t for t in ids if after[0][t] in ("FAILED", "ERROR")]
    if flaky or bad or not f2p:
        raise RuntimeError(f"not valid: flaky={flaky[:3]} failing_after={bad[:3]} f2p={len(f2p)}")
    return {"base_commit": base, "fix_commit": commit, "test_files": run_files, "source_files": source,
            "patch": patch, "test_patch": test_patch, "FAIL_TO_PASS": f2p, "PASS_TO_PASS": p2p}


def freeze(task_id: str, reps: int = 3) -> dict:
    spec = load_yaml(task_id)
    try:
        record = validate_commit(spec["repo"], spec["commit"], reps)
    except RuntimeError as ex:
        raise RuntimeError(f"{task_id}: {ex}") from ex
    record["licence"] = spec.get("licence")
    FROZEN.mkdir(parents=True, exist_ok=True)
    (FROZEN / f"{task_id}.json").write_text(json.dumps(record, indent=1))
    return record


def screen(repo: str, commits: list[str]) -> None:
    """Quick check of candidate commits (one repetition), results to tasks/candidates/<repo>.docker.json."""
    out = []
    for c in commits:
        subject = git(REPOS / repo, "log", "-1", "--format=%s", c).strip()[:70]
        try:
            r = validate_commit(repo, c, reps=1)
            lines = sum(1 for l in r["patch"].splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---")))
            print(f"OK   {c} src={lines:>3} f2p={len(r['FAIL_TO_PASS']):>2} p2p={len(r['PASS_TO_PASS']):>4} | {subject}", flush=True)
            out.append({"commit": c, "subject": subject, **r})
        except RuntimeError as ex:
            print(f"DROP {c} | {subject} [{str(ex)[:160]}]", flush=True)
    (TASKS / "candidates").mkdir(exist_ok=True)
    (TASKS / "candidates" / f"{repo}.docker.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "screen":
        screen(sys.argv[2], sys.argv[3:])
        sys.exit(0)
    if len(sys.argv) < 2 or sys.argv[1] != "freeze":
        sys.exit(__doc__)
    for tid in sys.argv[2:] or all_ids():
        r = freeze(tid)
        print(f"{tid}: base={r['base_commit'][:8]} f2p={len(r['FAIL_TO_PASS'])} p2p={len(r['PASS_TO_PASS'])}", flush=True)
