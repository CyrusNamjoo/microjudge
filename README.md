# MicroJudge

**Checks whether an AI answer is backed by its source document, runs on CPU, and abstains when unsure.**

**[Try the live demo →](https://huggingface.co/spaces/SirousNamjoo/microjudge)** (free shared GPU; the first request after the Space wakes up can take about a minute)

![MicroJudge pipeline and key results](docs/assets/microjudge_overview.png)

[▶ Watch a 23-second demo](docs/assets/demo.mp4): supported, abstain and not-supported verdicts on the example document.

Give it a document and a claim (for example, a chatbot's answer about an HR policy). It returns
`supported`, `not_supported` or `abstain`, with a calibrated probability. `abstain` means
"send this to a human". MicroJudge does not train a new model. It wraps open verifiers in a
measured decision policy, and every choice in it comes from an experiment logged in this repo.

```bash
curl -X POST localhost:8000/verify -H "Content-Type: application/json" -d '{
  "document": "Employees are entitled to 20 days of paid annual leave per year.",
  "claim":    "Employees get 30 days of paid annual leave each year."}'
# {"verdict":"not_supported","p_supported":0.0598,"stage":1,"escalate":false,"latency_ms":108.3,"mode":"fast"}
```

## Results (held-out test sets; policy fitted on LLM-AggreFact dev only)

| Test set | Error, answering everything | Error on answered requests | Share answered |
|---|---|---|---|
| LLM-AggreFact (11 sources, n=1,100) | 21.0% | **17.1%** | 81% |
| RAGTruth (3 tasks, n=900) | 25.4% | **13.1%** | 60% |
| Policy documents (own set, n=158) | 19.0% | **15.0%** | 80% |

Fast mode, HHEM-2.1-Open. Abstaining lowers error on every set, and every 95% bootstrap CI excludes zero
([EXP-010](EXPERIMENT_LOG.md)). CPU cost on a 2-thread Kaggle CPU with ~800-word documents: **3.3 s p50, 1.2 GB RAM**
([EXP-007](EXPERIMENT_LOG.md)).

## How it works

```
document + claim
      │
      ▼
 HHEM-2.1-Open ──► calibrated P(supported) (temperature scaling)
      │
      ├─ far from threshold ──► supported / not_supported
      │
      └─ near threshold ──► fast mode:      abstain → escalate
                            accurate mode:  MiniCheck-DeBERTa-v3-L decides,
                                            abstains if it is also unsure
```

* **Fast mode (default).** HHEM only.
* **Accurate mode.** A two-stage cascade: about 29% of requests go to the slower model. It matches
  MiniCheck-DeBERTa's accuracy at about 55% of its CPU cost ([EXP-009](EXPERIMENT_LOG.md)).
* **Monitoring.** `GET /stats` reports rolling abstain and stage-2 rates. These shift between document
  types: a policy fitted to answer 80% of LLM-AggreFact answers only 60% of RAGTruth. Re-fit the policy
  on a small labelled sample of your own documents (`python -m microjudge.policy fit`).

## How the design was chosen

The original plan was to train a small three-way verifier (supported / unsupported / contradicted).
A two-week feasibility spike with pre-registered gates ([docs/spike_plan.md](docs/spike_plan.md)) decided against it:

| Question | Finding | Evidence |
|---|---|---|
| Is the evaluation harness trustworthy? | Reproduces MiniCheck's published LLM-AggreFact score (0.769 [0.735, 0.802] vs 0.750) | EXP-001 |
| Do binary verifiers separate "contradicted" from "unsupported"? | No (all subtype AUROC CIs include 0.5 on RAGTruth) | EXP-002 |
| Do they fail on policy documents? | Can't tell from my set: its labels are predictable from which LLM wrote the claim (0.92 balanced accuracy from generator alone) | EXP-005, EXP-006 |
| Can an off-the-shelf NLI model give three-way verdicts? | No: it calls most unsupported claims "entailed" (macro-F1 0.30–0.37) | EXP-008 |
| Which verifier for CPU? | MiniCheck ~13 s/request vs HHEM 3.3 s at similar accuracy | EXP-007 |
| Does a cascade beat HHEM alone? | Gains on all three sets (+0.015 to +0.027) but none significant, so HHEM is the default and the cascade is optional | EXP-009 |

So the product is binary, and three-way separation remains an open gap in current open tools.
All decisions: [DECISIONS.md](DECISIONS.md). All experiments, including the failed ones: [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md).

## Limitations
* **Binary only.** It does not say whether an unsupported answer is invented or contradicts the source.
* **The policy-document set is small and biased.** 4 Australian public-sector HR documents, 158 claims.
  Claims were written by ChatGPT and Llama 3.2 3B, so labels correlate with the generator. Labels come
  from two annotators: one human, and one LLM (Claude), with disagreements adjudicated. The set is used
  for sanity checks, not headline claims.
* Calibration and abstention rates do not transfer across domains without re-fitting (see Monitoring).
* Latency was measured on Kaggle's 2-thread CPU only. Longer documents are split into chunks, which costs more time.
* HHEM is gated on Hugging Face: you need to accept its terms and set `HF_TOKEN`.

## Run it

```bash
pip install -e ".[serve]"                       # CPU torch + FastAPI
export HF_TOKEN=...                              # after accepting HHEM's terms on Hugging Face
python -m microjudge.api --mode fast            # http://127.0.0.1:8000/docs
```

Docker:
```bash
docker build -t microjudge .
docker run -p 8000:8000 -e HF_TOKEN=$HF_TOKEN microjudge                     # fast mode
docker build -t microjudge:accurate --build-arg WITH_MINICHECK=1 .
docker run -p 8000:8000 -e HF_TOKEN=$HF_TOKEN microjudge:accurate --mode accurate
```

Tests (no model downloads): `pip install -e ".[dev]" && pytest`. CI runs them on Python 3.10 and 3.12.

## Reproduce the experiments
GPU runs were done on Kaggle (T4). Step-by-step cells: [notebooks/kaggle_baselines.md](notebooks/kaggle_baselines.md).
Saved predictions and metrics for every reported number are in `results/curated/`, and metrics can be
recomputed without models (`python -m microjudge.eval.rescore`, `microjudge.eval.cascade`, `microjudge.policy evaluate`).

## Repository map
| Path | Purpose |
|---|---|
| `src/microjudge/api.py`, `service.py` | FastAPI service, verdict logic, monitoring counters |
| `src/microjudge/policy.py`, `configs/policy.json` | Calibration, thresholds, abstention, cascade band (fit + evaluate) |
| `src/microjudge/verifiers/` | Wrappers: HHEM, MiniCheck ×3, LettuceDetect, NLI |
| `src/microjudge/eval/` | Benchmark runner, metrics with bootstrap CIs, cascade, CPU latency |
| `src/microjudge/data/` | LLM-AggreFact / RAGTruth loaders, policy-document set tooling |
| `data/domain/` | Source list (licence-checked), labelling guide |
| `docs/` | Spike plan, competitive landscape, scope, interview notes |

Project files: [PROJECT_STATE](PROJECT_STATE.md) · [ROADMAP](ROADMAP.md) · [DECISIONS](DECISIONS.md) ·
[EXPERIMENT_LOG](EXPERIMENT_LOG.md) · [REVIEW_QUEUE](REVIEW_QUEUE.md) · [LEARNING_LOG](LEARNING_LOG.md)

Policy-document sources are listed with their licences in [data/domain/SOURCES.md](data/domain/SOURCES.md).
Document text and labels are not committed.
