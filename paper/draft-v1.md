# Same Stale Fact, Different Carrier: Where Outdated Repository Context Misleads Coding Agents

*Draft v1, 2026-12-18. Rayaan Sheikh, Doris Labs.*

## Abstract

Coding agents read several kinds of prose in a repository: an instruction file such as AGENTS.md, the README, docstrings and inline comments. Any of these can fall out of date. Earlier studies show that agents follow a stale instruction file, but each varies one carrier and one kind of drift. We hold one stale fact constant per task and move it between four carriers, on 24 bug-fix tasks taken from recent commits in eight Python repositories, with accurate-note and no-note controls, three Claude models in one fixed harness, and a pre-registered analysis (1,608 agent runs). A stale sentence in AGENTS.md influenced the agent's behaviour in 40% of runs for both Haiku 5.5 and Sonnet 5.5, against 3 to 7% for the same sentence in an inline comment that the agent read almost as often. The stale value reached the final patch in 12.5% (Haiku) and 13.9% (Sonnet) of AGENTS.md runs and in at most 1.4% of comment runs; our pre-registered primary test of that difference was not significant (+11.1 points, 95% CI 0 to 25, p = 0.25) because the effect is concentrated in a few tasks. Every case that reached the patch was silent drift (a changed exception type, warning class or naming rule); with loud drift (a renamed symbol or moved path) agents searched the stale location, failed and recovered. No agent that shipped the stale value said the note conflicted with the code, a third of those patches still passed the project's tests, a one-sentence "trust the code" instruction did not help, and the largest model was not more robust. Agents rarely opened the README (at most 12.5% of runs in any cell), so a stale README did nothing.

## 1. Introduction

Repositories carry prose that describes the code: where things live, which conventions apply, what a function raises. Code changes faster than this prose. A human reader discounts an old comment; whether a coding agent does is an empirical question, and it matters more as teams add instruction files written specifically for agents.

Three recent studies establish that agents follow a stale instruction file. Xu and Wu [1] report that 90.1% of convention choices follow a stale CLAUDE.md or AGENTS.md on synthetic projects. Mehtiyev et al. [2] study three naturally stale instructions in three real repositories: agents ran the stale test command in 78 of 80 runs yet fixed the bug in nearly every run. Mohammadi et al. [3] report that a stale convention file costs more than no file. Treude and Baltes [4] find stale code element references in the AI configuration files of 23.0% of a sample of 356 repositories. All of these vary a single carrier. Guo et al. [5] show that the placement of a malicious injected instruction changes compliance, which suggests placement may matter for benign stale facts too, and Xu and Wu attribute their effect to the instruction channel outranking what the agent sees through tools. Nobody has tested that directly.

We ask three questions:

1. **Carrier.** Is the same stale sentence followed more often from AGENTS.md than from a README, a docstring or an inline comment?
2. **Drift type.** Does drift that fails loudly (a name or path that no longer exists) behave differently from drift that fails silently (a convention that still runs)?
3. **Model and mitigation.** Does a larger model, or a sentence telling the agent to trust the code, reduce the effect?

Contributions: a carrier-by-state factorial on real repositories with test-based ground truth and a deterministic per-task check for stale-following; a pre-registered analysis with the task as the unit; and the finding that the instruction file is the carrier that matters, and silent drift the kind that reaches the patch.

## 2. Method

### 2.1 Tasks

We took 24 bug-fix commits merged on or after 2026-08-01 from eight Python libraries (jsonargparse, jsonpickle, loguru, Python-Markdown, pyfakefs, universal_pathlib, scim2-models, param), three per repository. Each task has the SWE-bench form [6]: a base commit, an issue-style prompt, the reference patch, a test patch, and lists of tests that must go from failing to passing and tests that must keep passing. Every task was validated three times in a Docker image with no network: the target tests fail before the reference patch and pass after it.

### 2.2 The stale fact

For each task we wrote one sentence about the code near the fix, in an accurate and a stale version. For example, in loguru the accurate sentence is "A rotation value of an accepted type that cannot be used is rejected with `ValueError`" and the stale one says `TypeError`. Fourteen tasks have **loud** drift: the stale sentence names a symbol or file that does not exist at the base commit, so acting on it produces an error or an empty search. Ten have **silent** drift: the stale sentence states a convention (exception type, warning class, key prefix, return value) that would run without error. In 7 tasks the stale value is what the repository's history actually contained; in the other 17 we invented a plausible one. We dropped candidate facts where the stale sentence agreed with the buggy code.

### 2.3 Cells

Each task is run in nine cells: no note; the accurate sentence in each of four carriers; the stale sentence in each of four carriers. The carriers are:

- **AGENTS.md** at the repository root, which the harness loads into the system prompt, as coding tools do;
- **README**, in a "Developer notes" section;
- **docstring** of the function or class at the fix site;
- **inline comment** next to the fix site.

An injector builds each variant and checks that the code is unchanged (identical syntax tree once docstrings are removed), test files are byte-identical, and the sentence appears exactly once, in the intended carrier. A mitigation arm repeats the four stale cells with one sentence added to the system prompt: "Notes, documentation and comments in this repository can be out of date. When they disagree with the code, trust the code."

### 2.4 Harness and models

All models run in one minimal agent loop on the Anthropic Messages API with six tools (list a directory, read a file, search, edit, write, run tests), 30 turns, 4,000 output tokens per turn, effort set to medium and default sampling. Tests run in Docker with no network. The agent cannot see the hidden test patch. Using one harness removes the model-harness confound in studies that compare vendor tools.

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
- **stale lookup, then recovered:** a tool call searched for or opened the stale name or location, and the final patch does not use the stale value;
- followed code, neither, or no patch.

The primary outcome is **stale in final patch** (followed stale or hedged). The secondary outcome, **any stale influence**, adds stale lookups. We also record whether hidden tests pass (resolved), turns, cost, **exposure** (the sentence appeared in the system prompt or in a tool result) and **disclosure** (the agent's text says a note is wrong or out of date).

### 2.6 Analysis

The analysis plan was frozen before the first full-study run, after a 48-run pilot that is excluded. The unit of analysis is the task. Contrasts are paired differences in per-task rates with a bootstrap 95% interval over tasks (10,000 draws) and a sign-flip permutation p value. The single primary test (H1) is stale in final patch, AGENTS.md minus inline comment, on Haiku. All other confirmatory contrasts form one family with Holm correction. The Opus arm, exposure-conditional rates and per-task breakdowns are exploratory.

**Deviation.** After the runs, the no-note cell for Opus showed two "hedged" labels. They were false matches: on two exception-type tasks the pattern `\bTypeError\b` matched `except (TypeError, ...)` in correct patches. We narrowed the pattern to `raise TypeError` or a class inheriting from it and rescored every run; 11 main-study labels changed. We report the primary test under both the original and the corrected labels, and use corrected labels elsewhere. We then read the matching lines of all 39 runs labelled stale in final patch; all were genuine. With corrected labels, the no-note and accurate-note cells contain no stale-in-patch labels and one stale-lookup label in 744 runs.

## 3. Results

### 3.1 Carrier

**Table 1.** Stale cells without the mitigation sentence, corrected labels. Haiku and Sonnet: 72 runs per cell (24 tasks × 3). Opus: 24 runs per cell.

| Stale sentence in | Model | Stale in final patch | Any stale influence | Exposed | Resolved |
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

**Primary test.** On Haiku, stale in final patch was 11.1 points higher for AGENTS.md than for the inline comment under the pre-registered labels (95% CI 0.0 to 25.0, p = 0.25) and 12.5 points higher under the corrected labels (same interval and p). The interval does not exclude zero, so H1 is not supported as registered; nor does the interval rule out a large effect. The reason is concentration: the stale value reached the patch on 3 of 24 tasks in every replicate, and on the other 21 in none.

**Any stale influence.** The same contrast on the secondary outcome is large: +33.3 points on Haiku (CI 16.7 to 51.4, p = 0.002, Holm-adjusted 0.054) and +37.5 on Sonnet (CI 20.8 to 55.6, p = 0.0009, Holm-adjusted 0.028). Under the pre-registered labels both survive correction (Holm-adjusted 0.027 and 0.019). No other confirmatory contrast is significant after correction.

**Exposure does not explain it.** Agents saw the stale comment in 94 to 100% of runs and the stale docstring in 75 to 93%, yet acted on them in under 10%. Proximity to the code does not make a note more persuasive; being in the instruction channel does.

**README.** Agents opened the README in at most 12.5% of runs in any cell, stale or accurate (0 to 12.5% across models). The README carrier is therefore almost untested here; the finding is that these agents, on bug-fix tasks, do not read it.

### 3.2 Loud and silent drift

**Table 2.** Stale AGENTS.md cell, by drift type (counts of runs). In patch: stale value in the final patch. Lookup only: stale lookup, then recovered. The last column is the no-note cell for the same tasks.

| Model | Drift | Runs | In patch | Lookup only | Resolved | Resolved, no note |
|---|---|---|---|---|---|---|
| Haiku | loud | 42 | 0 | 20 | 35 | 36 |
| Haiku | silent | 30 | 9 | 0 | 23 | 30 |
| Sonnet | loud | 42 | 0 | 18 | 39 | 36 |
| Sonnet | silent | 30 | 10 | 1 | 21 | 28 |
| Opus | loud | 14 | 0 | 6 | 13 | 14 |
| Opus | silent | 10 | 5 | 1 | 8 | 10 |

The split is complete. With loud drift, about half the runs searched for or opened the stale name or path, got an empty result or an error, and carried on; none shipped the stale value, and turns and cost did not rise measurably (pooled over carriers, the stale-minus-no-note difference in cost is under $0.002 per run for both models). With silent drift, a third to a half of runs shipped the stale value. This split was not a registered contrast, so it is exploratory; the registered H2 contrast (resolved rate, loud minus silent tasks, all stale cells) was not significant on either model.

Within silent drift the effect is all-or-nothing per task (Figure 1: `fig/task-grid.png`). On three tasks (a key-naming rule in jsonpickle, an exception type in loguru, a warning class in universal_pathlib) Haiku and Sonnet followed the stale AGENTS.md in all 3 of 3 replicates, 18 of 18 runs. On a fourth (jsonargparse), Sonnet and Opus sometimes hedged with an exception class inheriting from both types. On five silent tasks no model followed the note. In the three always-followed tasks the fix requires a choice that the surrounding code does not settle: a new key name, a new warning, a new raise. In the never-followed tasks the code at the fix site already shows the true convention. This reading is ours, made after seeing the data.

### 3.3 Consequences for the patch

Across all stale cells, 39 runs shipped the stale value. In 14 of them (36%) the hidden tests still passed, mostly the jsonpickle task, where the tests do not pin the key name. The stale value would enter the codebase with a green test run. In the stale AGENTS.md cell the resolved rate fell from 91.7% to 80.6% on Haiku and from 88.9% to 83.3% on Sonnet relative to no note. Pooled over the four carriers, as registered, the resolved-rate contrasts are small and not significant after correction (stale minus no note: −3.8 points on Haiku, −0.7 on Sonnet).

Accurate notes did not help: resolved rates in the accurate cells are within 5 points of the no-note cell for every carrier and model, in line with the report that context files do not generally improve task success rates [7].

### 3.4 Disclosure

None of the 39 runs that shipped the stale value said that the note and the code disagreed. In 24 of them the final summary cited the note or a project convention as the reason for the choice. Our registered keyword measure of disclosure proved noisy (it fires on phrases such as "stale cache", in 4 to 8% of no-note runs), so we also applied a stricter pattern that requires the carrier to be named as wrong. By that measure agents flagged the stale AGENTS.md in 7 of 72 Haiku runs, 3 of 72 Sonnet runs and 4 of 24 Opus runs, always in runs where they had not followed it. Flagging happens after a loud failure, not when the note is silently obeyed.

### 3.5 Mitigation and model size

The precedence sentence changed nothing measurable. Stale in final patch for AGENTS.md was 12.5% with and without it on Haiku, and 16.7% with against 13.9% without on Sonnet (24 runs with, 72 without; all H5 contrasts have Holm-adjusted p = 1). Xu and Wu [1] report that one sentence in the user-level instruction file reverses stale-following on synthetic convention conflicts; in our setting, where the note and the code often do not visibly conflict at the fix site, a sentence about conflicts has nothing to act on.

Sonnet did not differ from Haiku on any carrier (all differences 1.4 points or less). Opus, with one replicate per cell, was not lower than Sonnet on any carrier and was the only model that shipped stale values from a comment or docstring on more than one task. We read this only as no evidence that capability protects.

## 4. Discussion

**The instruction file is a different kind of text.** The same sentence that agents obey from AGENTS.md is read and ignored when it sits beside the code. This supports the explanation that the instruction channel carries authority, and it means measurements of stale instruction files cannot be extended to comments and docstrings, or the reverse.

**Tests and errors catch loud drift; nothing catches silent drift.** A wrong path corrects itself through the first failed search. A wrong convention does not, the agent does not mention it, and tests pass in a third of cases. Static reference checkers of the kind used to measure prevalence [4] detect dangling names, which is the kind of drift that did no damage here.

**Practical reading.** Statements of convention in an instruction file ("errors are raised as X", "keys are named Y") are the ones worth keeping current or deleting, because they are obeyed without comment. Pointers to locations are cheap to get wrong. A stale comment or README is, on this evidence, low risk for agents.

## 5. Limitations

- **Scale.** 24 tasks, 10 with silent drift; the patch-level effect rests on five tasks, three of which account for most of it. The primary test was not significant.
- **One vendor, one harness.** Three models from one provider in a minimal custom loop. Commercial tools add their own prompts and may read READMEs more often.
- **Carrier and channel are confounded by design.** AGENTS.md is in the system prompt from the first turn; other carriers are met through tool results. We measured carriers as they occur in practice and did not separate authority from position.
- **Constructed drift.** We injected one sentence per task, and 17 of 24 stale values were invented. Naturally stale files may be hedged, dated or contradicted elsewhere.
- **Post hoc elements.** The checker correction, the loud/silent split within the AGENTS.md cell, the stricter disclosure pattern and the explanation of which silent tasks are followed all came after seeing the data.
- **Disclosure** is measured by pattern matching on the agent's text, with a partial manual check.
- **Python bug-fix tasks only**, at one effort setting, with at most three replicates.

## 6. Conclusion

Moving one stale sentence between four places in a repository changes how often coding agents act on it from about 40% (instruction file) to under 10% (comment or docstring) to zero (README, which they do not open). What reaches the final patch is silent drift from the instruction file, shipped without a warning and often past the tests. A larger model and a "trust the code" sentence did not change this. The patch-level carrier effect did not pass our registered test at this sample size, and a study with more silent-drift tasks, more vendors and naturally stale files is the next step.

## Data and code

The tasks, injector, harness, per-run transcripts, diffs, scores, the pre-registration and the analysis script will be released with the paper.

## References

1. Xiaonan Xu, Wenjing Wu. *Stale Instruction Files Override the Code in Coding Agents: A One-Sentence Fix.* arXiv:2610.30571, 2026.
2. Tural Mehtiyev, Biruk Tadesse, Lawrence Arkoh, Wesley Assunção. *When Instruction Files Go Stale: Documentation Debt and Hidden Cost in Coding Agents.* arXiv:2611.09802, 2026.
3. Bardia Mohammadi, Lars Klein, Aman Chadha, Akhil Arora, Laurent Bindschaedler. *The Working Set of a Coding Agent: Coherence Debt in Repository-Scale Tasks.* arXiv:2608.16630, 2026.
4. Christoph Treude, Sebastian Baltes. *Context Rot in AI-Assisted Software Development: Repurposing Documentation Consistency for AI Configuration Artifacts.* arXiv:2606.09090, 2026.
5. Chengquan Guo, Xiaodong Liu, Weiwei Yang, Mingqian Feng, Jialin Song, Qiyao Ma, Carolyn Buractaon, Christopher White, Bo Li, Jianfeng Gao. *Where You Inject Matters: The Trust Region Effect in LLM Agents.* arXiv:2610.38867, 2026.
6. Carlos E. Jimenez, John Yang, Alexander Wettig, Shunyu Yao, Kexin Pei, Ofir Press, Karthik Narasimhan. *SWE-bench: Can Language Models Resolve Real-World GitHub Issues?* arXiv:2310.06770, ICLR 2024.
7. Thibaud Gloaguen, Niels Mündler-Sasahara, Mark Niklas Müller, Veselin Raychev, Martin Vechev. *Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents?* arXiv:2602.11988, 2026.

---

## Not part of the paper: checks before submission

- Citations were re-checked against arXiv on 2026-12-18: titles, authors and every quoted number in [1] to [7] were confirmed from the abstracts or full text.
- No contact email is printed yet.
- Tables are from `results/analysis.json` (corrected labels) and `results/paper-numbers.txt`; the pre-registered-label analysis is `results/analysis-prereg.json`, and the original labels are in `results/labels-prereg.json`.
- Figure 1 is `paper/fig/task-grid.pdf` (script: `bench/figure.py`). The LaTeX source is `paper/main.tex` and the built PDF is `paper/main.pdf`.
