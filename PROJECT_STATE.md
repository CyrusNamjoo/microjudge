# Project state

_Last updated: 2026-12-04 (evening) by Claude (Lead Engineer)._

## Current phase
**Phase 0 closing (spike week 2). Decision made: ADR-011** — no custom training; ternary verdict to be tested with an
existing NLI model (tested: failed, EXP-008 → **binary product**); MiniCheck-DeBERTa as provisional binary verifier; domain labelling stopped at 158 examples.
Gates: **G1 met** (EXP-001) · **G3 met, modest** (EXP-004) · **G2**: RAGTruth shows no subtype separation (EXP-002);
domain set v0 cannot decide G2(a) because labels are predictable from the generator (EXP-005/006) · **G4 measured** (EXP-007: HHEM 3.3 s p50 on CPU, MiniCheck ~13 s) → **verifier decided (EXP-009): HHEM-2.1-Open by default; HHEM→MiniCheck-DeBERTa cascade as optional accurate mode** (ADR-014 outcome).
Roadmap: [ROADMAP.md](ROADMAP.md) (compressed to ~5 more weeks).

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
| 8a | ~~Interim domain evaluation~~ (EXP-005) and ~~bias diagnostics~~ (EXP-006) | Owner/Claude |
| 8b | ~~GO/PIVOT decision~~ → ADR-011 (owner delegated) | Claude |
| 9 | ~~Ternary NLI baseline~~ (done, negative: EXP-008 → product is binary) | Claude/Owner |
| 10 | ~~CPU latency benchmark~~ (done, EXP-007) | Claude/Owner |
| 11 | ~~Cascade validation~~ (done, EXP-009: HHEM default, cascade optional) | Claude/Owner |
| 12 | ~~Abstention/escalation policy~~ (done, EXP-010; `configs/policy.json`) | Claude |
| 13 | ~~Service core, FastAPI API, Dockerfile~~ (done; 64 tests) | Claude |
| 14 | ~~API smoke test with real HHEM~~ (done 2026-12-04, Kaggle CPU: 3/3 correct verdicts — supported / wrong number not_supported / unstated payout not_supported; 0.1–0.3 s on one-sentence documents) | Owner |
| 15 | ~~README rewrite~~ and ~~interview notes~~ (`docs/interview_notes.md`) done | Claude |
| 16 | ~~Demo~~ live: https://huggingface.co/spaces/SirousNamjoo/microjudge (ZeroGPU; 2026-12-05 check: 4 examples → supported 0.87, abstain 0.43 on the partly-true carry-over claim, not_supported 0.03, supported 0.89). Licence: MIT | Claude/Owner |
| 17 | LinkedIn post draft; final secrets/data check; owner makes the repo public | Claude/Owner |
| 7b | ~~RAGTruth 30-item audit~~ — dropped: no decision depends on the ternary mapping any more (product is binary) | — |

## Pending owner decisions
- Whether to use a hosted LLM judge as an extra baseline/escalation target in the spike
  (API cost; public data only). Default: **no**, until baselines are in.
