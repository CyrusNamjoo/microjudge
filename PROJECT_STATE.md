# Project state

_Last updated: 2026-12-02 by Claude (Lead Engineer)._

## Current phase
**Phase 0 — Feasibility spike, week 0 (setup complete, no model runs yet).**
Plan: [docs/spike_plan.md](docs/spike_plan.md).

## Completed
- Competitive landscape verified with dated sources → [docs/competitive_landscape.md](docs/competitive_landscape.md).
  Key finding: the original competitor list (JudgeLM, Prometheus) was the wrong
  class; the real competitors are MiniCheck, FactCG, HHEM, LettuceDetect, Granite
  Guardian. FactCG-DeBERTa-L already matches the originally proposed architecture.
- Product scope v0 → [docs/product_scope.md](docs/product_scope.md).
- Evaluation harness: schema, loaders (LLM-AggreFact, RAGTruth), baseline wrappers
  (MiniCheck ×3, HHEM-2.1, LettuceDetect), metrics with bootstrap CIs, paired
  comparison, temperature scaling, CLI. 26 unit tests passing (no model weights needed).
- Spike plan with gates G1–G4 and a GO / PIVOT / RESCOPE decision rule.
- Labelling guide for the enterprise-policy domain set.

## Blockers
1. **GitHub write access for Claude.** Claude cannot push to the (private) repo.
   Workflow: Claude writes files into the owner's local clone; the owner commits and pushes.
2. **No Hugging Face / GPU access in Claude's sandbox.** All model runs happen on the
   owner's Kaggle/Colab runtime. Consequence: dataset field names and model APIs in
   `loaders.py` and `verifiers/` are written from documentation and are **unverified**
   until the first Kaggle run.
3. **Gated Hugging Face resources.** Both LLM-AggreFact (dataset) and HHEM (model) are
   gated. Owner must accept their terms and provide an `HF_TOKEN` Kaggle secret
   (first smoke run on 2026-12-02 failed on exactly this; see EXP-001).

## Next actions
| # | Action | Owner |
|---|---|---|
| 1 | ~~Push initial snapshot to GitHub~~ (done 2026-12-02) | Owner |
| 2 | Accept HF terms for LLM-AggreFact + HHEM, add `HF_TOKEN` secret, rerun Kaggle smoke run (200 examples, MiniCheck-FT5) per notebooks/kaggle_baselines.md; send traceback or results | Owner |
| 3 | Fix any loader/API mismatches from the smoke run | Claude |
| 4 | Full baseline runs on LLM-AggreFact dev+test → gate G1 | Owner runs, Claude analyses |
| 5 | Start collecting public policy documents (spike task 4) | Owner |

## Pending owner decisions
- Repository licence (none chosen yet; MIT is the common default for portfolio projects).
- Whether to use a hosted LLM judge as an extra baseline/escalation target in the spike
  (API cost; public data only). Default: **no**, until baselines are in.
