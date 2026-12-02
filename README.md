# MicroJudge

Local-first verification of AI-generated answers against their source documents.

Given a document and a claim, MicroJudge decides whether the claim is
**supported**, **unsupported** (the document doesn't say), or **contradicted**
(the document says otherwise), returns a calibrated confidence, and abstains
when it is unsure so the case can be escalated.

> Status: **feasibility spike, week 1.** Harness reproduces published MiniCheck
> numbers approximately (EXPERIMENT_LOG, EXP-001). No MicroJudge model yet; nothing below is
> a performance claim. See [PROJECT_STATE.md](PROJECT_STATE.md).

## Why
Teams putting LLM assistants on top of internal documents need to catch
answers the documents don't back up. Existing open verifiers (MiniCheck,
FactCG, HHEM, LettuceDetect) give one binary score. MicroJudge tests whether
three things add real value on top of them:
1. separating *contradicted* from *unsupported*,
2. calibrated abstention with escalation,
3. robustness on enterprise-policy text, all on a laptop CPU.

See [docs/competitive_landscape.md](docs/competitive_landscape.md) for what already exists.

## Repository map
| Path | Purpose |
|---|---|
| `src/microjudge/schema.py` | `Example` / `Label` data model, JSONL I/O, leak-free splits |
| `src/microjudge/data/loaders.py` | LLM-AggreFact and RAGTruth loaders |
| `src/microjudge/data/build_domain.py` | Build/validate the domain set from a labelling CSV |
| `src/microjudge/verifiers/` | Baseline wrappers (MiniCheck, HHEM, LettuceDetect) + registry |
| `src/microjudge/eval/metrics.py` | Balanced accuracy, P/R/F1, ECE, risk–coverage, AUROC, bootstrap CIs |
| `src/microjudge/eval/run.py` | CLI: run a verifier on a dataset, save predictions + metrics |
| `src/microjudge/eval/compare.py` | Markdown comparison table with paired-bootstrap deltas |
| `src/microjudge/eval/rescore.py` | Recompute metrics from saved predictions (no model) |
| `src/microjudge/calibration.py` | Temperature scaling |
| `docs/` | Scope, competitive landscape, spike plan |
| `data/domain/` | Sources (licence-checked), labelling guide, CSV template for the policy-document set |
| `notebooks/kaggle_baselines.md` | How to run baselines on a free GPU |

Project management files (kept current after every milestone):
[PROJECT_STATE](PROJECT_STATE.md) · [ROADMAP](ROADMAP.md) · [DECISIONS](DECISIONS.md) ·
[EXPERIMENT_LOG](EXPERIMENT_LOG.md) · [LEARNING_LOG](LEARNING_LOG.md) · [REVIEW_QUEUE](REVIEW_QUEUE.md)

## Quick start
```bash
pip install -e ".[dev]"     # core + tests (no heavy ML deps)
pytest

# with model dependencies (GPU recommended)
pip install -e ".[baselines]"
python -m microjudge.eval.run --verifier minicheck-flan-t5-large \
    --dataset llm-aggrefact --split dev --limit 200 --out results
```

## Principles
No invented results or targets · strong baselines before improvements ·
dev/test separation · failed experiments are logged · no documents or
credentials in git.
