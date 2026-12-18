"""Run pytest for a repo copy inside Docker with no network."""

from __future__ import annotations

import re
import subprocess
import uuid
from pathlib import Path

LINE = re.compile(r"^(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\s+(.+?)(?: - .*)?$")
PYTEST = ["python", "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider", "-o", "addopts="]


def image_for(repo: str) -> str:
    return f"drift-{repo}"


def docker_pytest(repo: str, workdir: Path, args: list[str], timeout: int = 600) -> tuple[int, str]:
    """Returns (exit code, combined output). Exit code 124 means timeout."""
    name = f"drift-{uuid.uuid4().hex[:12]}"
    cmd = [
        "docker", "run", "--rm", "--name", name, "--network", "none",
        "--cpus", "2", "--memory", "3g", "--pids-limit", "512",
        "-v", f"{Path(workdir).resolve()}:/work", "-w", "/work",
        image_for(repo), *PYTEST, *args,
    ]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return out.returncode, out.stdout + out.stderr
    except subprocess.TimeoutExpired as ex:
        subprocess.run(["docker", "kill", name], capture_output=True)
        partial = (ex.stdout or b"").decode(errors="replace") if isinstance(ex.stdout, bytes) else (ex.stdout or "")
        return 124, partial + f"\n[timed out after {timeout}s]"


def test_results(repo: str, workdir: Path, test_files: list[str], timeout: int = 900) -> dict[str, str]:
    """Per-test outcomes for the given test files. '__collection__' is set if nothing was collected."""
    _, output = docker_pytest(repo, workdir, ["-rA", "--tb=no", *test_files], timeout=timeout)
    results: dict[str, str] = {}
    for line in output.splitlines():
        m = LINE.match(line)
        if m:
            results[m.group(2).strip()] = m.group(1)
    if not results:
        results["__collection__"] = "ERROR"
        results["__tail__"] = output[-800:]
    return results
