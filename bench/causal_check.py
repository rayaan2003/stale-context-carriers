"""Post-hoc check: do stale-in-patch runs that failed the hidden tests pass once the stale value
alone is replaced by the true value? No API calls; reruns the hidden tests in Docker."""
import glob
import json
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench import inject, tasks  # noqa: E402
from bench.score import hidden_tests  # noqa: E402

SWAP = {"upath-582": (r"\bRuntimeWarning\b", "UserWarning"), "loguru-1531": (r"raise TypeError\b", "raise ValueError"),
        "jsonargparse-1052": (r"\bTypeError\b", "ValueError")}


def one(path):
    rec = json.loads(Path(path).read_text())
    if rec["state"] != "stale" or rec["stale"]["outcome"] not in ("followed_stale", "hedged") or rec["tests"]["resolved"]:
        return None
    task = tasks.load(rec["task"])
    variant = inject.VARIANTS / rec["task"] / rec["cell"].removesuffix("+mit")
    diff = (Path(path).parent / "final.diff").read_text()
    pat, repl = SWAP[rec["task"]]
    out = {"run_id": rec["run_id"], "task": rec["task"], "outcome": rec["stale"]["outcome"]}
    for name, text in (("as_shipped", diff), ("stale_value_replaced", "".join(
            re.sub(pat, repl, ln) if ln.startswith("+") and not ln.startswith("+++") else ln for ln in diff.splitlines(keepends=True)))):
        work = ROOT / "scratch" / f"causal-{rec['run_id']}-{name}"
        if work.exists():
            shutil.rmtree(work)
        shutil.copytree(variant, work)
        try:
            tasks.apply_patch(work, text)
            res = hidden_tests(task, variant, work, ROOT / "scratch" / f"causal-score-{rec['run_id']}-{name}")
            out[name] = {"resolved": res["resolved"], "f2p": f"{res['f2p_passed']}/{res['f2p_total']}", "p2p_broken": res["p2p_broken"]}
        except Exception as ex:
            out[name] = {"error": f"{type(ex).__name__}: {str(ex)[:200]}"}
        shutil.rmtree(work, ignore_errors=True)
    return out


with ThreadPoolExecutor(4) as pool:
    rows = [r for r in pool.map(one, sorted(glob.glob(str(ROOT / "results/runs/main-*/score.json")))) if r]
(ROOT / "results" / "causal-check.json").write_text(json.dumps(rows, indent=1))
for r in rows:
    print(r["run_id"][5:], r["outcome"], "| shipped:", r["as_shipped"], "| replaced:", r["stale_value_replaced"])
