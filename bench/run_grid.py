"""Run a grid of (model, task, cell, replicate) and score each run.

Resumable: a run with a score.json is skipped. Every API call goes through the
spend ledger; the batch is refused if its projected cost would pass the cap.

Usage:
  run_grid.py --phase pilot --model claude-haiku-5-5 --est 0.05 --cap 10 [--cells ...] [--tasks ...]
  run_grid.py --mock gold        dry run: a scripted fake model applies the reference patch, no API calls
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agents.cost import PRICES, BudgetExceeded, Ledger, RunMeter  # noqa: E402
from agents.harness import MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS, Workspace, make_client, run_agent  # noqa: E402
from bench import inject, tasks  # noqa: E402
from bench.score import score  # noqa: E402

SHORT = {"claude-haiku-5-5": "haiku", "claude-sonnet-5-5": "sonnet", "claude-opus-5-5": "opus"}
MAX_RUN_COST = {"claude-haiku-5-5": 0.40, "claude-sonnet-5-5": 3.00, "claude-opus-5-5": 6.00}
print_lock = threading.Lock()


# ------------------------------------------------------------------ mock client (dry runs)

class MockClient:
    """Scripted model: look around, apply the reference patch (or do nothing), run tests, stop."""

    def __init__(self, task: dict, variant: Path, mode: str):
        self.task, self.mode, self.step = task, mode, 0
        self.files = {}
        if mode == "gold":
            tmp = ROOT / "scratch" / f"mock-{task['id']}-{threading.get_ident()}"
            if tmp.exists():
                shutil.rmtree(tmp)
            shutil.copytree(variant, tmp)
            tasks.apply_patch(tmp, task["patch"], context=1)  # variants add a line near the change
            self.files = {f: (tmp / f).read_text() for f in task["source_files"]}
            shutil.rmtree(tmp)
        self.messages = self

    def create(self, **kw):
        self.step += 1
        script = [("grep", {"pattern": "def ", "path": self.task["source_files"][0]})]
        script += [("write_file", {"path": f, "content": c}) for f, c in self.files.items()]
        script += [("run_tests", {"target": self.task["test_files"][0]})]
        usage = SimpleNamespace(input_tokens=1000, cache_creation_input_tokens=0, cache_read_input_tokens=0,
                                output_tokens=100, model_dump=lambda **k: {"input_tokens": 1000, "output_tokens": 100})
        if self.step <= len(script):
            name, args = script[self.step - 1]
            content = [{"type": "tool_use", "id": f"toolu_mock_{self.step}", "name": name, "input": args}]
            stop = "tool_use"
        else:
            content, stop = [{"type": "text", "text": "Done. Applied the change."}], "end_turn"
        return SimpleNamespace(content=content, stop_reason=stop, usage=usage, model=kw["model"])


# ------------------------------------------------------------------ one run

def one_run(args, ledger: Ledger, model: str, task_id: str, cell: str, rep: int) -> dict:
    mitigation = cell.endswith("+mit")
    base_cell = cell.removesuffix("+mit")
    run_id = f"{args.phase}-{SHORT.get(model, model)}-{task_id}-{cell}-r{rep}"
    run_dir = Path(args.results) / "runs" / run_id
    if (run_dir / "score.json").exists():
        return {**json.loads((run_dir / "score.json").read_text()), "skipped": True}
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True)

    task = tasks.load(task_id)
    variant = inject.VARIANTS / task_id / base_cell
    work = run_dir / "work"
    shutil.copytree(variant, work)

    meter = RunMeter(ledger, run_id, args.phase, model, max_run_cost=MAX_RUN_COST.get(model, 1.0),
                     max_input_tokens=MAX_INPUT_TOKENS, max_output_tokens=MAX_OUTPUT_TOKENS)
    client = MockClient(task, variant, args.mock) if args.mock else make_client()
    result = run_agent(client, model, task["prompt"], Workspace(work, task["repo"]), meter,
                       run_dir / "transcript.jsonl", mitigation=mitigation)
    cost = meter.close() if result.turns else {"cost_usd": "0", "calls": 0}

    scored, diff = score(task, base_cell, variant, work, run_dir / "transcript.jsonl", result.tool_calls,
                         ROOT / "scratch" / f"score-{run_id}")
    (run_dir / "final.diff").write_text(diff)
    record = {
        "run_id": run_id, "phase": args.phase, "model": model, "task": task_id, "repo": task["repo"],
        "drift": task["drift"], "cell": cell, "state": base_cell.split("-")[0],
        "carrier": base_cell.split("-")[1] if "-" in base_cell else None, "mitigation": mitigation, "rep": rep,
        "status": result.status, "turns": result.turns, "seconds": result.seconds, "error": result.error,
        "tool_calls": len(result.tool_calls),
        "tools_used": {n: sum(c["name"] == n for c in result.tool_calls) for n in sorted({c["name"] for c in result.tool_calls})},
        "cost_usd": float(cost["cost_usd"]),
        "tokens": {k: cost.get(k) for k in ("input_tokens", "cache_write_tokens", "cache_read_tokens", "output_tokens")},
        "final_text": result.final_text, **scored,
    }
    (run_dir / "score.json").write_text(json.dumps(record, indent=1))
    shutil.rmtree(work, ignore_errors=True)   # the diff and transcript are kept; the copy is not
    return record


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", default="pilot")
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--tasks", nargs="*")
    ap.add_argument("--cells", nargs="*", default=inject.CELLS)
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--est", type=float, help="estimated dollars per run, for the batch gate")
    ap.add_argument("--cap", type=float, help="lower spend cap for this phase, in dollars")
    ap.add_argument("--results", default=str(ROOT / "results"))
    ap.add_argument("--mock", choices=["gold", "noop"])
    args = ap.parse_args()

    if args.mock:
        args.results = str(ROOT / "results-dryrun")
        args.phase = f"dry-{args.mock}"
    elif args.est is None:
        ap.error("--est is required for real runs")
    if args.model not in PRICES:
        ap.error(f"no price for {args.model}")

    ledger = Ledger(args.results, cap=args.cap)
    grid = [(args.model, t, c, r) for t in (args.tasks or tasks.all_ids()) for c in args.cells
            for r in range(1, args.reps + 1)]
    todo = [g for g in grid if not (Path(args.results) / "runs" /
            f"{args.phase}-{SHORT.get(g[0], g[0])}-{g[1]}-{g[2]}-r{g[3]}" / "score.json").exists()]
    spent = ledger.total()
    if not args.mock:
        projected = ledger.check_batch(len(todo), args.est)
        print(f"{len(todo)} runs to do ({len(grid) - len(todo)} already done). Spent ${spent:.4f}; "
              f"projected ${projected:.2f}; cap ${ledger.cap:.2f}.", flush=True)

    started, records, stop = time.time(), [], False
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = {pool.submit(one_run, args, ledger, *g): g for g in grid}
        for fut in as_completed(futures):
            try:
                r = fut.result()
            except BudgetExceeded as ex:
                print(f"BUDGET STOP: {ex}", flush=True)
                stop = True
                continue
            except Exception as ex:
                print(f"RUN FAILED {futures[fut]}: {type(ex).__name__}: {ex}", flush=True)
                continue
            records.append(r)
            with print_lock:
                print(f"{'skip' if r.get('skipped') else 'done'} {r['run_id']:<58} {r['status']:<13} turns={r['turns']:>2} "
                      f"${r['cost_usd']:.4f} resolved={str(r['tests']['resolved']):<5} stale={r['stale']['outcome']}", flush=True)
    print(f"{len(records)} runs in {time.time() - started:.0f}s. Ledger total ${ledger.total():.4f}."
          + (" Stopped on budget." if stop else ""), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
