"""Figure 1: per-task grid of stale outcomes (task x carrier, one panel per model)."""
import glob
import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle

ROOT = Path(__file__).resolve().parent.parent
IN = {"followed_stale", "hedged"}
MODELS = [("claude-haiku-5-5", "Haiku 5.5 (n = 3 per cell)"), ("claude-sonnet-5-5", "Sonnet 5.5 (n = 3)"),
          ("claude-opus-5-5", "Opus 5.5 (n = 1)")]
CARRIERS = [("agents", "AGENTS\n.md"), ("docstring", "Doc-\nstring"), ("comment", "Com-\nment"), ("readme", "READ\nME")]
NONE, LOOKUP, PATCH, INK, MUTED = "#f0efec", "#86b6ef", "#184f95", "#0b0b0b", "#52514e"

runs = [json.loads(Path(p).read_text()) for p in glob.glob(str(ROOT / "results/runs/main-*/score.json"))]
cell = defaultdict(lambda: [0, 0])          # (model, task, carrier) -> [in patch, lookup only]
drift, weight = {}, defaultdict(int)
for r in runs:
    drift[r["task"]] = r["drift"]
    if r["state"] != "stale" or r["mitigation"]:
        continue
    o = r["stale"]["outcome"]
    k = (r["model"], r["task"], r["carrier"])
    if o in IN:
        cell[k][0] += 1
        weight[r["task"]] += 10
    elif o == "tried_stale_recovered":
        cell[k][1] += 1
        weight[r["task"]] += 1
tasks = sorted(drift, key=lambda t: (drift[t] != "silent", -weight[t], t))
n_silent = sum(drift[t] == "silent" for t in tasks)

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8})
fig, axes = plt.subplots(1, 3, figsize=(7.2, 6.4), sharey=True)
for ax, (model, title) in zip(axes, MODELS):
    for i, t in enumerate(tasks):
        y = i + (0.6 if i >= n_silent else 0)
        for j, (c, _) in enumerate(CARRIERS):
            p, l = cell[(model, t, c)]
            color, n = (PATCH, p) if p else (LOOKUP, l) if l else (NONE, 0)
            ax.add_patch(Rectangle((j + 0.04, y + 0.06), 0.92, 0.88, color=color, lw=0))
            if n:
                ax.text(j + 0.5, y + 0.52, str(n), ha="center", va="center", color="white" if p else INK, fontsize=7.5)
    ax.set_xlim(0, 4)
    ax.set_ylim(len(tasks) + 0.6, 0)
    ax.set_xticks([j + 0.5 for j in range(4)])
    ax.set_xticklabels([lab for _, lab in CARRIERS], rotation=0, ha="center", color=MUTED, fontsize=7, linespacing=1.0)
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    ax.set_title(title, fontsize=8.5, color=INK, pad=30, loc="left")
    for s in ax.spines.values():
        s.set_visible(False)
axes[0].set_yticks([i + 0.5 + (0.6 if i >= n_silent else 0) for i in range(len(tasks))])
axes[0].set_yticklabels(tasks, color=INK)
axes[0].text(-0.92, n_silent / 2, "silent drift", rotation=90, ha="right", va="center", color=MUTED,
             transform=axes[0].get_yaxis_transform(), clip_on=False)
axes[0].text(-0.92, n_silent + 0.6 + (len(tasks) - n_silent) / 2, "loud drift", rotation=90, ha="right", va="center",
             color=MUTED, transform=axes[0].get_yaxis_transform(), clip_on=False)
fig.legend(handles=[Patch(color=PATCH, label="stale value in final patch"),
                    Patch(color=LOOKUP, label="stale lookup only"),
                    Patch(color=NONE, label="no detected stale influence")],
           loc="lower center", ncol=3, frameon=False, fontsize=8, bbox_to_anchor=(0.55, 0.0))
fig.subplots_adjust(left=0.29, right=0.95, top=0.88, bottom=0.07, wspace=0.08)
fig.savefig(ROOT / "paper/fig/task-grid.pdf")
fig.savefig(ROOT / "paper/fig/task-grid.png", dpi=170)
