# Project state

_Last updated: 2026-12-02 by Claude (Lead Engineer)._

## Current phase
**Phase 0 — Feasibility spike, week 1.**
Gates: **G1 met** (EXP-001) · **G3 met, modest effect** (EXP-004: escalating ~22% cuts error 20.5% → 15.6% for MiniCheck-FT5) ·
**G2(b) provisionally met** (EXP-002: no verifier separates contradicted from unsupported; AUROC CIs include 0.5; mapping audit pending) · **G2(a) in progress** (domain set: 4/12 documents labelled, 158 examples — 75 S / 60 U / 23 C; all 12 excerpts ready; double-annotated, κ 0.67 / 0.40 / 0.63 / 0.83) · **G4 open** (CPU latency).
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
   until the first Kaggle run. As of 2026-12-02 all loaders (LLM-AggreFact, RAGTruth) and all
   wrappers (MiniCheck, HHEM, LettuceDetect) are confirmed working on real data.
3. **Gated Hugging Face resources.** Both LLM-AggreFact (dataset) and HHEM (model) are
   gated. Owner must accept their terms and provide an `HF_TOKEN` Kaggle secret
   (first smoke run on 2026-12-02 failed on exactly this; see EXP-001).
4. **Kaggle sessions are ephemeral.** A restart on 2026-12-02 wiped all predictions; numbers survive
   in EXPERIMENT_LOG. Mitigation: Cell 0 (restore) and "Save results" cell in notebooks/kaggle_baselines.md;
   curated outputs are now committed (ADR-012).

## Next actions
| # | Action | Owner |
|---|---|---|
| 1 | ~~Push initial snapshot to GitHub~~ (done 2026-12-02) | Owner |
| 2 | ~~Kaggle smoke run~~ (passed 2026-12-02; pipeline works end-to-end, see EXP-001) | Owner |
| 3 | ~~Stratified test run (100/source)~~ — macro BAcc 0.769 vs published 0.750; G1 tentatively met (EXP-001) | Owner/Claude |
| 4 | ~~Macro CI~~ — 0.769 [0.735, 0.802] contains published 0.750 → **G1 met** | Claude |
| 5a | ~~LettuceDetect, MiniCheck-DeBERTa on the standard subset~~ (done; MiniCheck-FT5 strongest, all miscalibrated ECE 0.14–0.17; EXP-001b) | Owner/Claude |
| 5a' | ~~HHEM~~ (done: lowest macro BAcc 0.717 but best ECE 0.094 and AURC 0.123; EXP-001b) | Owner/Claude |
| 6 | ~~Dev runs + calibration → G3~~ (met; EXP-004) | Owner/Claude |
| 7 | ~~RAGTruth runs → G2(b)~~ (provisionally met; EXP-002) | Owner/Claude |
| 7b | Blind audit of 30 RAGTruth labels (`python -m microjudge.data.ragtruth_audit sample ...`, then `score`) | Owner labels, Claude analyses |
| 8 | Domain set: 13 licence-checked documents listed in `data/domain/SOURCES.md` (Claude, done). Owner: save excerpts to `data/domain/docs/`, generate claims, label in `labels.csv`, build with `python -m microjudge.data.build_domain` | Owner |

## Pending owner decisions
- Repository licence (none chosen yet; MIT is the common default for portfolio projects).
- Whether to use a hosted LLM judge as an extra baseline/escalation target in the spike
  (API cost; public data only). Default: **no**, until baselines are in.
