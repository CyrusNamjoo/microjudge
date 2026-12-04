# Roadmap (revised 2026-12-04 after the spike, ADR-011)

Target: a finished, demonstrable system in ~5 more weeks. Owner time ≈ 2–3 h/week (Kaggle runs, review,
learning the design). Completion criteria are evidence-based.

| Week | Phase | Deliverables | Done when |
|---|---|---|---|
| 2 (now) | **Close the spike** | Bias diagnostics (done, EXP-006), ternary NLI baseline on RAGTruth + domain, CPU benchmark, decision memo (ADR-011) | NLI baseline and CPU latency logged |
| 3–4 | **Verifier pipeline + abstention** | Long-document chunking, evidence sentence for each verdict, calibration and abstention/escalation policy (dev-tuned on LLM-AggreFact dev, checked on RAGTruth and domain) | Risk–coverage and escalation rate reported with CIs on held-out data |
| 5 | **Serving** | FastAPI `microjudge serve`, Docker, CPU path, API tests in CI | p50/p95 CPU latency and memory reported; CI green |
| 6 | **Release** | README with results and limits, demo, technical write-up, interview notes, LinkedIn post drafts from actual results | v0.1 tag; results reproducible from it |

## Not planned
Custom model training (ADR-011), more domain labelling, MLflow, tracing stacks, distillation, multi-GPU,
a web UI beyond a minimal demo.

## Superseded plan (kept for history)


Phases after the spike depend on its decision (GO / PIVOT / RESCOPE). The roadmap
will be revised at the end of week 2. Completion criteria are evidence-based;
numeric performance targets are set only after baselines exist.

| Weeks | Phase | Deliverables | Done when |
|---|---|---|---|
| 1–2 | **0. Feasibility spike** | Baseline tables (LLM-AggreFact, RAGTruth, domain v0), error analysis, decision memo | Gates G1–G4 evaluated and ADR-010 written |
| 3–5 | **1a. GO: ternary model** — fine-tune from FactCG/MiniCheck/ModernBERT on ternary data (RAGTruth-derived + NLI + domain train) | Training code, model card, results vs baselines | Paired-bootstrap comparison vs best baseline on held-out sets reported, win or lose |
| 3–5 | **1b. PIVOT: wrap best verifier** — long-document handling, evidence span extraction | Verifier pipeline module | Matches baseline numbers end-to-end on domain test |
| 6–8 | **2. Abstention & escalation** — calibration, operating-point selection, pluggable escalation (human queue / local larger model) | Escalation module, risk–coverage report, cost model | Operating point chosen on dev; test risk/coverage/escalation rate reported with CIs |
| 9–10 | **3. Serving** — FastAPI service, ONNX/quantised CPU path if it measurably helps, Docker, API tests | `microjudge serve`, Dockerfile, latency benchmark | p50/p95 CPU latency and memory reported; API contract tests pass in CI |
| 11–12 | **4. Robustness & release** — cross-domain test, failure analysis, final benchmark, write-up | v0.1 release, technical report, demo | Report reproducible from tagged commit; LinkedIn posts drafted from actual results |

## Not planned unless evidence demands it
MLflow, Langfuse/OpenTelemetry, distillation from a hosted LLM, multi-GPU training,
a web UI beyond a minimal demo.
