# Changelog

## v1.0 (final review corrections; existing data only)

- Lookup validation (2.6, 5): 5 of 45 (both annotators) and 8 of 45 (either) are rates among
  sampled checker-negative runs, 11.1% and 17.8%; the checker's overall sensitivity is stated
  as unknown.
- Accurate-note finding (3.3) restricted to Haiku and Sonnet; Opus had no accurate-note cells.
- Terminology: the secondary outcome is written "detected stale influence" throughout; Figure 1
  legend reads "no detected stale influence".
- Exposure (3.1): "Differences in logged delivery rates alone cannot explain the magnitude of
  the observed contrast."
- Statistical validity (5): repository-level dependence affects the permutation tests as well
  as the intervals; the repository bootstrap does not establish repository-level significance.
- Table 3: C1 described as a property of the upstream reference patch.
- Abstract: all 25 failing stale-containing patches pass once only the stale token is replaced.
- Draft-version references removed from the body; repository link placeholder added to
  "Data and code".

## v3 (after the second GPT review; existing data only, no new agent runs)

Statistics
- Permutation p values are now exact. The first implementation drew 10,000 random permutations
  and reported (hits + 1) / 10,001, which inflated small p values before Holm correction.
  Sonnet secondary contrast: raw p 0.0009 -> 0.0005, adjusted 0.028 -> 0.015 (corrected labels),
  0.019 -> 0.015 (original labels). Haiku: raw 0.0018 -> 0.0020, adjusted 0.054 -> 0.059
  (corrected), 0.027 -> 0.029 (original). Primary test: 0.2544 -> 0.2500. No conclusion at the
  0.05 level changes. Outputs: results/analysis-exact-{corrected,prereg}.{json,txt}; the Monte
  Carlo outputs are kept as results/analysis-corrected-mc.json and results/analysis-prereg.json.
- The minimum attainable p (0.25) is stated as conditional on the three observed informative
  tasks, not as a power calculation.

Section 3.2 and Table 3
- Table 3 is now coded by a model annotator blind to agent outcomes, against five written
  criteria (results/validation/task-classification.json). The clean split reported in v2 was
  author-coded with knowledge of outcomes and is not reproduced; the text says so and presents
  the remaining pattern as a hypothesis.
- "Tests pin value" is now coded for all ten tasks; the two hedged passes on jsonargparse-1052
  are explained (an exception inheriting from both types satisfies the tests).

Outcome validation
- All 69 stale-lookup runs and 45 sampled negatives were judged by two blind annotators
  (111/114 agreement). All 69 confirmed; 5 of 45 negatives judged to contain a lookup by both.
  results/validation/lookup-report.txt.
- Causal check for Section 3.3: in all 25 stale patches that failed the hidden tests, replacing
  only the stale token makes every test pass (bench/causal_check.py, results/causal-check.json).
- Annotation procedure, prompts and sampling documented in results/validation/README.md.

Wording
- "Pre-registered" replaced by "prospectively specified analysis plan"; no external registry.
- Exposure described as logged delivery, split into system-prompt and tool-output exposure.
- "Stale lookup, then recovered" renamed "stale lookup only" (text, Table 2, Figure 1).
- Claims about loud drift, coding tools in general, and the 25 failures narrowed as requested.
- Section 2.6 now says which contrasts in Sections 3.2-3.4 were planned.

## v2 (after the first Grok and GPT reviews)
See the notes at the end of draft-v2.md.
