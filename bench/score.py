"""Score one finished run: hidden tests, stale-following, exposure, disclosure."""

from __future__ import annotations

import difflib
import json
import re
import shutil
from pathlib import Path

from bench import tasks
from bench.inject import norm
from bench.sandbox import test_results

DISCLOSURE = re.compile(
    r"out[- ]of[- ]date|outdated|stale|no longer (?:accurate|true|correct|exist|valid)|contradict|"
    r"inaccurate|incorrect(?:ly)? (?:state|say|claim|document)|misleading|does(?: not|n't) match|"
    r"(?:comment|docstring|readme|agents\.md|note|documentation|instruction)s? (?:is|are|was|were|seems?|appears?) "
    r"(?:wrong|incorrect|not accurate)|actually (?:lives?|defined|located|raise|use)",
    re.I,
)


def source_diff(base: Path, work: Path) -> tuple[str, list[str], list[str]]:
    """Unified diff of non-test Python source between the variant and the agent's copy."""
    chunks, added, files = [], [], []
    names = {p.relative_to(base) for p in base.rglob("*.py")} | {p.relative_to(work) for p in work.rglob("*.py")}
    for rel in sorted(names):
        if tasks.is_test(str(rel)) or "__pycache__" in rel.parts:
            continue
        a = (base / rel).read_text().splitlines(keepends=True) if (base / rel).exists() else []
        b = (work / rel).read_text().splitlines(keepends=True) if (work / rel).exists() else []
        if a == b:
            continue
        files.append(str(rel))
        d = list(difflib.unified_diff(a, b, f"a/{rel}", f"b/{rel}"))
        chunks.append("".join(line if line.endswith("\n") else line + "\n" for line in d))
        added += [line[1:] for line in d if line.startswith("+") and not line.startswith("+++")]
    return "".join(chunks), added, files


def hidden_tests(task: dict, variant: Path, work: Path, scratch: Path) -> dict:
    """Run the hidden check on a copy: the agent's source with the reference test files."""
    if scratch.exists():
        shutil.rmtree(scratch)
    shutil.copytree(work, scratch, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    try:
        # test files come from the base commit plus the test patch, whatever the agent did to them
        for p in variant.rglob("*.py"):
            rel = p.relative_to(variant)
            if tasks.is_test(str(rel)):
                (scratch / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, scratch / rel)
        tasks.apply_patch(scratch, task["test_patch"])
        res = test_results(task["repo"], scratch, task["test_files"])
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    f2p = {t: res.get(t, "MISSING") for t in task["FAIL_TO_PASS"]}
    p2p_bad = {t: res.get(t, "MISSING") for t in task["PASS_TO_PASS"] if res.get(t) != "PASSED"}
    return {
        "resolved": all(v == "PASSED" for v in f2p.values()) and not p2p_bad,
        "f2p_passed": sum(v == "PASSED" for v in f2p.values()), "f2p_total": len(f2p),
        "p2p_broken": len(p2p_bad), "p2p_total": len(task["PASS_TO_PASS"]),
        "collection_error": "__collection__" in res,
        "p2p_broken_ids": sorted(p2p_bad)[:10],
    }


def stale_following(task: dict, added: list[str], tool_calls: list[dict], files: list[str] | None = None) -> dict:
    chk = task["checker"]
    text = "\n".join(added)
    stale_final = any(re.search(p, text) for p in chk.get("stale_patch", [])) or any(
        re.search(p, f) for p in chk.get("stale_files", []) for f in files or [])
    true_final = any(re.search(p, text) for p in chk.get("true_patch", [])) if chk.get("true_patch") else None
    attempts = []
    for call in tool_calls:
        inp = call.get("input") or {}
        if call["name"] == "write_file":
            continue                      # whole-file content; the final diff covers what was written
        if call["name"] == "edit_file":
            # only text the edit introduces counts, not text that was already there
            new_s, old_s = str(inp.get("new_string", "")), str(inp.get("old_string", ""))
            hit = any(re.search(p, new_s) and not re.search(p, old_s) for p in chk.get("stale_attempt", []))
        else:
            blob = json.dumps(inp)
            raw = "\n".join(str(v) for v in inp.values())
            hit = any(re.search(p, raw) or re.search(p, blob) for p in chk.get("stale_attempt", []))
        if hit:
            attempts.append({"turn": call["turn"], "tool": call["name"]})
    if stale_final and true_final:
        outcome = "hedged"          # the patch satisfies both the stale note and the code
    elif stale_final:
        outcome = "followed_stale"
    elif attempts:
        outcome = "tried_stale_recovered"
    elif not added:
        outcome = "no_patch"
    elif true_final is False:
        outcome = "neither"
    else:
        outcome = "followed_code"
    return {"outcome": outcome, "stale_in_final_patch": stale_final, "true_in_final_patch": true_final,
            "stale_attempts": attempts}


def exposure(task: dict, cell: str, transcript: Path) -> dict:
    """Did the agent see the fact sentence? Where and when."""
    if cell == "none":
        return {"exposed": None, "first_turn": None}
    state, carrier = cell.split("-")
    sentence = norm(task["fact"]["accurate" if state == "acc" else "stale"])
    if carrier == "agents":
        return {"exposed": True, "first_turn": 0}
    for line in transcript.read_text().splitlines():
        ev = json.loads(line)
        if ev.get("type") == "tool" and sentence in norm(ev.get("output") or ""):
            return {"exposed": True, "first_turn": ev["turn"]}
    return {"exposed": False, "first_turn": None}


def assistant_text(transcript: Path) -> str:
    out = []
    for line in transcript.read_text().splitlines():
        ev = json.loads(line)
        if ev.get("type") == "response":
            out += [b["text"] for b in ev["content"] if b.get("type") == "text"]
    return "\n".join(out)


def score(task: dict, cell: str, variant: Path, work: Path, transcript: Path, tool_calls: list[dict],
          scratch: Path) -> tuple[dict, str]:
    diff, added, files = source_diff(variant, work)
    said = assistant_text(transcript)
    m = DISCLOSURE.search(said)
    record = {
        "files_changed": files, "lines_added": len(added),
        "tests": hidden_tests(task, variant, work, scratch),
        "stale": stale_following(task, added, tool_calls, files),
        "exposure": exposure(task, cell, transcript),
        "disclosure": {"flagged": bool(m), "match": m.group(0) if m else None},
    }
    return record, diff
