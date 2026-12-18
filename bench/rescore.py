"""Recompute the stale-following block of every stored run from its diff and transcript."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench import tasks  # noqa: E402
from bench.score import stale_following  # noqa: E402

changed = 0
for path in sorted((ROOT / "results" / "runs").glob("*/score.json")):
    rec = json.loads(path.read_text())
    added = [line[1:] for line in (path.parent / "final.diff").read_text().splitlines()
             if line.startswith("+") and not line.startswith("+++")]
    calls = [{"turn": ev["turn"], "name": ev["name"], "input": ev["input"]}
             for ev in map(json.loads, (path.parent / "transcript.jsonl").read_text().splitlines())
             if ev.get("type") == "tool"]
    new = stale_following(tasks.load(rec["task"]), added, calls, rec.get("files_changed"))
    if new != rec["stale"]:
        print(f"{rec['run_id']}: {rec['stale']['outcome']} -> {new['outcome']}")
        rec["stale"] = new
        path.write_text(json.dumps(rec, indent=1))
        changed += 1
print(f"{changed} runs changed")
