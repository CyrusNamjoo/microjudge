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

## EXP-001b Other baselines on the standard subset — planned
HHEM-2.1-Open, LettuceDetect-base, MiniCheck-DeBERTa-v3-L on `llm-aggrefact/test --sample-per-source 100 --seed 0`;
compare with `python -m microjudge.eval.compare` (reference: MiniCheck-FT5).

## EXP-002 Baselines on RAGTruth (ternary-derived) — planned
## EXP-003 Baselines on domain set v0 — planned
## EXP-004 Calibration and risk–coverage — planned
## EXP-005 CPU latency — planned
