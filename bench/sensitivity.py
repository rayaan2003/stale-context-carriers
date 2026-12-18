"""Post-hoc sensitivity analyses on existing runs (no new data). Writes results/sensitivity.json."""
import itertools
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench.analyze import load, paired, task_means  # noqa: E402

random.seed(20261219)
runs = load("main")
repo = {r["task"]: r["repo"] for r in runs}
drift = {r["task"]: r["drift"] for r in runs}
MODELS = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5"}
out = {}


def diffs(model, metric, a="stale-agents", b="stale-comment"):
    x, y = task_means(runs, model, a, metric), task_means(runs, model, b, metric)
    return {t: x[t] - y[t] for t in sorted(set(x) & set(y))}


def exact_signflip(d):
    """Exact two-sided sign-flip p over the non-zero differences, and the smallest p the test can give."""
    nz = [v for v in d if v != 0]
    if not nz:
        return 1.0, 1.0
    obs = abs(sum(nz))
    hits = sum(abs(sum(s * v for s, v in zip(signs, nz))) >= obs - 1e-12 for signs in itertools.product((1, -1), repeat=len(nz)))
    return hits / 2 ** len(nz), 2 / 2 ** len(nz)


def cluster_boot(d, n=10000):
    by = defaultdict(list)
    for t, v in d.items():
        by[repo[t]].append(v)
    groups = list(by.values())
    boots = []
    for _ in range(n):
        vals = [v for g in random.choices(groups, k=len(groups)) for v in g]
        boots.append(sum(vals) / len(vals))
    boots.sort()
    return boots[int(0.025 * n)], boots[int(0.975 * n) - 1]


for m, model in MODELS.items():
    for metric in ("in_patch", "influence"):
        d = diffs(model, metric)
        vals = list(d.values())
        p_exact, p_min = exact_signflip(vals)
        row = {"n_tasks": len(vals), "diff": sum(vals) / len(vals), "tasks_pos": sum(v > 0 for v in vals),
               "tasks_neg": sum(v < 0 for v in vals), "tasks_zero": sum(v == 0 for v in vals),
               "p_exact": p_exact, "p_min_attainable": p_min}
        row["cluster_ci_repo"] = cluster_boot(d)
        loto = [(sum(v for k, v in d.items() if k != t) / (len(d) - 1), t) for t in d]
        row["leave_one_task_out"] = {"min": min(loto), "max": max(loto)}
        loro = []
        for rp in sorted(set(repo.values())):
            sub = [v for k, v in d.items() if repo[k] != rp]
            loro.append((sum(sub) / len(sub), rp, exact_signflip(sub)[0]))
        row["leave_one_repo_out"] = {"min": min(loro), "max": max(loro)}
        silent = {t: v for t, v in d.items() if drift[t] == "silent"}
        sv = list(silent.values())
        a = {t: v for t, v in task_means(runs, model, "stale-agents", metric).items() if drift[t] == "silent"}
        b = {t: v for t, v in task_means(runs, model, "stale-comment", metric).items() if drift[t] == "silent"}
        res = paired(a, b)
        row["silent_only"] = {"n_tasks": len(sv), "diff": res["diff"], "lo": res["lo"], "hi": res["hi"],
                              "p_exact": exact_signflip(sv)[0], "p_min_attainable": exact_signflip(sv)[1],
                              "tasks_pos": sum(v > 0 for v in sv), "tasks_neg": sum(v < 0 for v in sv)}
        out[f"{m} {metric}: agents - comment"] = row
        print(f"\n{m} {metric}: diff {100 * row['diff']:.1f}  +{row['tasks_pos']}/-{row['tasks_neg']}/0:{row['tasks_zero']}  "
              f"exact p {p_exact:.4f} (floor {p_min:.4f})  repo-cluster CI [{100 * row['cluster_ci_repo'][0]:.1f}, {100 * row['cluster_ci_repo'][1]:.1f}]")
        print(f"  leave-one-task-out {100 * min(loto)[0]:.1f} (drop {min(loto)[1]}) to {100 * max(loto)[0]:.1f}; "
              f"leave-one-repo-out {100 * min(loro)[0]:.1f} (drop {min(loro)[1]}, p {min(loro)[2]:.3f}) to {100 * max(loro)[0]:.1f} (drop {max(loro)[1]}, p {max(loro)[2]:.3f})")
        s = row["silent_only"]
        print(f"  silent tasks only (n={s['n_tasks']}): diff {100 * s['diff']:.1f} [{100 * s['lo']:.1f}, {100 * s['hi']:.1f}] exact p {s['p_exact']:.4f} (floor {s['p_min_attainable']:.4f}) +{s['tasks_pos']}/-{s['tasks_neg']}")

(ROOT / "results" / "sensitivity.json").write_text(json.dumps(out, indent=1))
