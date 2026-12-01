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

## EXP-001 Reproduce published baselines on LLM-AggreFact — planned
**Hypothesis (gate G1).** Our MiniCheck-Flan-T5-L macro balanced accuracy on LLM-AggreFact test is consistent with the published leaderboard value (≈75.0, 2026-05 snapshot).
**Plan.** notebooks/kaggle_baselines.md, cells 2–4.
**Attempt 1 (2026-12-02, Kaggle smoke run, 200 dev examples) — failed before inference.**
Install and unit tests passed on Kaggle (Python 3.13). `load_dataset("lytang/LLM-AggreFact")` raised
`DatasetNotFoundError: ... is a gated dataset on the Hub`. Cause: dataset is gated; no HF token set.
Fix: accept terms + `HF_TOKEN` secret (notebook updated); loader now raises an explanatory error.
No model results yet.

## EXP-002 Baselines on RAGTruth (ternary-derived) — planned
## EXP-003 Baselines on domain set v0 — planned
## EXP-004 Calibration and risk–coverage — planned
## EXP-005 CPU latency — planned
