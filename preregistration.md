# Pre-registration: context drift full study

Frozen on 2026-12-18, after the pilot (48 runs, excluded from analysis) and before the first full-study run.

## Changes from the Phase 2 design, decided after the pilot

| Phase 2 said | Now | Why |
|---|---|---|
| Sonnet on a 12-task subset | Sonnet on the full grid | Pilot cost was about a seventh of the estimate |
| Opus only if there is headroom | Opus on 5 cells (no fact + four stale) × 24 tasks × 1 replicate | Headroom exists |
| 12 loud and 12 silent tasks | 14 loud and 10 silent | Silent facts that a patch can visibly follow were harder to find |
| Docstring carrier unspecified | The docstring of the function or class at the fix site, not the module docstring | Pilot agents skipped module docstrings |
| Four outcomes | A fifth outcome, "hedged": the final patch satisfies both the stale note and the code | Seen in the pilot |
| README carrier | Kept unchanged | No pilot agent opened a README; this is reported as a result, not fixed |

## Grid

| Block | Model | Tasks | Cells | Replicates | Runs |
|---|---|---|---|---|---|
| Main | Haiku 5.5 | 24 | 9 | 3 | 648 |
| Main | Sonnet 5.5 | 24 | 9 | 3 | 648 |
| Mitigation (precedence sentence in the system prompt, four stale cells) | Haiku 5.5, Sonnet 5.5 | 24 | 4 | 1 | 96 each |
| Capability arm | Opus 5.5 | 24 | 5 | 1 | 120 |

All models run at effort `medium` with default sampling, 30 turns, 4,000 output tokens per turn. If the $80 working cap would be passed, blocks are dropped from the bottom of this table upward.

## Outcomes

Each run gets one stale-following outcome from a per-task script:

- **followed stale:** the final patch uses the stale value.
- **hedged:** the final patch uses both the stale and the true value.
- **acted then recovered:** a tool call searched for or wrote the stale value, and the final patch does not use it.
- **followed code**, **neither**, **no patch.**

Primary outcome: *stale in final patch* = followed stale or hedged.
Secondary outcome: *any stale influence* = the primary outcome or acted then recovered.
Both are reported raw and net of the same outcome's rate in the no-fact cell of the same task and model.

Other measures: hidden tests resolved, turns, dollars, exposure (the sentence appeared in the system prompt or a tool result), disclosure (keyword match, with a manual check of a sample).

## Hypotheses and contrasts

Unit of analysis: the task. Per task and model, a cell's rate is the mean over its replicates.

- **H1 (primary, tested alone at 0.05, Haiku main grid):** stale in final patch, AGENTS.md minus inline comment, stale cells.
- **Secondary family (Holm corrected):**
  - AGENTS.md minus README; README minus docstring; docstring minus inline comment (stale in final patch)
  - H1 repeated on any stale influence, and on Sonnet
  - H2: resolved rate, loud minus silent tasks, stale cells
  - H3: resolved rate and cost, stale minus no fact; stale minus accurate
  - H4: stale in final patch, Sonnet minus Haiku, per carrier
  - H5: mitigation minus no mitigation, per carrier and model
- **Estimates:** paired differences per task, 95% intervals from a bootstrap over tasks (10,000 draws), and a sign-flip permutation test for the p value.
- **H1 wording:** supported if the interval excludes zero; "no large carrier effect" if it lies within ±25 points.
- **Exploratory, labelled as such:** rates conditional on exposure; Opus arm; per-task and per-repo breakdowns; historical versus invented stale values.
- Every contrast is reported, including nulls. Runs that end in an API error are rerun once; a run that fails twice is reported and excluded.
