# Same Stale Fact, Different Carrier

Code, data and analysis for the paper "Same Stale Fact, Different Carrier: Where Outdated
Repository Context Misleads Coding Agents" (Rayaan Sheikh, Doris Labs, December 2026).

The study moves one stale sentence per task between four places in a repository (AGENTS.md,
README, docstring, inline comment) and measures whether coding agents act on it: 24 bug-fix
tasks from eight Python libraries, three Claude models in one harness, 1,608 runs.

## Layout

| Path | Contents |
|---|---|
| `paper/` | Manuscript source (`paper-v1.0.md`), build script, LaTeX, PDF, figure, earlier drafts, changelog |
| `preregistration.md` | The analysis plan, fixed before the full-study runs (local file, not externally registered). SHA-256 in `SHA256SUMS` |
| `tasks/*.yaml`, `tasks/frozen/` | The 24 tasks: prompt, accurate and stale sentence, injection points, checker patterns, reference and test patches |
| `agents/` | Agent loop (`harness.py`) and spend ledger (`cost.py`) |
| `bench/` | Injector, sandbox, scoring, grid runner, analysis, sensitivity, causal check, figure |
| `docker/` | One image definition per repository |
| `results/runs/<run_id>/` | Per run: `transcript.jsonl`, `final.diff`, `score.json` (corrected labels) |
| `results/labels-prereg.json` | Stale-following labels as first scored, before the scoring fix |
| `results/analysis-exact-corrected.*`, `results/analysis-exact-prereg.*` | Planned analysis with exact permutation p values, under both label sets |
| `results/analysis-corrected-mc.json`, `results/analysis-prereg.json` | The first, Monte Carlo, analysis outputs |
| `results/sensitivity.*`, `results/causal-check.json` | Post hoc analyses |
| `results/validation/` | Blind annotation packets, keys, labels, reports and procedure |
| `results/cost.csv`, `results/cost_calls.csv` | API spend ledger with timestamps |

Runs whose id starts with `pilot-` are the 48-run pilot and are excluded from every analysis.

## Reproducing the analysis (no API key needed)

```
uv venv .venv && uv pip install --python .venv/bin/python pyyaml numpy matplotlib
.venv/bin/python bench/analyze.py --exact --out /tmp/corrected.json
.venv/bin/python bench/analyze.py --exact --labels results/labels-prereg.json --out /tmp/original.json
.venv/bin/python bench/sensitivity.py
.venv/bin/python bench/figure.py
.venv/bin/python paper/build.py        # writes paper/main.tex; compile with tectonic or pdflatex
```

`bench/rescore.py` recomputes the stale-following labels of every stored run from its diff and
transcript using the checker patterns in `tasks/*.yaml`. The two patterns changed by the scoring
fix are in `tasks/loguru-1531.yaml` and `tasks/jsonargparse-1052.yaml`; the original pattern was
`\bTypeError\b` in both.

## Rerunning agents

This needs Docker, an Anthropic API key in `DRIFT_ANTHROPIC_API_KEY`, clones of the eight
upstream repositories under `repos/`, and the images built from `docker/`. `bench/tasks.py freeze`
validates the tasks, `bench/inject.py` builds the 216 repository variants, and
`bench/run_grid.py` runs a grid (see its docstring). The full study cost $43.33.

The upstream repositories keep their own licences; this repository contains only patches and
diffs against them, not their source.
