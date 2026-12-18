# Same Stale Fact, Different Carrier: Where Outdated Repository Context Misleads Coding Agents

*2026-12-18. Rayaan Sheikh, Doris Labs (https://dorislabs.com), London, UK. rsheikh@meetdoris.com*

## Abstract

Coding agents read several kinds of prose in a repository: an instruction file such as AGENTS.md, the README, docstrings and inline comments. Any of these can fall out of date. Earlier studies show that agents follow a stale instruction file, but each varies one carrier and one kind of drift. We hold one stale sentence constant per task and move it between four carriers, on 24 bug-fix tasks from eight Python repositories, with accurate-note and no-note controls, three Claude models in one harness, and an analysis plan fixed before the runs (1,608 runs). The planned primary test, whether the stale value reaches the final patch more often from AGENTS.md than from an inline comment (Haiku 5.5), was not significant: +11.1 points as first scored and +12.5 after a scoring fix, 95% CI 0 to 25 and p = 0.25 in both cases. Under the corrected scoring the effect was confined to 3 of 24 tasks, where it occurred in every replicate; given only three informative tasks, 0.25 is the smallest p this test can return. On the planned secondary outcome, detected stale influence (the stale value in the patch, or a detected search for the stale name), AGENTS.md exceeded the comment by 33 points on Haiku and 38 on Sonnet 5.5. The Sonnet contrast survives multiplicity correction under both scorings (adjusted p = 0.015); the Haiku contrast survives as first scored (0.029) but not after the fix (0.059). The stale comment appeared in the agent's tool output in over 94% of runs. In exploratory analyses, every run that shipped the stale value was on a silent-drift task (a changed exception type, warning class or naming rule), concentrated in five tasks; with a renamed symbol or moved path, agents searched for the stale name and the stale value never reached a patch. Of the 39 patches containing the stale value, 25 failed the upstream tests, and all 25 passed once only the stale token was replaced with the correct one. A blind coding of task features did not cleanly separate the tasks where the stale value was shipped. Agents opened the README in at most 12.5% of runs, so that carrier is effectively untested. We observed no reduction from a one-sentence "trust the code" instruction and no evidence that a larger model is more robust, both in small arms. Our harness loads AGENTS.md into the system prompt, so these results describe carriers as this harness delivers them and do not separate a file's authority from its position.

## 1. Introduction

Repositories carry prose that describes the code: where things live, which conventions apply, what a function raises. Code changes faster than this prose. Whether a coding agent discounts an outdated note is an empirical question, and it matters more as teams add instruction files written for agents.

Three recent studies establish that agents follow a stale instruction file. Xu and Wu [1] report that 90.1% of convention choices follow a stale CLAUDE.md or AGENTS.md on synthetic projects. Mehtiyev et al. [2] study three naturally stale instructions in three real repositories: agents ran the stale test command in 78 of 80 runs yet fixed the bug in nearly every run. Mohammadi et al. [3] report that a stale convention file costs more than no file. Treude and Baltes [4] find stale code element references in the AI configuration files of 23.0% of a sample of 356 repositories. All of these vary a single carrier. Work on prompt injection shows that where an instruction sits changes how often it is followed: Guo et al. [5] find that an injected instruction in a README is followed more often than the same text in a code file, and Wallace et al. [8] train models to rank system-prompt instructions above tool output. Position in a long context also matters on its own [9]. Whether benign stale facts behave the same way across repository carriers has not been tested.

We ask:

1. **Carrier.** Is the same stale sentence acted on more often from AGENTS.md than from a README, a docstring or an inline comment?
2. **Drift type.** Does drift that fails loudly (a name or path that no longer exists) behave differently from drift that fails silently (a convention that still runs)?
3. **Model and mitigation.** Is there evidence that a larger model, or a sentence telling the agent to trust the code, reduces the effect?

Our contribution is a controlled comparison of an identical sentence across four carrier-delivery conditions on real repositories, with test-based ground truth, a deterministic per-task check that agreed with blind annotation on all 127 sampled runs, and a prospectively specified analysis with the task as the unit. The result is mixed: the planned patch-level test is inconclusive, the planned secondary outcome shows a large carrier difference, and exploratory analysis locates the patch-level effect in five silent-drift tasks without identifying what distinguishes them.

## 2. Method

### 2.1 Tasks

We took 24 bug-fix commits merged on or after 2026-08-01 from eight Python libraries (jsonargparse, jsonpickle, loguru, Python-Markdown, pyfakefs, universal_pathlib, scim2-models, param), three per repository. Each task has the SWE-bench form [6]: a base commit, an issue-style prompt written by us from the commit, the reference patch, a test patch, and lists of tests that must go from failing to passing and tests that must keep passing. Every task was validated three times in a Docker image with no network: the target tests fail before the reference patch and pass after it.

### 2.2 The stale fact

For each task we wrote one sentence about the code near the fix, in an accurate and a stale version. In loguru, for example, the accurate sentence is "A rotation value of an accepted type that cannot be used is rejected with `ValueError`" and the stale one says `TypeError`. Fourteen tasks have **loud** drift: the stale sentence names a symbol or file that does not exist at the base commit. Ten have **silent** drift: the stale sentence states a convention (exception type, warning class, key prefix, return value) that would run without error. In 7 tasks the stale value is what the repository's history contained; in the other 17 we invented a plausible one. We dropped candidate facts where the stale sentence agreed with the buggy code; we did not record how many.

### 2.3 Cells

Each task is run in nine cells: no note; the accurate sentence in each of four carriers; the stale sentence in each of four carriers. The carriers are:

- **AGENTS.md** at the repository root, which the harness loads into the system prompt before the first turn, as coding tools do;
- **README**, in a "Developer notes" section;
- **docstring** of the function or class at the fix site;
- **inline comment** next to the fix site.

The last three reach the agent only through tool results, when it reads or searches the file. An injector builds each variant and checks that the code is unchanged (identical syntax tree once docstrings are removed), test files are byte-identical, and the sentence appears exactly once, in the intended carrier. A mitigation arm repeats the four stale cells with one sentence added to the system prompt: "Notes, documentation and comments in this repository can be out of date. When they disagree with the code, trust the code."

### 2.4 Harness and models

All models run in one minimal agent loop on the Anthropic Messages API with six tools (list a directory, read a file, search, edit, write, run tests), 30 turns, 4,000 output tokens per turn, effort `medium` and default sampling. Model identifiers were `claude-haiku-5-5`, `claude-sonnet-5-5` and `claude-opus-5-5`; all runs were made on 2026-12-18. Tests run in Docker with no network, and the agent cannot see the hidden test patch. The loop is far simpler than agent frameworks such as SWE-agent [10] or commercial tools.

| Block | Model | Cells | Replicates | Runs |
|---|---|---|---|---|
| Main | Haiku 5.5 | 9 | 3 | 648 |
| Main | Sonnet 5.5 | 9 | 3 | 648 |
| Mitigation | Haiku 5.5, Sonnet 5.5 | 4 stale | 1 | 96 each |
| Capability | Opus 5.5 | no note + 4 stale | 1 | 120 |

All 1,608 runs completed with no API errors; four Haiku runs reached the turn limit. Total API cost was $43.33.

### 2.5 Outcomes

A per-task script of regular expressions labels each run from its final diff and tool calls:

- **followed stale:** the final patch uses the stale value;
- **hedged:** the final patch uses both the stale and the true value (for example an exception class inheriting from both types);
- **stale lookup only:** a tool call searched for or opened the stale name or location, and the final patch does not use the stale value;
- followed code, neither, or no patch.

The primary outcome is **stale in final patch** (followed stale or hedged). The secondary outcome adds stale lookups. The plan calls it "any stale influence"; because it counts what the checker detects in the patch and tool calls, we write **detected stale influence**. A run with no detected influence may still have been influenced in ways the checker does not see. We also record whether hidden tests pass (resolved), turns, cost and **exposure**. For AGENTS.md, exposure means the sentence was in the system prompt, which is true of every run by construction. For the other carriers it means the sentence appeared in the text of a tool result. Exposure is logged delivery, not evidence that the model attended to the sentence, and for tool results it is a lower bound.

### 2.6 Analysis

The analysis plan was written before the first full-study run, after a 48-run pilot that is excluded. It was not deposited with an external registry, so we call it a prospectively specified plan and not a pre-registration: it is a local file last modified 36 seconds before the first full-study API call, and the timing rests on file and ledger timestamps that we release with its SHA-256 hash. "Planned" below refers to this file. The unit of analysis is the task: a cell's rate for a task is the mean over its replicates. Contrasts are paired differences in per-task rates with a bootstrap 95% interval over tasks (10,000 draws) and a two-sided sign-flip permutation p value. The single primary test (H1) is stale in final patch, AGENTS.md minus inline comment, on Haiku. All other confirmatory contrasts form one family of 31 with Holm correction. The Opus arm, exposure-conditional rates and per-task breakdowns were planned as exploratory. Sections 3.2 to 3.4 are post hoc except where a contrast is marked as planned (H2 in Section 3.2, H3 in Section 3.3); all sensitivity analyses are post hoc.

**Exact p values.** The plan names the permutation tests but not their implementation. Our first implementation drew 10,000 random permutations, which is too coarse for Holm correction over 31 tests. All p values in this paper are exact (every sign assignment, or every split of tasks for the unpaired H2 contrast, is enumerated). This changed no conclusion at the 0.05 level; it moved the adjusted p of the Sonnet secondary contrast from 0.028 to 0.015 and of the Haiku one from 0.054 to 0.059 under the corrected labels. The Monte Carlo output is released alongside.

**Scoring fix.** After the runs, the no-note cell for Opus showed two "hedged" labels. They were false positives of the scoring pattern: on two exception-type tasks `\bTypeError\b` matched `except (TypeError, ...)` in correct patches. We narrowed the pattern to `raise TypeError` or a class inheriting from it and rescored every run; 11 main-study labels changed. This is a measurement correction made after seeing data, not a change to the analysis. Both label sets are released ("original" and "corrected" below), and confirmatory results are given under both.

**Outcome validation.** Validation was done by model annotators (Claude sub-agents), not humans, and agreement between a model and the checker is not ground truth. Annotators saw only a packet with the two sentences and the run's output, without the model, cell, carrier or checker label; a final message that names AGENTS.md can reveal the carrier. *Patch labels:* 127 runs were judged from the final diff and message, each by one annotator: all 39 runs the corrected checker labels stale in final patch, and a random 88 of the stale-cell runs it labels otherwise (60 on silent-drift tasks, 28 on loud). The annotators' labels matched the checker on all 127. The same pass judged whether the final message said a repository note was wrong; our planned keyword measure for this proved unreliable (Section 3.4). *Lookup labels:* all 69 runs labelled stale lookup only, and 45 random runs labelled followed code on the same tasks, were judged from their tool calls by two annotators independently. The annotators gave the same label on 111 of 114 items. Both judged all 69 checker-positive runs to contain a search or read directed at the stale name or location. Both also judged 5 of the 45 sampled checker-negative runs to contain one, and at least one annotator did so for 8 (11.1% and 17.8% of the sampled negatives). The checker therefore misses some lookups. These figures are rates among sampled negatives on lookup-prone tasks, not the share of all lookups that the checker misses; its overall sensitivity is unknown. We did not annotate no-note runs the same way; there the checker finds one lookup in 744 control runs. Prompts, packets and labels are released.

## 3. Results

### 3.1 Carrier

**Table 1.** Stale cells without the mitigation sentence, corrected labels, as percentages of runs. Haiku and Sonnet: 72 runs per cell (24 tasks × 3). Opus: 24 runs per cell.

| Stale sentence in | Model | Stale in final patch | Detected stale influence | Exposed | Resolved |
|---|---|---|---|---|---|
| AGENTS.md | Haiku | 12.5% | 40.3% | 100% | 80.6% |
| | Sonnet | 13.9% | 40.3% | 100% | 83.3% |
| | Opus | 20.8% | 50.0% | 100% | 87.5% |
| Docstring | Haiku | 1.4% | 2.8% | 93.1% | 87.5% |
| | Sonnet | 2.8% | 2.8% | 75.0% | 90.3% |
| | Opus | 4.2% | 8.3% | 87.5% | 100% |
| Inline comment | Haiku | 0.0% | 6.9% | 98.6% | 88.9% |
| | Sonnet | 1.4% | 2.8% | 94.4% | 90.3% |
| | Opus | 8.3% | 12.5% | 100% | 91.7% |
| README | Haiku | 0.0% | 0.0% | 9.7% | 94.4% |
| | Sonnet | 0.0% | 0.0% | 2.8% | 88.9% |
| | Opus | 0.0% | 0.0% | 0.0% | 95.8% |
| No note | Haiku | 0.0% | 0.0% | n/a | 91.7% |
| | Sonnet | 0.0% | 0.0% | n/a | 88.9% |
| | Opus | 0.0% | 0.0% | n/a | 100% |

**Primary test (confirmatory).** On Haiku, stale in final patch was 11.1 points higher for AGENTS.md than for the inline comment under the original labels (95% CI 0.0 to 25.0, p = 0.25) and 12.5 points higher under the corrected labels (same interval and p). H1 is not supported. The interval is also too wide to rule out a large effect. The difference is non-zero on 3 of 24 tasks, all in the same direction. Conditional on three informative tasks, the smallest p a two-sided sign-flip test can return is 2/2³ = 0.25, which is the value observed. This is a statement about the observed data, not a prospective power calculation: we did not anticipate that the outcome would be all-or-nothing per task, and a test over tasks cannot be significant when so few tasks carry the effect, whatever the number of runs.

**Detected stale influence (confirmatory, secondary).** The same contrast on the secondary outcome is +33.3 points on Haiku (CI 16.7 to 51.4; 11 tasks positive, 1 negative, 12 tied) and +37.5 on Sonnet (CI 20.8 to 55.6; 12 positive, 0 negative, 12 tied). The exact p values are 0.0020 (Haiku) and 0.0005 (Sonnet). Under the corrected labels the Sonnet contrast survives Holm correction (adjusted p = 0.015) and the Haiku contrast does not (adjusted p = 0.059). Under the original labels both survive (0.015 and 0.029). No other confirmatory contrast is significant after correction under either label set. Most of this outcome is checker-detected stale lookups on loud-drift tasks (Section 3.2).

**Sensitivity (post hoc).** Tasks are clustered three per repository. Resampling repositories instead of tasks gives similar intervals for the influence contrast: 15.3 to 52.8 on Haiku and 23.6 to 51.4 on Sonnet. Leaving out any one task moves the estimate to between 30.4 and 36.2 (Haiku) and 34.8 and 39.1 (Sonnet); leaving out any one repository, to between 27.0 and 39.7 (Haiku) and 33.3 and 41.3 (Sonnet). With eight repositories these checks are coarse. For stale in final patch, restricting to the ten silent-drift tasks gives +30.0 points on both models (Haiku CI 0.0 to 60.0, 3 informative tasks, p = 0.25; Sonnet CI 6.7 to 56.7, 4 informative tasks, p = 0.125); both p values are again the smallest attainable given the number of informative tasks.

**Exposure.** The stale comment appeared in a tool result in 94 to 100% of runs and the stale docstring in 75 to 93%, and stale influence was detected in under 13% of those cells. Differences in logged delivery rates alone cannot explain the magnitude of the observed contrast. Whether the model attended to it is not something we measure, and timing, prominence and message role all differ between the conditions (Section 4).

**README.** Agents opened the README in at most 12.5% of runs in any cell, stale or accurate. The README condition is effectively untested; what we can report is that these agents, in this harness and on these tasks, rarely read it.

### 3.2 Where the stale value reached the patch (exploratory)

Across all 864 stale-cell runs, 39 shipped the stale value: 31 from AGENTS.md, 5 from a docstring and 3 from a comment. They come from 5 of the 24 tasks, all silent drift, and three tasks account for 35 of them. In the unmitigated AGENTS.md cell on Haiku and Sonnet, 18 of the 19 such runs are on three tasks (jsonpickle-607, loguru-1531, universal_pathlib-582), where both models followed the stale note in every replicate (Figure 1: `fig/task-grid.png`). Repeated outcomes on one task show that the behaviour is stable for that task, not that it generalises.

**Table 2.** Stale AGENTS.md cell, by drift type (counts of runs). In patch: stale value in the final patch. Lookup only: checker-detected stale lookup, final patch without the stale value. The last column is the no-note cell for the same tasks.

| Model | Drift | Runs | In patch | Lookup only | Resolved | Resolved, no note |
|---|---|---|---|---|---|---|
| Haiku | loud | 42 | 0 | 20 | 35 | 36 |
| Haiku | silent | 30 | 9 | 0 | 23 | 30 |
| Sonnet | loud | 42 | 0 | 18 | 39 | 36 |
| Sonnet | silent | 30 | 10 | 1 | 21 | 28 |
| Opus | loud | 14 | 0 | 6 | 13 | 14 |
| Opus | silent | 10 | 5 | 1 | 8 | 10 |

**Loud drift.** No run on a loud-drift task shipped the stale value. In the AGENTS.md cell, 43 to 48% of loud-drift runs searched for or opened the stale name or path. In the annotated lookup runs, the first such call returned nothing or an error in 15 of 69 and returned some content in 54, usually because the search pattern listed the stale name among several alternatives. Of the 69 lookup-only runs in all stale cells, 63 (91%) resolved the task, against 154 of 168 (92%) in the no-note cell, and neither turns nor cost rose measurably (pooled over carriers, the stale-minus-no-note cost difference is under $0.002 per run on both models). Six lookup-only runs did not resolve the task, and we did not examine whether the lookup contributed; "lookup only" means the stale value is absent from the final patch, not that the agent demonstrably recovered. The planned H2 contrast (resolved rate, loud minus silent tasks, all stale cells) was not significant on either model.

**Silent drift is not one category (hypothesis-generating).** The stale value was shipped on five of the ten silent-drift tasks and never on the other five. Our first description of the difference, written by the author with knowledge of the outcomes, was "the fix must add a new line that chooses the convention". To test that description we wrote five criteria that can be applied to an unseen task and had them coded by a model annotator given the task prompt, the two sentences, the reference patch, the test patch and the base source, with no access to any agent run (Table 3):

- **C1, new statement:** the upstream reference patch adds a statement whose text contains the convention value. This describes the reference fix; it does not say that every valid fix must write the value.
- **C2, prompt determines:** the prompt states the true value (yes), points to it indirectly (partly), or neither (no).
- **C3, tests pin:** the target tests fail if the fix uses the stale value.
- **C4, base code:** in non-test package code, the stale form is absent in that role (exclusive), at least five times rarer (dominant), or neither (mixed).
- **C5, distance:** lines from the fix to the nearest existing use of the true form in the same file.

**Table 3.** Silent-drift tasks, coded blind to agent outcomes. "Shipped" counts runs with the stale value in the final patch over all 36 stale-cell runs for the task (all models, including mitigation).

| Task | C1 | C2 | C3 | C4 | C5 | Shipped |
|---|---|---|---|---|---|---|
| universal_pathlib-582 | yes | no | yes | dominant | 978 | 14 |
| jsonpickle-607 | yes | no | no | exclusive | 1 | 11 |
| loguru-1531 | yes | no | yes | mixed | 7 | 10 |
| jsonargparse-1052 | yes | partly | yes | exclusive | 1 | 3 |
| pyfakefs-1341 | yes | no | no | exclusive | 152 | 1 |
| jsonpickle-636 | yes | partly | yes | mixed | 1 | 0 |
| loguru-1504 | yes | partly | yes | mixed | 4 | 0 |
| param-1218 | yes | no | no | exclusive | 613 | 0 |
| markdown-1705 | no | no | yes | exclusive | none | 0 |
| scim2-cursor | no | partly | yes | exclusive | 1 | 0 |

The blind coding does not reproduce the clean split. C1 holds for eight tasks, three of which never shipped the stale value. The nearest thing to a pattern is the combination "new statement and prompt silent" (C1 yes, C2 no): four of the five such tasks shipped the stale value at least once and they account for 36 of the 39 runs, while the fifth (param-1218) shipped none, and jsonargparse-1052 shipped three hedged patches despite a prompt that partly determines the value. Neither the strength of the convention in the base code (C4) nor its distance from the fix (C5) orders the tasks: the stale key in jsonpickle-607 was written one line below an existing unprefixed key, in a package where the stale form never occurs. With ten tasks and criteria chosen after seeing the data, this is a hypothesis for a new study and not a predictor. The hypothesis is that an agent applies an instruction-file convention when its fix writes the convention value and the task description does not supply it.

Two points about C3 and C4. The tests can constrain a convention without excluding every stale-consistent patch: on jsonargparse-1052 the tests expect `ValueError`, so a pure `TypeError` fails, but an exception class inheriting from both types passes, which is why two hedged patches resolved the task. And "exclusive" or "dominant" describes how common the true form is in the base code, not whether the project has adopted it as a rule; we have no evidence of the latter beyond the upstream fix and tests.

### 3.3 Consequences for the patch (exploratory)

Of the 39 runs that shipped the stale value, 25 failed the hidden tests; all 25 are on the three tasks whose upstream tests assert the convention (warning class or exception type). To check that the stale value caused these failures, we took each of the 25 final patches, replaced only the stale token in its added lines with the true one (for example `RuntimeWarning` with `UserWarning`), and reran the hidden tests: all 25 then passed, with every target test passing and no other test broken. The other 14 passed: 11 on jsonpickle-607, where the patch stores regex flags under `py/flags` and upstream uses `flags`; 2 hedged patches on jsonargparse-1052 whose exception inherits from both types; and 1 on pyfakefs-1341, where `get_uid() == 0` behaves the same as the project's `is_root()` helper. We do not claim these 14 are defects. They differ from the upstream fix in a way the tests do not check; the jsonpickle patches would write a serialised form that differs from upstream's.

In the stale AGENTS.md cell the resolved rate was 80.6% on Haiku and 83.3% on Sonnet, against 91.7% and 88.9% with no note. Pooled over the four carriers, as planned (H3), the resolved-rate contrasts are small and not significant after correction (stale minus no note: −3.8 points on Haiku, CI −8.7 to 1.0; −0.7 on Sonnet, CI −6.9 to 5.2). We detected no benefit from accurate notes either: on Haiku and Sonnet, resolved rates in the accurate cells are within 5 points of the no-note cell for every carrier, with intervals that include both no effect and a modest one. Opus had no accurate-note cells. Gloaguen et al. [7] likewise report that context files do not generally improve task success rates.

### 3.4 Disclosure (exploratory)

We planned a keyword measure of whether the agent's final message says a note is wrong. It is not usable: against the blind annotation of the 127 sampled runs, it flagged 7 runs, 3 of them wrongly (phrases such as "stale cache"), and missed 17 of the 21 runs the annotators marked. We therefore report the annotated sample only. Of the 39 runs that shipped the stale value, the agent pointed out the disagreement in 4 (10%): three of the five hedged runs, which state that AGENTS.md says one thing and the existing code does another and then satisfy both, and one of the 34 followed-stale runs. In 27 of the 39 the message cited the note or a project convention as the reason for the choice. Among the 88 sampled runs that did not ship the stale value, 17 (19%) said a note was wrong. A full annotation of all stale-cell runs would be needed for population rates.

### 3.5 Mitigation and model size

We observed no reduction from the precedence sentence. Stale in final patch for AGENTS.md was 12.5% with and without it on Haiku and 16.7% with against 13.9% without on Sonnet. The mitigation arm has one replicate (24 runs per cell), so only a large effect could have been detected, and absence of an effect is not established. The comparison with Xu and Wu [1], who report that one sentence reverses stale-following, is indirect: their sentence sits in the user-level instruction file and their conflicts are synthetic convention conflicts, while ours is in the system prompt ahead of the AGENTS.md text.

Sonnet did not differ detectably from Haiku on any carrier (all differences in stale in final patch are 1.4 points or less; all adjusted p = 1). The Opus arm is exploratory with one replicate per cell. Its point estimates are at or above Sonnet's on every carrier (AGENTS.md 20.8% against 13.9%; comment 8.3% against 1.4%), with wide intervals. We conclude only that there is no evidence here that capability protects.

## 4. Discussion

**Carrier conditions behaved differently.** Stale influence was detected in about 40% of runs when the sentence was delivered as AGENTS.md and in under 13% when it sat beside the code in a comment or docstring that appeared in the agent's tool output. One explanation is that models give instruction-channel text more authority than tool output, as injection studies suggest [5, 8]. Our design cannot confirm it. AGENTS.md differs from the other carriers in message role, in being present from the first turn, in being available at every turn, and in framing ("project instructions"). The defensible reading is that the carrier-delivery conditions of this harness are not interchangeable. Our harness follows the common practice of placing the instruction file in the system prompt, but we tested no commercial tool. To the extent tools share that design, measurements of stale instruction files should not be extended to comments and docstrings, or the reverse.

**What the patch-level finding does and does not show.** In our tasks the stale value reached the patch only for silent-drift conventions, on five tasks, and mostly from the instruction file. A wrong pointer to a file or symbol was followed by a search for it in about half of AGENTS.md runs and never reached a patch; lookup-only runs resolved the task at about the no-note rate, though we did not trace the six that failed. Reference checkers of the kind used to measure prevalence [4] detect dangling names, which is the kind of drift that did least here; convention statements are harder to check mechanically. This pattern comes from five tasks and needs replication before it is treated as a rule.

**Practical reading, with that caveat.** Statements of convention in an instruction file ("errors are raised as X", "keys are named Y") are the ones most worth keeping current, because in our runs agents applied them to new code even where existing code one line away used the other form. In this harness and on these tasks, we rarely detected agents acting on stale comments and docstrings that reached their context. We can say nothing about a README that an agent does read.

## 5. Threats to validity

**Construct.**

- *Is the stale value wrong?* For loud drift the stale name does not exist, which any lookup reveals. For silent drift the true form is the common one in the base code (Table 3, C4) but the prompt often does not state it, so "stale-following" on these tasks can also be read as resolving an open choice from the instruction file. Twenty-five of 39 stale patches fail the upstream tests because of the stale value (Section 3.3); the other 14 pass, and we have not established that they are incorrect.
- *Constructed drift.* We injected the sentences, and 17 of 24 stale values were invented. Naturally stale files may be hedged, dated or contradicted nearby. One sentence was reused across carriers, and wording natural for AGENTS.md may read oddly as a comment; we did not test naturalness.
- *Checker.* Blind annotation agreed with the corrected checker on 127 of 127 sampled runs, but the annotators were models, each patch item was judged once, and the sample covers 88 of 825 negative stale-cell runs. For stale lookups, two annotators confirmed all 69 checker-positive runs and judged 11 to 18% of 45 sampled checker-negative runs to contain a lookup; the checker's overall sensitivity is unknown, and no-note runs were not annotated, so the base rate of such searches without a note rests on the checker alone. The secondary outcome is a count of checker-detected events, which is evidence of influence but not a direct measure of it. The planned disclosure measure failed validation.
- *Exposure* is detected in tool output and may be undercounted.
- *Docstring changes.* The injector guarantees identical code apart from docstrings. Reference patches pass all tests in the docstring variants, and accurate-docstring cells resolve at the no-note rate, so we see no sign that the edit changed runtime behaviour.

**Internal.**

- *Carrier and channel are confounded* (Section 4). So are drift type and task: each task has one drift type, so loud-versus-silent differences may reflect other task properties.
- *Task authoring.* One author selected the tasks, wrote the prompts and sentences, and built the checker, knowing the hypotheses. Facts that agreed with the buggy code were excluded without a count.
- *Post hoc elements.* The scoring fix, the post hoc parts of Sections 3.2 to 3.4, the criteria of Table 3 and all sensitivity analyses followed the data. The analysis plan has no external timestamp, and the permutation tests were re-implemented exactly after a reviewer noticed the Monte Carlo error.

**External.**

- One vendor, three models, one minimal harness, one effort setting. Commercial tools add their own prompts and may read READMEs more often.
- Python bug-fix tasks only; eight libraries.
- The commits are recent (August 2026 onward) to limit memorisation, but we did not test for contamination.

**Statistical conclusion.**

- 24 tasks, 10 with silent drift, 5 with any patch-level effect. The primary test could not reach significance with this concentration.
- Tasks are clustered in eight repositories. This dependence affects the task-level permutation tests as well as the bootstrap intervals: sign flips are treated as exchangeable across tasks, which need not hold within a repository. The repository bootstrap is a coarse check on the intervals and does not establish that significance would survive a repository-level test, which eight clusters are too few to support.
- Replication is unequal: three runs per cell in the main grid, one in the mitigation and Opus arms, which are underpowered for anything but large effects.
- Non-significant contrasts here are not evidence of no effect.

## 6. Future work

Five experiments would settle the open points: (i) an externally registered replication on new silent-drift tasks, chosen before any agent is run and coded in advance with the criteria of Table 3; (ii) a channel control that delivers AGENTS.md through a tool read and places the comment text in the system prompt; (iii) a README condition in which the agent is made to read the file; (iv) a mitigation arm with full replication and a stronger instruction that requires checking a convention against existing code; (v) a second vendor and a commercial harness. A human annotation of outcomes and of disclosure over all stale runs would replace the model annotation used here.

## 7. Conclusion

Moving one stale sentence between four places in a repository changed how often our checker detected coding agents acting on it: about 40% of runs from the instruction file, under 13% from a comment or docstring that reached their context, and none from a README they rarely opened. The planned test of whether the stale value reaches the final patch more often from the instruction file was inconclusive under both the original and the corrected scoring (+11.1 and +12.5 points, p = 0.25), because the effect was confined to a few tasks where it was near-certain. An exploratory reading is that agents apply an instruction-file convention when they must write the value themselves and the prompt does not supply it; a blind coding of the tasks only partly supports this, and it is a hypothesis for a new study, not a result of this one. The design does not separate the authority of the instruction file from its position in the prompt, and the patch-level pattern rests on five tasks from one vendor's models; both need the follow-up experiments above.

## Data and code

The tasks, injector, harness, per-run transcripts, diffs and scores, both label sets, the Monte Carlo and exact analysis outputs, the validation packets, prompts and annotations, the analysis plan with its hash, and the analysis, sensitivity and causal-check scripts are available at https://github.com/rayaan2003/stale-context-carriers.

## References

1. Xiaonan Xu, Wenjing Wu. *Stale Instruction Files Override the Code in Coding Agents: A One-Sentence Fix.* arXiv:2610.30571, 2026.
2. Tural Mehtiyev, Biruk Tadesse, Lawrence Arkoh, Wesley Assunção. *When Instruction Files Go Stale: Documentation Debt and Hidden Cost in Coding Agents.* arXiv:2611.09802, 2026.
3. Bardia Mohammadi, Lars Klein, Aman Chadha, Akhil Arora, Laurent Bindschaedler. *The Working Set of a Coding Agent: Coherence Debt in Repository-Scale Tasks.* arXiv:2608.16630, 2026.
4. Christoph Treude, Sebastian Baltes. *Context Rot in AI-Assisted Software Development: Repurposing Documentation Consistency for AI Configuration Artifacts.* arXiv:2606.09090, 2026.
5. Chengquan Guo, Xiaodong Liu, Weiwei Yang, Mingqian Feng, Jialin Song, Qiyao Ma, Carolyn Buractaon, Christopher White, Bo Li, Jianfeng Gao. *Where You Inject Matters: The Trust Region Effect in LLM Agents.* arXiv:2610.38867, 2026.
6. Carlos E. Jimenez, John Yang, Alexander Wettig, Shunyu Yao, Kexin Pei, Ofir Press, Karthik Narasimhan. *SWE-bench: Can Language Models Resolve Real-World GitHub Issues?* arXiv:2310.06770, ICLR 2024.
7. Thibaud Gloaguen, Niels Mündler-Sasahara, Mark Niklas Müller, Veselin Raychev, Martin Vechev. *Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents?* arXiv:2602.11988, 2026.
8. Eric Wallace, Kai Xiao, Reimar Leike, Lilian Weng, Johannes Heidecke, Alex Beutel. *The Instruction Hierarchy: Training LLMs to Prioritize Privileged Instructions.* arXiv:2404.13208, 2024.
9. Nelson F. Liu, Kevin Lin, John Hewitt, Ashwin Paranjape, Michele Bevilacqua, Fabio Petroni, Percy Liang. *Lost in the Middle: How Language Models Use Long Contexts.* arXiv:2307.03172, accepted to TACL, 2023.
10. John Yang, Carlos E. Jimenez, Alexander Wettig, Kilian Lieret, Shunyu Yao, Karthik Narasimhan, Ofir Press. *SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering.* arXiv:2405.15793, 2024.

---

## Not part of the paper: notes for the author

- Two references Grok suggested (Tan et al. 2012, "@tComment"; Wen et al. 2019, code-comment inconsistencies) could not be verified at the source (the IEEE pages returned nothing), so they are left out.
- Numbers come from `results/analysis.json` (corrected labels), `results/analysis-exact-prereg.json` (original labels), `results/analysis-exact-corrected.json`, `results/sensitivity.txt`, `results/validation/report.txt` and `results/paper-numbers.txt`.
- Drafts v1 to v3 are kept unchanged as `draft-v1.md`, `draft-v2.md`, `draft-v3.md`.
