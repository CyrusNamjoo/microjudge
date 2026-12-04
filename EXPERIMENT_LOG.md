# Experiment log

One entry per experiment, including failures. Results are copied from
`results/<run>/metrics.json`; never typed by hand.

Template:
```
## EXP-NNN <title> — <date> — <status: planned | running | done | failed>
Hypothesis:
Config: (verifier, dataset/split, n, threshold source, git SHA)
Result: (table from `python -m microjudge.eval.compare ...`)
Conclusion:
Follow-ups:
```

---

## EXP-000 Harness smoke test — 2026-12-01 — done
**Hypothesis.** The evaluation pipeline runs end-to-end without model weights.
**Config.** `constant-supported` verifier on `data/domain/schema_example.jsonl` (3 synthetic examples); unit tests with an oracle verifier.
**Result.** CLI completes; constant baseline gives balanced accuracy 0.500 as expected; oracle gives 1.000; 26/26 unit tests pass.
**Note (failure recorded).** The first version of the temperature-scaling unit test was wrong: it generated scores from labels, so sharper scores were always better and the fitted temperature hit the grid floor. Fixed by drawing labels from calibrated probabilities. The code under test was correct.
**Conclusion.** Harness ready for real verifiers. Says nothing about model quality.

## EXP-001 Reproduce published baselines on LLM-AggreFact — done (G1 met)
**Hypothesis (gate G1).** Our MiniCheck-Flan-T5-L macro balanced accuracy on LLM-AggreFact test is consistent with the published leaderboard value (≈75.0, 2026-05 snapshot).
**Plan.** notebooks/kaggle_baselines.md, cells 2–4.
**Attempt 1 (2026-12-02, Kaggle smoke run, 200 dev examples) — failed before inference.**
Install and unit tests passed on Kaggle (Python 3.13). `load_dataset("lytang/LLM-AggreFact")` raised
`DatasetNotFoundError: ... is a gated dataset on the Hub`. Cause: dataset is gated; no HF token set.
Fix: accept terms + `HF_TOKEN` secret (notebook updated); loader now raises an explanatory error.
No model results yet.
**Attempt 2 (2026-12-02, same smoke config) — pipeline OK.**
Output: `minicheck-flan-t5-large on llm-aggrefact/dev (n=200): BAcc 0.760 [0.558, 0.974]`
(run `20261201T235102Z_minicheck-flan-t5-large_llm-aggrefact-dev`).
Interpretation: end-to-end path works (dataset access, MiniCheck API, metrics, outputs).
The number is **not** evidence about model quality: the CI is ~0.42 wide, most likely because
the first 200 dev rows come from one component dataset with very few negative examples
Confirmed from metrics.json: positive_rate 0.965, only 7 negative examples, all 200 rows from
`llm-aggrefact/AggreFact-CNN`.
Lesson: `--limit` takes the first N rows; smoke tests are fine, but any subsample used for
numbers must be stratified by source. Added `--sample-per-source N` (seeded) to `eval/run.py`.

**Attempt 3 (2026-12-02) — stratified subset, 100 per source, test split.**
Run `20261201T235835Z_minicheck-flan-t5-large_llm-aggrefact-test-sps100`, n=1100 (11 sources × 100), threshold 0.5.
Pooled BAcc 0.793 [0.768, 0.816]. **Macro BAcc 0.769** (leaderboard headline metric; CI pending, see below).

| Source | Ours (n=100) | Published* | Δ |
|---|---|---|---|
| AggreFact-CNN | 0.834 | 0.699 | +13.5 |
| AggreFact-XSum | 0.740 | 0.743 | −0.3 |
| TofuEval-MediaS | 0.758 | 0.736 | +2.2 |
| TofuEval-MeetB | 0.708 | 0.773 | −6.5 |
| Wice | 0.744 | 0.722 | +2.2 |
| Reveal | 0.926 | 0.862 | +6.4 |
| ClaimVerify | 0.751 | 0.746 | +0.5 |
| FactCheck-GPT | 0.870 | 0.747 | +12.3 |
| ExpertQA | 0.571 | 0.590 | −1.9 |
| Lfqa | 0.879 | 0.852 | +2.7 |
| RAGTruth | 0.674 | 0.780 | −10.6 |
| **Macro** | **0.769** | **0.750** | **+1.9** |

\*Published = MiniCheck-Flan-T5-L row of an LLM-AggreFact leaderboard mirror (imported 2026-05-29).
The column-to-dataset mapping is **assumed** from the official leaderboard's column order and is
consistent with distinctive values (ExpertQA lowest, Reveal highest); verify against
llm-aggrefact.github.io before citing.

Interpretation: macro is within ~2 points of the published value, so **G1 is tentatively met**.
Per-source differences of ±10 points are within plausible noise at n=100 per source
(per-source BAcc CIs are roughly ±10 points, wider where negatives are rare, e.g. CNN).
RAGTruth (−10.6) is flagged because the domain hypothesis depends on RAG-style data.

Follow-ups:
- Added `macro_bootstrap_ci` (stratified within source) and `python -m microjudge.eval.rescore RUN_DIR`
  to get the macro CI from saved predictions without rerunning the model.
- G1 is confirmed only if 0.750 lies inside the macro CI; the full test-split run gives the definitive number.

**Rescore (2026-12-02):** macro BAcc 0.769 **[0.735, 0.802]** (stratified bootstrap, 11 sources).
The published 0.750 lies inside the interval → **G1 met.**
Decision: skip the full ~29k-example test run for now to save GPU quota; the stratified
1,100-example subset (seed 0) becomes the standard comparison set for all baselines in the spike.
A full run is deferred to the final benchmark (Phase 4).
**Status: done.**

## EXP-001b Other baselines on the standard subset — done
HHEM-2.1-Open, LettuceDetect-base, MiniCheck-DeBERTa-v3-L on `llm-aggrefact/test --sample-per-source 100 --seed 0`;
compare with `python -m microjudge.eval.compare` (reference: MiniCheck-FT5).
Attempt 1 (2026-12-02) failed before inference: notebook used `!for v in ...; $v`, and IPython
substituted the Python variable `v` (left over from an earlier cell) into the shell command.
Fix: run shell loops in a `%%bash` cell (notebook guide updated). Not a code bug.

**Attempt 2 (2026-12-02) — LettuceDetect and MiniCheck-DeBERTa done; HHEM OOM-killed.**
Standard subset: LLM-AggreFact test, 100 per source, seed 0, n=1100, threshold 0.5 (no tuning).

| Verifier | Macro BAcc [95% CI] | Pooled BAcc [95% CI] | ECE | AURC | s/example (T4) | Δ pooled BAcc vs MiniCheck-FT5 [95% CI] |
|---|---|---|---|---|---|---|
| MiniCheck-Flan-T5-L | 0.769 [0.735, 0.802] | 0.793 [0.768, 0.816] | 0.139 | 0.135 | 0.467 | ref |
| LettuceDetect-base (ModernBERT) | 0.729 [0.695, 0.762] | 0.782 [0.757, 0.807] | 0.168 | 0.154 | 0.102 | −0.011 [−0.040, +0.016] |
| MiniCheck-DeBERTa-v3-L | 0.746 [0.709, 0.777] | 0.764 [0.739, 0.789] | 0.168 | 0.164 | 0.330 | −0.028 [−0.054, −0.004] |

Per source (n=100 each, so roughly ±10 points of noise per cell):

| Source | MC-FT5 | Lettuce | MC-DeBERTa |
|---|---|---|---|
| AggreFact-CNN | 0.834 | 0.706 | 0.696 |
| AggreFact-XSum | 0.740 | 0.703 | 0.674 |
| ClaimVerify | 0.751 | 0.690 | 0.782 |
| ExpertQA | 0.571 | 0.502 | 0.605 |
| FactCheck-GPT | 0.870 | 0.876 | 0.769 |
| Lfqa | 0.879 | 0.804 | 0.867 |
| RAGTruth | 0.674 | 0.807 | 0.778 |
| Reveal | 0.926 | 0.835 | 0.919 |
| TofuEval-MediaS | 0.758 | 0.752 | 0.733 |
| TofuEval-MeetB | 0.708 | 0.613 | 0.692 |
| Wice | 0.744 | 0.735 | 0.688 |

Observations (exploratory):
1. MiniCheck-FT5 is the strongest on this subset. The pooled gap to LettuceDetect is not
   distinguishable from noise; the gap to MiniCheck-DeBERTa is (CI excludes 0).
2. LettuceDetect is ~4.6x faster per example than MiniCheck-FT5 on GPU (0.10 vs 0.47 s).
   Its RAGTruth score (0.807) is highest, but it was trained on RAGTruth's train split, so this
   is in-distribution, not evidence of general strength. It is at chance on ExpertQA (0.502).
3. All three are noticeably miscalibrated at the default threshold (ECE 0.14–0.17). This is
   relevant to gate G3: calibration is a real gap, not a solved detail. Not yet tested whether
   temperature scaling fixes it.
4. Caveat: some inputs exceed LettuceDetect's 8,192-token limit (warning seen at 9,966 tokens);
   how the library truncates is not yet checked.
5. Δ column compares pooled BAcc; a paired macro comparison is a follow-up.

HHEM: process `Killed` (host RAM OOM) and notebook restarted. Cause: wrapper ran HHEM on CPU
with batch size 8 on inputs up to ~10k tokens. Fix: GPU when available, batch size 1
(`HHEM_DEVICE`, `HHEM_BATCH_SIZE` env overrides). Rerun pending.

**Attempt 3 (2026-12-02) — HHEM on T4 GPU, batch 1: CUDA OOM.** A single long example requested
5.5 GiB in self-attention (T5 attention memory is quadratic in input length; HHEM has no length cap).
Earlier runs' results survived the notebook restart.
Fix: per-example full-input scoring with an OOM fallback that chunks the document (400 words,
50 overlap) and takes max P(supported) over chunks; the count of chunked examples is written to
run.json (`n_chunked_fallback`). HHEM revision pinned to `de9a5e6ba9ba49531a022dba17e35ffeb2a6fad8`
(seen in the traceback). Reported HHEM numbers must state the fallback count (RQ-008).

**Attempt 4 (2026-12-02) — OOM fallback itself OOMed.** The first chunk failed with only 18 MiB free:
the failed full-length forward's tensors were still referenced while code ran inside the `except`
block, so `empty_cache()` could not release them. Estimated length of the failing document from the
6.89 GiB attention allocation (12 heads × L² × 4 bytes): L ≈ 12k tokens.
Fix (ADR-010 revised): chunk deterministically when the document exceeds 2,000 words
(`HHEM_MAX_WORDS`), so results don't depend on GPU size; any remaining OOM is handled after leaving
the `except` block. run.json key renamed to `n_chunked`.

**Attempt 5 (2026-12-02) — HHEM done.** Run `20261202T012556Z_hhem-2.1-open_llm-aggrefact-test-sps100`,
revision `de9a5e6…`, T4, batch 1; **38/1100 examples (3.5%) chunked** (documents > 2,000 words).

Complete baseline table, standard subset (n=1100, threshold 0.5, no tuning):

| Verifier | Macro BAcc [95% CI] | Pooled BAcc | ECE | AURC | s/example | Δ pooled vs MC-FT5 [95% CI] |
|---|---|---|---|---|---|---|
| MiniCheck-Flan-T5-L | **0.769** [0.735, 0.802] | 0.793 | 0.139 | 0.135 | 0.467 | ref |
| MiniCheck-DeBERTa-v3-L | 0.746 [0.709, 0.777] | 0.764 | 0.168 | 0.164 | 0.330 | −0.028 [−0.054, −0.004] |
| LettuceDetect-base | 0.729 [0.695, 0.762] | 0.782 | 0.168 | 0.154 | **0.102** | −0.011 [−0.040, +0.016] |
| HHEM-2.1-Open (chunked >2k words) | 0.717 [0.682, 0.755] | 0.779 | **0.094** | **0.123** | 0.120 | −0.014 [−0.040, +0.013] |

HHEM per source: CNN 0.656, XSum 0.736, ClaimVerify 0.781, ExpertQA 0.501, FactCheck-GPT 0.752,
Lfqa 0.858, RAGTruth 0.644, Reveal 0.866, MediaS 0.750, MeetB 0.585, Wice 0.762.

Observations:
1. Accuracy at a fixed 0.5 threshold and usefulness for abstention disagree. HHEM has the lowest
   macro BAcc but the best calibration (ECE 0.094) and the best risk–coverage ranking (AURC 0.123).
   A fixed 0.5 threshold may simply be wrong for some models; this needs dev-tuned thresholds before
   any ranking is final.
2. ExpertQA is near chance for every model except MiniCheck (0.50–0.61): a shared hard case worth
   inspecting in the error analysis.
3. Only MiniCheck-DeBERTa is distinguishable from MiniCheck-FT5 on pooled BAcc.

**Status: done.** Next: EXP-004 (dev runs → threshold + temperature on dev → evaluate on test; gate G3)
with the new `python -m microjudge.eval.calibrate DEV_RUN TEST_RUN`.

## EXP-002 Baselines on RAGTruth (ternary-derived; gate G2(b)) — 2026-12-02 — done (pending mapping audit)
**Hypothesis (G2(b)).** Among not-supported responses, binary verifier scores do not separate
*contradicted* from *unsupported* (AUROC CI includes 0.5).
**Config.** Official RAGTruth release (github.com/ParticleMedia/RAGTruth), test split, 300 per task type
(QA, Summary, Data2txt; seed 0; n=900). Ternary labels derived per ADR-003. Threshold 0.5.
The RAGTruth loader worked on first contact with the real files.

| Verifier | Macro BAcc [95% CI] | Pooled BAcc | Data2txt | QA | Summary | Subtype AUROC (contra vs unsup) [95% CI], n=318 |
|---|---|---|---|---|---|---|
| MiniCheck-FT5 | 0.586 [0.552, 0.620] | 0.682 | 0.507 | 0.586 | 0.665 | 0.464 [0.397, 0.527] |
| MiniCheck-DeBERTa | 0.600 [0.569, 0.632] | 0.624 | 0.528 | 0.631 | 0.642 | 0.526 [0.458, 0.593] |
| HHEM-2.1 | 0.635 [0.600, 0.669] | 0.671 | 0.574 | 0.691 | 0.640 | 0.565 [0.497, 0.627] |
| LettuceDetect | 0.763 [0.729, 0.794] | 0.792 | 0.804 | 0.805 | 0.679 | 0.493 [0.428, 0.558] |

**Conclusions.**
1. **G2(b) criterion met (provisionally):** every verifier's subtype AUROC CI contains 0.5. We found no evidence
   that binary scores separate the subtypes; a CI containing 0.5 does not prove chance-level performance (RQ-009). HHEM's lower bound (0.497) is the closest
   to showing a weak signal.
2. Expected, since none was built for this; it shows the gap exists, **not** that the distinction is learnable
   (Phase 1 question).
3. LettuceDetect leads on binary RAGTruth (0.763) but is trained on RAGTruth train: in-distribution (RQ-007).
   MiniCheck-FT5 is at chance on Data2txt (structured-data inputs serialised as JSON).
**Caveats.** Depends on the ADR-003 mapping, which is not yet hand-checked. Blind audit tool added:
`python -m microjudge.data.ragtruth_audit sample|score` (30 items, 10 per mapped label).
## EXP-003 Domain set v0 (enterprise policy) — in progress
### Document 1: apsc-erl (APSC emergency response leave guidance, paras 9–28, 794 words) — 2026-12-02
Questions: 18, written by Claude from the full document. Claims from three ChatGPT rounds (web search was
on in round 2; marked `chatgpt-forced-answer-web`): with-excerpt (14 kept), forced-answer (7 kept after
dedup), from-memory (10 kept). Non-answers and near-duplicates dropped per LABELLING_GUIDE rules 7–8.

**Double annotation (ADR-013).** Annotators A and B labelled all 31 rows independently.
Excluding the 2 `unsure` rows (n=29): raw agreement **0.83**, Cohen's kappa **0.67**.
All 24 claims from rounds 1–2 agreed; all 5 disagreements were from-memory paraphrases with subtle
conditions ("20 days" vs "20 working days or 28 calendar days"; "such as" examples; "may request" vs
"should be re-credited"; refusal grounds without the Commissioner condition). All 5 were resolved by
discussion (recorded in `notes`).

Final labels: **18 supported, 9 unsupported, 2 contradicted** (n=29).

**Issue:** contradictions are scarce (7%); target is roughly a third per label. From-memory is the only
round that produced them. Changes for the next documents: more detail-trap questions (numbers, durations,
who approves, exceptions) and an extra from-memory round with a smaller model, recorded in `generator`.

### Document 2: fwo-annual-leave (Fair Work annual leave fact sheet, 1,013 words) — 2026-12-03
22 questions (Claude), four generation rounds, web search off: ChatGPT with-excerpt (18 kept),
forced-answer (7), from-memory (5), and **Llama 3.2 3B via Ollama, from memory (18)**. 48 rows.

**Double annotation.** Excluding 1 row flagged before comparison (n=47): raw agreement **0.62**,
Cohen's kappa **0.40** (doc 1: 0.83 / 0.67). The 18 disagreements fell into three patterns:
1. Extra, unstated details: one annotator labelled them *contradicted*, the other *unsupported* (6).
2. Same-topic claims with different reasons/factors: *supported* vs *unsupported* (5).
3. Unpaid parental leave (q7): the excerpt only implies the answer; neither annotator labelled the
   three claims consistently → all three flagged `unsure` and dropped.
Plus 4 individual cases (written agreement for cashing out; leave in advance; "only" grounds for
directing leave; r2-q15). All were resolved by discussion; the q7 rows were dropped. Patterns 1–2 and the "only" case became explicit
decision rules in LABELLING_GUIDE (rule 0, rule 11).

Final labels (n=44 after dropping 4 unsure): **20 supported, 17 unsupported, 7 contradicted**.

| Generator | supported | unsupported | contradicted |
|---|---|---|---|
| chatgpt-with-excerpt | 17 | 0 | 0 |
| chatgpt-forced-answer | 2 | 4 | 0 |
| chatgpt-from-memory | 0 | 4 | 0 |
| llama3.2-3b-from-memory | 1 | 9 | **7** |

**Findings.** (1) Every contradiction came from the small local model; ChatGPT's errors were additions,
not conflicts. Keep the Llama round for all remaining documents. (2) Agreement drops on small-model
claims: they are harder to label, which is exactly what makes them useful test cases. (3) The kappa on the
next documents, labelled with the clarified rules, will show whether the guide fixed the disagreement.

**Running total (2 documents):** 73 examples — 38 supported, 26 unsupported, 9 contradicted.

### Document 3: fwo-termination (Fair Work notice and redundancy, 648 words) — 2026-12-04
First document excerpted with `fetch_sources cut` and prompted with `make_prompts`. 23 questions, four rounds:
with-excerpt (17 kept), forced-answer (7), from-memory (2), Llama 3.2 3B from memory (18). 44 rows.

**Double annotation, first document labelled with the clarified rules (LABELLING_GUIDE rule 0):**
raw agreement **0.77**, Cohen's kappa **0.63** (doc 2: 0.62 / 0.40). Disagreements (10) were the same two
patterns as before, now fewer: correct core plus an unstated reason or term (5, resolved *unsupported*), and
claims conflicting with the excerpt's table or conditions (4, resolved *contradicted*), plus one
"not listed" example (resolved *unsupported*).

Final labels: **18 supported, 18 unsupported, 8 contradicted** (n=44). Again all contradictions came from Llama
(ChatGPT: 18 supported, 8 unsupported, 0 contradicted).

**`difficulty` added to all rows by rule** (hard = annotators disagreed before discussion or flagged; else easy):
87 easy, 36 hard across 123 rows (30 hard among the 117 kept).

**Running total (3 documents): 117 examples — 56 supported, 44 unsupported, 17 contradicted.**
Agreement by document: κ 0.67 → 0.40 → 0.63.

### Document 4: vic-flex-specific (VPS flexible working arrangements – specific circumstances, 782 words) — 2026-12-04
22 questions; prompts built with `make_prompts --domain "Victorian Public Service employment policy and Australian
workplace law"`. Rounds: with-excerpt (18 kept, 2 flagged), forced-answer (8), from-memory (7), Llama (15). 48 rows.

**Double annotation:** raw agreement **0.89**, Cohen's kappa **0.83** (n=46, excluding the 2 pre-flagged rows) —
the highest so far. The 5 disagreements were all borderline readings (hedged "all employees … subject to
eligibility"; a service requirement the document never mentions; "must" vs "may consider"; an upper limit on
how early to apply vs "as far in advance as practicable"; casuals in a category list the excerpt does not contain).
Both annotators judged them genuinely ambiguous → all 5 flagged `unsure` and dropped (rule 11).

Final labels (n=41): **19 supported, 16 unsupported, 6 contradicted**. First ChatGPT contradiction appeared
(from-memory: arrangement "may be transferred to a new role" vs "not transferrable"); Llama produced 5.

**Running total (4 documents): 158 examples — 75 supported, 60 unsupported, 23 contradicted.**
Agreement by document: κ 0.67 → 0.40 → 0.63 → 0.83.
## EXP-004 Calibration and selective prediction (gate G3) — 2026-12-02 — done
**Hypothesis.** After fitting threshold + temperature on dev, abstaining on the least confident
examples lowers test error, with a paired-bootstrap CI excluding zero.
**Config.** Dev and test: LLM-AggreFact, 100 per source, seed 0 (n=1100 each). Threshold maximises dev
pooled BAcc; temperature minimises dev NLL; confidence cut-off answers 80% of dev; all applied
unchanged to test. Tool: `python -m microjudge.eval.calibrate`.

Dev results (macro BAcc [95% CI]): MC-FT5 0.735 [0.701, 0.769] · MC-DeBERTa 0.727 [0.696, 0.756] ·
HHEM 0.743 [0.708, 0.778] · LettuceDetect 0.703 [0.670, 0.732].

| Verifier | Dev thr | T | Test macro BAcc @0.5 → @dev-thr | Test ECE before → after | Test coverage | Test risk full → answered | Risk reduction [95% CI] |
|---|---|---|---|---|---|---|---|
| MiniCheck-FT5 | 0.52 | 2.20 | 0.769 → 0.777 | 0.139 → 0.074 | 0.78 | 0.205 → 0.156 | 0.049 [0.034, 0.064] |
| MiniCheck-DeBERTa | 0.41 | 2.41 | 0.746 → 0.749 | 0.168 → 0.130 | 0.76 | 0.239 → 0.195 | 0.044 [0.028, 0.060] |
| HHEM-2.1 | 0.69 | 1.56 | 0.717 → 0.720 | 0.094 → 0.043 | 0.81 | 0.225 → 0.189 | 0.036 [0.022, 0.051] |
| LettuceDetect | 0.49 | 7.65 | 0.729 → 0.727 | 0.168 → 0.083 | 0.78 | 0.199 → 0.170 | 0.029 [0.015, 0.044] |

**Conclusions.**
1. **G3 met** for all four verifiers: risk-reduction CIs exclude zero.
2. Practical size is modest: ~20–24% of examples escalated buys a 3–5 point absolute
   (15–24% relative) error reduction. MiniCheck-FT5 is best (20.5% → 15.6%). Even after
   abstention, roughly 1 in 6 answered examples is wrong. Binary verifier confidence carries
   limited information → real room for a better-calibrated / specialised verifier or smarter escalation.
3. Dev-tuned thresholds change macro BAcc by ≤0.008. The EXP-001b hypothesis that HHEM's low
   accuracy was a threshold artefact is **refuted** (its threshold moved to 0.69, accuracy did not).
4. All models are overconfident (T > 1). Temperature scaling roughly halves ECE for MC-FT5, HHEM and
   LettuceDetect (T = 7.65, the most overconfident); less effective for MC-DeBERTa (0.168 → 0.130).
5. Model ranking is not stable across splits (dev: HHEM best macro; test: MC-FT5 best) and CIs overlap.
   No single baseline clearly dominates; MiniCheck-FT5 is the most consistent and the default reference.
**Caveats.** One operating point (80% dev coverage) shown; full risk–coverage curves not yet plotted.
Standard subset only (100 per source).
## EXP-005 Baselines on domain set v0, interim (4 documents; gate G2) — 2026-12-04 — done (interim)
**Hypotheses (spike_plan G2).** (a) The best baseline's balanced accuracy on the domain set is lower than on
LLM-AggreFact. (b) Among not-supported domain examples, no baseline separates contradicted from unsupported
(subtype AUROC CI includes 0.5).
**Config.** `data/domain/domain_v0.jsonl` (n=158 from 4 documents: 75 S / 60 U / 23 C; `unsure` rows excluded),
uploaded to Kaggle as a private dataset; T4; threshold 0.5, no tuning. Documents ≤1,013 words, so no HHEM
chunking. Runs `20261204T0524–0530Z_*_jsonl-test`; outputs in `results/curated/domain-v0-interim/`.

| Verifier | Macro BAcc over 4 docs [95% CI] | Pooled BAcc [95% CI] | ECE | AURC | Subtype AUROC [95% CI] (n=83) | Δ pooled vs MC-FT5 [95% CI] |
|---|---|---|---|---|---|---|
| MiniCheck-Flan-T5-L | **0.821** [0.758, 0.877] | 0.823 [0.760, 0.881] | 0.087 | 0.068 | 0.651 [0.510, 0.791] | ref |
| MiniCheck-DeBERTa-v3-L | 0.804 [0.741, 0.861] | **0.827** [0.762, 0.886] | **0.075** | **0.057** | 0.504 [0.362, 0.643] | +0.004 [−0.070, +0.081] |
| HHEM-2.1-Open | 0.810 [0.754, 0.872] | 0.805 [0.750, 0.861] | 0.160 | 0.084 | 0.578 [0.422, 0.730] | −0.018 [−0.088, +0.052] |
| LettuceDetect-base | 0.685 [0.627, 0.745] | 0.697 [0.640, 0.753] | 0.315 | 0.286 | 0.536 [0.408, 0.666] | −0.126 [−0.203, −0.056] |
| constant-supported | 0.500 | 0.500 | 0.525 | 0.368 | 0.5 | −0.323 |

Per document (BAcc): MC-FT5 apsc-erl 0.826, fwo-annual-leave 0.854, fwo-termination 0.654, vic-flex-specific 0.951;
MC-DeBERTa 0.717 / 0.912 / 0.767 / 0.819; HHEM 0.836 / 0.812 / 0.752 / 0.841; Lettuce 0.636 / 0.688 / 0.667 / 0.750.

Share of not-supported claims passed as supported (missed), by subtype:

| Verifier | contradicted missed | unsupported missed | Δ [95% CI] |
|---|---|---|---|
| MC-FT5 | 7/23 (0.30) | 8/60 (0.13) | +0.17 [−0.02, +0.38] |
| MC-DeBERTa | 4/23 (0.17) | 7/60 (0.12) | +0.06 [−0.11, +0.24] |
| HHEM | 11/23 (0.48) | 18/60 (0.30) | +0.18 [−0.06, +0.41] |
| LettuceDetect | 15/23 (0.65) | 32/60 (0.53) | +0.12 [−0.10, +0.35] |

Accuracy by `difficulty`: easy (n=128) 0.77–0.86 for all models; hard (n=30) MC-FT5 0.67, MC-DeBERTa 0.80,
HHEM 0.63, Lettuce 0.33. By generator, HHEM and Lettuce fall to 0.41–0.62 on from-memory claims (ChatGPT and
Llama) while staying ≥0.95 on with-excerpt claims; MiniCheck-DeBERTa stays ≥0.71 on every generator.

**Conclusions (interim).**
1. **G2(a) not met.** Baselines score *higher* on the domain set than on LLM-AggreFact (best macro 0.821 vs
   0.769). Likely reasons: short documents (≤1k words), one-sentence claims, and a high share of claims written
   with the excerpt in view. Adding the remaining 8 documents is very unlikely to reverse this.
2. **G2(b) not met under the strict rule, but in an unexpected direction.** MiniCheck-FT5's subtype AUROC CI
   excludes 0.5 (lower bound 0.510): contradicted claims get *higher* P(supported) than unsupported ones. The
   other three include 0.5. Across all four models contradictions slip through more often than unsupported
   claims (+0.06 to +0.18), but every per-model CI includes zero (only 23 contradictions). So the binary scores
   do not help label *why* a claim fails, and if anything the most harmful errors are the ones missed most.
   This was not a pre-registered hypothesis; it needs a new test on more contradictions before any claim is made.
3. By the spike decision rule (G1 met, G2 not met), the interim outcome points to **PIVOT** (no training; build
   calibration + abstention + escalation around the best existing verifier). Owner decision pending (RQ-009).
4. Model choice for a PIVOT: MiniCheck-DeBERTa is the strongest on this domain (best pooled BAcc, ECE, AURC,
   most even across generators and difficulty) and 27% faster than MC-FT5 on T4. MC-FT5 led on LLM-AggreFact.
5. LettuceDetect is far behind here (it lets 53% of unsupported claims through), consistent with RQ-007: its
   RAGTruth lead does not transfer.

**Caveats.** 4 documents, 23 contradictions, threshold 0.5. Macro over 4 documents is not directly comparable to
macro over 11 LLM-AggreFact sources (unpaired; CIs overlap). One annotator is an LLM (ADR-013).

## EXP-006 Domain set v0 bias diagnostics (RQ-009) — 2026-12-04 — done
**Question.** Are domain labels predictable from how claims were generated, and does the EXP-005
"contradictions slip through" pattern survive when the generator is held fixed?
**Method.** Leave-one-document-out logistic regression on (i) generator one-hot only, (ii) claim text only
(TF-IDF 1–2-grams, no document). Within-generator miss rates from the EXP-005 predictions. CPU, no new labels.

| Probe | Task | Score |
|---|---|---|
| Generator only | supported vs not (BAcc) | **0.920** |
| Claim text only | supported vs not (BAcc) | 0.649 |
| Generator only (is-Llama) | contradicted vs unsupported (AUROC) | 0.735 |
| Claim text only | contradicted vs unsupported (AUROC) | 0.561 |

All 63 `chatgpt-with-excerpt` claims are supported; 20 of 23 contradictions come from Llama.

Within Llama claims only (contradicted missed vs unsupported missed): MC-FT5 5/20 vs 5/24, MC-DeBERTa 3/20 vs 0/24,
HHEM 10/20 vs 9/24, Lettuce 12/20 vs 15/24.

**Conclusions.**
1. **Domain set v0 is confounded by construction:** the generator alone predicts the binary label almost
   perfectly. Baselines score high partly because "supported" claims were written with the excerpt in view and
   stay close to its wording. EXP-005's G2(a) comparison is therefore **not valid evidence** either way.
2. **The "contradictions slip through" pattern is mostly a generator effect.** Holding the generator fixed, the
   gap shrinks to near zero for three of four models. The hypothesis is dropped (reviewer's concern confirmed).
3. Domain set v0 is kept as a sanity and demo set with this limitation stated. It is not used for model
   selection claims. See ADR-011.

## EXP-007 CPU latency (gate G4) — 2026-12-04 — done
**Config.** Kaggle CPU session (no accelerator): 4 cores, torch 2.11.0+cpu chose 2 threads. One process per model.
Single request (batch 1), 3 warm-up + 40 timed examples from domain v0 (seed 0; mean 820, max 1,043 input words).
Raw: `results/curated/latency/`.

| Verifier | p50 | p95 | mean | load | peak RAM |
|---|---|---|---|---|---|
| MiniCheck-DeBERTa-v3-L | 14.26 s | 15.81 s | 12.94 s | 48.6 s | 2,473 MB |
| MiniCheck-Flan-T5-L | 11.82 s | 16.73 s | 12.87 s | 38.6 s | 4,353 MB |
| HHEM-2.1-Open | **3.26 s** | 6.07 s | 3.52 s | 19.1 s | 1,177 MB |
| LettuceDetect-base | 4.04 s | **4.53 s** | 3.79 s | **15.9 s** | **1,100 MB** |

**Conclusions.**
1. Both MiniCheck models take ~13 s per request on this CPU: too slow for interactive use as the only verifier.
   HHEM is ~4× faster with half the RAM. (Kaggle's 2-thread CPU is a weak machine; a modern laptop will be
   faster, but the ranking should hold. Not measured.)
2. HHEM's accuracy is close to MiniCheck-DeBERTa where it matters: domain macro BAcc 0.810 vs 0.804, RAGTruth
   macro 0.635 vs 0.600, best AURC on LLM-AggreFact (0.123), but lower LLM-AggreFact macro (0.717 vs 0.746).
3. **Exploratory cascade (in-sample, domain v0 only):** HHEM decides when |P − 0.5| ≥ 0.2, otherwise MiniCheck-DeBERTa
   decides. 15% of requests escalate and BAcc is 0.841 (HHEM alone 0.805, MiniCheck-DeBERTa alone 0.827), at an
   expected ~5 s instead of ~13 s per request. The margin was chosen on the same data and the domain set is
   confounded (EXP-006), so this is a hypothesis only. → ADR-014.

## EXP-008 Ternary NLI baseline (ADR-011 third option) — 2026-12-04 — done (negative)
**Question.** Can an off-the-shelf 3-class NLI model give usable ternary verdicts without training?
**Config.** `MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli` (MIT), verifier `nli-deberta-v3-large`:
premise = 300-word document chunk (overlap 50), hypothesis = claim; per example, the chunk with the largest
P(entail) or P(contra) supplies the distribution. No truncated chunks. T4. Same data as EXP-005 and EXP-002.

| Data | Binary pooled BAcc @0.5 | Binary AUROC | Ternary acc | Ternary macro-F1 [95% CI] | Subtype AUROC from P(contra share) [95% CI] |
|---|---|---|---|---|---|
| Domain v0 (n=158) | 0.662 [0.585, 0.732] | 0.728 | 0.494 | 0.372 [0.292, 0.448] | 0.640 [0.499, 0.776] |
| RAGTruth (n=900) | 0.513 [0.493, 0.532] | 0.654 | 0.623 | 0.302 [0.277, 0.328] | 0.561 [0.502, 0.620] |

For reference, binary AUROC on the domain set: MiniCheck-DeBERTa 0.921, MiniCheck-FT5 0.912.
Confusion (gold rows S/U/C → predicted S/U/C): domain [[65,2,8],[50,8,2],[15,3,5]]; RAGTruth [[548,10,24],[147,5,6],[149,3,8]].

**Conclusions.**
1. **The third option fails.** The model almost never predicts "neutral": 50 of 60 unsupported domain claims and
   147 of 158 unsupported RAGTruth responses are called entailed (median P(entail) 0.46 on the domain misses).
   Generic NLI training does not treat "adds detail the source lacks" as neutral, which is exactly what
   grounding verifiers like MiniCheck were trained for.
2. It is a poor binary verifier too (AUROC 0.73 vs 0.92 for MiniCheck on the domain set; near chance on
   RAGTruth, where responses are multi-sentence). The gap is too large for a threshold change to close.
3. P(contradiction) carries at most a weak subtype signal (RAGTruth lower bound 0.502). Not good enough to ship
   as a label.
4. Decision (ADR-011 point 2): **MicroJudge ships binary verdicts** (supported / not supported) from
   MiniCheck-DeBERTa with calibration, abstention and escalation. Ternary separation is documented as an open
   gap in existing tools, with EXP-002/006/008 as evidence.
**Not tried (deliberately):** sentence-level decomposition of multi-sentence responses (SummaC-style). It might
help RAGTruth but cannot explain the failure on single-sentence domain claims, so it is not worth the time.

## EXP-009 Cascade validation (ADR-014) — 2026-12-04 — done
**Config.** HHEM-2.1-Open (stage 1) and MiniCheck-DeBERTa-v3-L (stage 2) on LLM-AggreFact dev and test (100 per source,
seed 0), RAGTruth test (300 per task, seed 0), and the EXP-005 domain predictions. T4. Fitted on LLM-AggreFact dev only
(`python -m microjudge.eval.cascade`): temperatures T1 = 1.56, T2 = 2.41; thresholds t1 = 0.54, t2 = 0.46; band m = 0.24
(stage-2 rate cap 0.30; dev rate 0.28, dev macro BAcc 0.757). Raw: `results/curated/cascade/`.
Reproducibility check: HHEM test macro BAcc 0.717 and ECE 0.094, identical to EXP-001b.

Macro BAcc [95% CI], dev-fitted thresholds and band:

| Test set | HHEM alone | MiniCheck-DeBERTa alone | Cascade | Stage-2 rate | Expected CPU s/request | Cascade − HHEM [95% CI] | Cascade − MiniCheck [95% CI] |
|---|---|---|---|---|---|---|---|
| LLM-AggreFact (n=1100) | 0.724 [0.689, 0.763] | 0.749 [0.714, 0.782] | 0.751 [0.713, 0.785] | 0.29 | 7.3 | +0.027 [−0.006, +0.056] | +0.001 [−0.026, +0.026] |
| RAGTruth (n=900) | 0.649 [0.613, 0.682] | 0.616 [0.582, 0.647] | 0.668 [0.633, 0.700] | **0.52** | 10.2 | +0.019 [−0.022, +0.059] | **+0.052 [+0.026, +0.079]** |
| Domain v0 (n=158) | 0.822 [0.766, 0.880] | 0.815 [0.753, 0.873] | 0.837 [0.778, 0.897] | 0.29 | 7.3 | +0.015 [−0.045, +0.066] | +0.021 [−0.017, +0.063] |

**Conclusions.**
1. **Ship rule (fixed before the run): not met.** The gain over HHEM alone on LLM-AggreFact test has a CI lower bound of
   −0.006. **HHEM-2.1-Open ships as the default verifier.**
2. The cascade is never worse than either model and is better than MiniCheck-DeBERTa alone on RAGTruth with a CI
   excluding zero. It matches MiniCheck's accuracy on LLM-AggreFact at ~55% of its CPU cost. It ships as the optional
   **accurate mode** (replacing "MiniCheck-DeBERTa alone" in ADR-014's fallback).
3. Gains over HHEM point the same way on all three sets (+0.015 to +0.027) but none is significant. Not claimed.
4. **The band does not transfer:** fitted for a 28% stage-2 rate on LLM-AggreFact, it sends 52% of RAGTruth to stage 2
   (HHEM is less confident there), nearly doubling cost. Production lesson: the escalation rate must be monitored per
   deployment and the band re-fitted on in-domain data. This goes into the serving design and the README.

## EXP-010 Decision policy and abstention for the shipped verifier (G3 re-run with HHEM) — 2026-12-04 — done
**Config.** `python -m microjudge.policy fit` on the EXP-009 LLM-AggreFact **dev** predictions only → `configs/policy.json`:
HHEM T = 1.56, threshold 0.54 on the calibrated score, abstain margin 0.182 (80% dev coverage); cascade band 0.24,
MiniCheck-DeBERTa T = 2.41, threshold 0.46, abstain margin 0.250. Evaluated unchanged on the three test sets
(`python -m microjudge.policy evaluate`). CPU only, no new model runs.

| Test set | Mode | Coverage | Risk on answered | Macro BAcc on answered | Fast: risk at full coverage → answered (reduction [95% CI]) |
|---|---|---|---|---|---|
| LLM-AggreFact | fast | 0.81 | 0.171 | 0.760 | 0.210 → 0.171 (0.039 [0.026, 0.054]) |
| LLM-AggreFact | accurate | 0.79 | 0.157 | 0.779 | |
| RAGTruth | fast | **0.60** | 0.131 | 0.738 | 0.254 → 0.131 (0.124 [0.100, 0.149]) |
| RAGTruth | accurate | **0.52** | 0.136 | 0.727 | |
| Domain v0 | fast | 0.80 | 0.150 | 0.850 | 0.190 → 0.150 (0.040 [0.006, 0.083]) |
| Domain v0 | accurate | 0.75 | 0.110 | 0.875 | |

**Conclusions.**
1. **G3 holds for the shipped verifier on all three held-out sets:** abstaining on ~20% cuts the error on answered
   requests (CIs exclude zero everywhere).
2. Accurate mode lowers risk further on LLM-AggreFact and the domain set at similar coverage, but not on RAGTruth.
3. **Coverage does not transfer:** fitted for 80%, the policy answers only 60% (fast) / 52% (accurate) of RAGTruth. The
   service therefore reports rolling abstain and stage-2 rates (`GET /stats`), and the README tells users to re-fit the
   policy on a small labelled in-domain sample.
