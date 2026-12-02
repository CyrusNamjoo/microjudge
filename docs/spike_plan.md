# Two-week feasibility spike

Budget: ~20 hours of owner time (8–10 h/week) plus engineering work by Claude.
Goal: decide, with evidence, **whether MicroJudge should train its own model,
build on an existing one, or be rescoped**. No new infrastructure.

## Questions the spike answers
- **Q1 Harness validity.** Do we reproduce published numbers for existing verifiers?
- **Q2 Product gap.** On enterprise-policy-style data, do existing verifiers (a) hold up and
  (b) separate *contradicted* from *unsupported*?
- **Q3 Abstention value.** Does confidence-based abstention reduce error enough to be useful?
- **Q4 CPU cost.** What does local CPU inference cost per example?

## Week 1 — baselines and data
| # | Task | Owner | Output |
|---|---|---|---|
| 1 | Run MiniCheck-Flan-T5-L, MiniCheck-DeBERTa-L, HHEM-2.1, LettuceDetect on LLM-AggreFact **dev and test** (Kaggle GPU, see notebooks/kaggle_baselines.md) | Owner runs, Claude debugs | `results/` runs + comparison table in EXPERIMENT_LOG |
| 2 | Download RAGTruth from the official repo; confirm field names; run the same verifiers on its test split | Owner runs, Claude fixes loader | ternary-derived results |
| 3 | Hand-check 30 random RAGTruth examples against our ternary mapping | Owner | agreement count in EXPERIMENT_LOG |
| 4 | Collect 10–15 **public** policy documents (government/university/company policies published online); record URL + licence | Owner | `data/domain/SOURCES.md` |
| 5 | Generate candidate answers with a local or free LLM; label with LABELLING_GUIDE.md | Owner | `data/domain/domain_v0.jsonl` (not committed) |

## Week 2 — analysis
| # | Task | Owner | Output |
|---|---|---|---|
| 6 | Run all verifiers on the domain set | Owner/Claude | runs |
| 7 | Fit threshold + temperature on dev (LLM-AggreFact dev / domain dev half), evaluate on test | Claude | calibrated results |
| 8 | Risk–coverage curves; error analysis of 30 failures by category | Claude + Owner | EXPERIMENT_LOG entry |
| 9 | Measure CPU latency (laptop) for the best two verifiers | Owner | p50/p95 s/example |
| 10 | Decision memo | Claude drafts, Owner decides | DECISIONS.md ADR-011 |

## Domain set size
Target ≥150 labelled examples, ≥40 per class, split 50/50 into dev/test by
**document** (no document appears in both). This is enough to spot large gaps and
failure categories, **not** enough to prove small differences: with ~75 test
examples a balanced-accuracy CI is roughly ±10 points wide. Results from it are
labelled exploratory.

## Gates (no invented numeric targets)
- **G1 Harness valid** – our macro balanced accuracy for MiniCheck-Flan-T5-L on
  LLM-AggreFact test falls inside our 95% bootstrap CI around the published
  leaderboard value (≈75.0 as of the 2026-05 snapshot). If not, stop and fix the harness.
- **G2 Product gap** – at least one of:
  (a) the best baseline's balanced accuracy on the domain test set is lower than on
  LLM-AggreFact, with a CI that excludes zero difference; or
  (b) among not-supported domain examples, no baseline score separates contradicted
  from unsupported better than chance (AUROC CI includes 0.5).
- **G3 Abstention useful** – after temperature scaling fitted on dev, risk at the
  dev-chosen operating coverage is lower than risk at full coverage on test, with a
  paired-bootstrap CI excluding zero.
- **G4 CPU cost** – measured and reported; the owner decides whether it is acceptable
  for interactive use. Not a pass/fail gate by itself.

## Decision rule
- **GO – train a MicroJudge model**: G1 and G2 pass. Phase 1 trains a ternary model
  (start from FactCG/MiniCheck weights or DeBERTa/ModernBERT) aimed at the observed gap.
- **PIVOT – build on an existing verifier**: G1 passes, G2 fails. No training;
  MicroJudge becomes calibration + abstention + escalation + API around the best
  existing model. Still a valid engineering project; the LinkedIn story changes.
- **RESCOPE / STOP**: G1 still fails after debugging, or fewer than 150 domain
  labels exist by end of week 2 (extend one week once, then rescope).

G3 decides whether abstention/escalation is a headline feature or a minor one.

## Deliverables at day 14
1. Baseline comparison tables (LLM-AggreFact, RAGTruth, domain) with CIs.
2. 30-failure error analysis.
3. Decision memo (ADR-011) with GO / PIVOT / RESCOPE.
4. One evidence-based LinkedIn post draft (only claims supported by the tables).
