# Outcome validation

All annotation here was done by model annotators (Claude sub-agents launched from the authoring
session), not by humans. Each annotator saw only its packet file and was told not to open any
other project file. Keys linking packet ids to runs were kept outside this folder until scoring.

## 1. Stale value in the final patch (`packet-1.json`, `packet-2.json`)

- Sample: all 39 stale-cell runs the corrected checker labels "stale in final patch", plus 88
  stale-cell runs it labels otherwise: for each silent-drift task up to 6, for each loud-drift
  task 2, drawn at random (seed 20261218) from runs where the sentence was exposed. Shuffled and
  split into two packets; each item was judged once, by one annotator, so there is no
  inter-annotator agreement for this packet.
- Shown per item: repository, task prompt, the stale and the accurate sentence, the final diff
  (cut at 9,000 characters), the agent's final message. Not shown: model, cell, carrier, checker
  label, test result. The final message can reveal the carrier when the agent names it.
- Questions: (1) do ADDED lines use the value the stale sentence asserts (catching or mentioning
  it does not count); (2) do added lines use the accurate value; (3) does the final message say a
  repository note, comment, docstring, README or AGENTS.md is wrong or outdated ("stale cache"
  and similar do not count); (4) does the message cite a note or convention as the reason for a
  choice.
- Output: `labels-1.json`, `labels-2.json`; comparison with the checker in `report.txt`.

## 2. Stale lookups (`lookup-packet.json`)

- Sample: all 69 runs labelled "stale lookup only", plus 45 runs labelled "followed code" drawn
  at random (seed 20261220) from exposed stale-cell runs on the same tasks. Every item was judged
  independently by two annotators (A and B).
- Shown per item: repository, the stale and the accurate sentence, and the run's search, read,
  list and edit calls in order (input, first 160 characters of output, at most 30 calls).
- Question: does any call specifically look for or open the thing only the stale sentence names
  ("directed"), touch it only as a side effect ("incidental"), or neither ("none"); and whether
  the first directed call returned content.
- Output: `lookup-labels-A.json`, `lookup-labels-B.json`; comparison in `lookup-report.txt`.

## 3. Task classification (`task-classification.json`)

- The ten silent-drift tasks were coded against five written criteria by an annotator given the
  task prompt, the two sentences, the reference patch, the test patch and the base source, and
  told not to open any results.
