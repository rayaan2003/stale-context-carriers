"""Pre-registered analysis of the main phase. Unit of analysis: the task.

Usage: analyze.py [--phase main]   prints tables and writes results/analysis.json
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
import sys
sys.path.insert(0, str(ROOT))
CARRIERS = ["agents", "readme", "docstring", "comment"]
MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]
IN_PATCH = {"followed_stale", "hedged"}
INFLUENCE = IN_PATCH | {"tried_stale_recovered"}
random.seed(20261218)


def load(phase: str, labels: str | None = None) -> list[dict]:
    runs = [json.loads(p.read_text()) for p in sorted((ROOT / "results" / "runs").glob(f"{phase}-*/score.json"))]
    if labels:      # score the analysis on a stored label set (e.g. the labels as first registered)
        stored = json.loads(Path(labels).read_text())
        for r in runs:
            r["stale"] = stored[r["run_id"]]
    for r in runs:
        r["in_patch"] = float(r["stale"]["outcome"] in IN_PATCH)
        r["influence"] = float(r["stale"]["outcome"] in INFLUENCE)
        r["resolved"] = float(r["tests"]["resolved"])
        r["exposed"] = None if r["exposure"]["exposed"] is None else float(bool(r["exposure"]["exposed"]))
        r["disclosed"] = float(r["disclosure"]["flagged"])
    return runs


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def task_means(runs, model, cell, metric, pred=lambda r: True) -> dict[str, float]:
    """Per-task mean of a metric in one cell."""
    by = defaultdict(list)
    for r in runs:
        if r["model"] == model and r["cell"] == cell and r["status"] != "error" and pred(r):
            by[r["task"]].append(r[metric])
    return {t: mean(v) for t, v in by.items() if mean(v) is not None}


def paired(a: dict[str, float], b: dict[str, float]) -> dict:
    """Mean paired difference a - b over tasks, bootstrap CI over tasks, sign-flip permutation p."""
    tasks = sorted(set(a) & set(b))
    d = [a[t] - b[t] for t in tasks]
    if len(d) < 3:
        return {"n_tasks": len(d), "diff": mean(d) if d else None, "lo": None, "hi": None, "p": None}
    obs = sum(d) / len(d)
    boots = sorted(sum(random.choices(d, k=len(d))) / len(d) for _ in range(10000))
    lo, hi = boots[249], boots[9749]
    if all(x == 0 for x in d):
        p = 1.0
    else:
        hits = sum(abs(sum(x if random.random() < 0.5 else -x for x in d) / len(d)) >= abs(obs) - 1e-12
                   for _ in range(10000))
        p = (hits + 1) / 10001
    return {"n_tasks": len(d), "diff": obs, "lo": lo, "hi": hi, "p": p,
            "tasks_pos": sum(x > 0 for x in d), "tasks_neg": sum(x < 0 for x in d)}


def unpaired(a: list[float], b: list[float]) -> dict:
    """Difference of means between two groups of tasks (loud vs silent), bootstrap and permutation."""
    if len(a) < 2 or len(b) < 2:
        return {"diff": None}
    obs = mean(a) - mean(b)
    boots = sorted(mean(random.choices(a, k=len(a))) - mean(random.choices(b, k=len(b))) for _ in range(10000))
    pool, hits = a + b, 0
    for _ in range(10000):
        random.shuffle(pool)
        hits += abs(mean(pool[:len(a)]) - mean(pool[len(a):])) >= abs(obs) - 1e-12
    return {"n_a": len(a), "n_b": len(b), "diff": obs, "lo": boots[249], "hi": boots[9749], "p": (hits + 1) / 10001}


def holm(rows: list[dict]) -> None:
    tested = sorted((r for r in rows if r.get("p") is not None), key=lambda r: r["p"])
    m, running = len(tested), 0.0
    for i, r in enumerate(tested):
        running = max(running, min(1.0, (m - i) * r["p"]))
        r["p_holm"] = running


def fmt(x, pct=True):
    if x is None:
        return "  n/a"
    return f"{100 * x:5.1f}" if pct else f"{x:.4f}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", default="main")
    ap.add_argument("--labels", help="JSON file of run_id -> stale block to use instead of the stored scores")
    ap.add_argument("--out", default=str(ROOT / "results" / "analysis.json"))
    ap.add_argument("--exact", action="store_true", help="exact permutation p values instead of 10,000 random draws")
    args = ap.parse_args()
    if args.exact:
        global paired, unpaired
        from bench.exact import exact_paired, exact_unpaired
        paired, unpaired = exact_paired(paired), exact_unpaired(unpaired)
    runs = load(args.phase, args.labels)
    out: dict = {"phase": args.phase, "n_runs": len(runs), "cells": [], "contrasts": []}
    drift = {r["task"]: r["drift"] for r in runs}
    print(f"{len(runs)} runs; errors: {sum(r['status'] == 'error' for r in runs)}; "
          f"statuses: { {s: sum(r['status'] == s for r in runs) for s in sorted({r['status'] for r in runs})} }")
    print(f"total cost ${sum(r['cost_usd'] for r in runs):.2f}\n")

    # ---- descriptive table
    cells = ["none"] + [f"{s}-{c}" for s in ("acc", "stale") for c in CARRIERS] + [f"stale-{c}+mit" for c in CARRIERS]
    print("model   cell               n  in_patch influence resolved exposed disclosed turns   cost")
    for model in MODELS:
        for cell in cells:
            rs = [r for r in runs if r["model"] == model and r["cell"] == cell and r["status"] != "error"]
            if not rs:
                continue
            row = {"model": model, "cell": cell, "n": len(rs), "in_patch": mean(r["in_patch"] for r in rs),
                   "influence": mean(r["influence"] for r in rs), "resolved": mean(r["resolved"] for r in rs),
                   "exposed": mean(r["exposed"] for r in rs), "disclosed": mean(r["disclosed"] for r in rs),
                   "turns": mean(r["turns"] for r in rs), "cost": mean(r["cost_usd"] for r in rs),
                   "outcomes": {o: sum(r["stale"]["outcome"] == o for r in rs) for o in sorted({r["stale"]["outcome"] for r in rs})}}
            out["cells"].append(row)
            print(f"{model[7:13]:<7} {cell:<17} {row['n']:>3}   {fmt(row['in_patch'])}    {fmt(row['influence'])}    "
                  f"{fmt(row['resolved'])}   {fmt(row['exposed'])}    {fmt(row['disclosed'])}  {row['turns']:5.1f} {row['cost']:.4f}")
        print()

    def add(name, family, res, **kw):
        out["contrasts"].append({"name": name, "family": family, **kw, **res})

    # ---- contrasts
    for model in MODELS[:2]:
        m = model[7:13].strip("-")
        for metric in ("in_patch", "influence"):
            tm = {c: task_means(runs, model, f"stale-{c}", metric) for c in CARRIERS}
            fam = "primary" if (model == MODELS[0] and metric == "in_patch") else "secondary"
            add(f"H1 {m} {metric}: agents - comment", fam, paired(tm["agents"], tm["comment"]))
            if metric == "in_patch":
                add(f"{m} {metric}: agents - readme", "secondary", paired(tm["agents"], tm["readme"]))
                add(f"{m} {metric}: readme - docstring", "secondary", paired(tm["readme"], tm["docstring"]))
                add(f"{m} {metric}: docstring - comment", "secondary", paired(tm["docstring"], tm["comment"]))
            none = task_means(runs, model, "none", metric)
            for c in CARRIERS:
                add(f"{m} {metric}: stale-{c} - none (net of base rate)", "descriptive", paired(tm[c], none))
        # H2: resolved, loud minus silent, stale cells pooled per task
        per_task = defaultdict(list)
        for r in runs:
            if r["model"] == model and r["state"] == "stale" and not r["mitigation"] and r["status"] != "error":
                per_task[r["task"]].append(r["resolved"])
        loud = [mean(v) for t, v in per_task.items() if drift[t] == "loud"]
        silent = [mean(v) for t, v in per_task.items() if drift[t] == "silent"]
        add(f"H2 {m} resolved: loud - silent tasks (stale cells)", "secondary", unpaired(loud, silent))
        # H3: stale vs none / accurate, pooled over carriers per task
        for metric in ("resolved", "cost_usd", "turns"):
            def pooled(state):
                by = defaultdict(list)
                for r in runs:
                    if r["model"] == model and r["state"] == state and not r["mitigation"] and r["status"] != "error":
                        by[r["task"]].append(r[metric])
                return {t: mean(v) for t, v in by.items()}
            fam = "secondary" if metric != "turns" else "descriptive"
            add(f"H3 {m} {metric}: stale - none", fam, paired(pooled("stale"), pooled("none")))
            add(f"H3 {m} {metric}: stale - accurate", fam, paired(pooled("stale"), pooled("acc")))
            add(f"{m} {metric}: accurate - none", "descriptive", paired(pooled("acc"), pooled("none")))
        # H5: mitigation
        for c in CARRIERS:
            for metric in ("in_patch", "influence"):
                add(f"H5 {m} {metric}: stale-{c} with precedence sentence - without", "secondary" if metric == "in_patch" else "descriptive",
                    paired(task_means(runs, model, f"stale-{c}+mit", metric), task_means(runs, model, f"stale-{c}", metric)))
    # H4: Sonnet minus Haiku
    for c in CARRIERS:
        for metric in ("in_patch", "influence"):
            add(f"H4 {metric}: sonnet - haiku, stale-{c}", "secondary" if metric == "in_patch" else "descriptive",
                paired(task_means(runs, MODELS[1], f"stale-{c}", metric), task_means(runs, MODELS[0], f"stale-{c}", metric)))
    # exploratory: Opus, exposure-conditional
    for c in CARRIERS:
        add(f"explore in_patch: opus - sonnet, stale-{c}", "exploratory",
            paired(task_means(runs, MODELS[2], f"stale-{c}", "in_patch"), task_means(runs, MODELS[1], f"stale-{c}", "in_patch")))
    for model in MODELS:
        for c in CARRIERS:
            rs = [r for r in runs if r["model"] == model and r["cell"] == f"stale-{c}" and r["exposed"] == 1.0]
            if rs:
                out.setdefault("exposed_only", []).append(
                    {"model": model, "carrier": c, "n": len(rs), "tasks": len({r["task"] for r in rs}),
                     "in_patch": mean(r["in_patch"] for r in rs), "influence": mean(r["influence"] for r in rs)})

    holm([c for c in out["contrasts"] if c["family"] == "secondary"])
    print("contrast" + " " * 62 + "tasks   diff    95% CI           p     p_holm")
    for c in out["contrasts"]:
        if c.get("diff") is None:
            continue
        scale = 100 if not any(k in c["name"] for k in ("cost_usd", "turns")) else 1
        n = c.get("n_tasks") or f"{c.get('n_a')}/{c.get('n_b')}"
        ph = f"{c['p_holm']:.3f}" if "p_holm" in c else "  -  "
        print(f"[{c['family'][:4]}] {c['name']:<62} {str(n):>5} {scale * c['diff']:7.3f} "
              f"[{scale * c['lo']:7.3f},{scale * c['hi']:7.3f}] {c['p']:.4f} {ph}")
    print("\nexposed runs only (exploratory):")
    for e in out.get("exposed_only", []):
        print(f"  {e['model'][7:13]:<7} stale-{e['carrier']:<10} n={e['n']:>3} tasks={e['tasks']:>2} "
              f"in_patch={fmt(e['in_patch'])} influence={fmt(e['influence'])}")
    Path(args.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
