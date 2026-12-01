# Competitive landscape (verified 2026-12-01)

MicroJudge's task is **grounded verification**: given a source document and an
AI-generated claim/response, decide whether the claim is supported by the
document. This is the "grounded factuality / RAG hallucination detection"
problem, *not* general LLM-as-a-judge evaluation. Earlier project documents
listed JudgeLM, Prometheus and JudgeBench as the main competitors; those are
general-purpose judges and are the wrong comparison class (see ADR-001).

## Directly competing open models

| System | Size / backbone | Licence | What it does | Evidence |
|---|---|---|---|---|
| MiniCheck (Tang, Laban, Durrett; EMNLP 2024) | RoBERTa-L, DeBERTa-v3-L, Flan-T5-L (770M); Bespoke-MiniCheck-7B | see repo | Sentence-level fact-checker on grounding documents, trained on synthetic data; built the LLM-AggreFact benchmark. Reports GPT-4-level accuracy at ~400x lower cost. | arXiv:2404.10774; github.com/Liyan06/MiniCheck |
| FactCG (Lei et al., Microsoft; NAACL 2025) | DeBERTa-L and others | see repo | Trained on graph-based multi-hop synthetic data; reports SOTA among <1B models on LLM-AggreFact. | arXiv:2501.17144; github.com/derenlei/FactCG |
| HHEM-2.1-Open (Vectara) | 110M, flan-t5-base | Apache-2.0 (HF gated: asks company/country) | Premise/hypothesis consistency score; unlimited context; custom code (`trust_remote_code`). | huggingface.co/vectara/hallucination_evaluation_model |
| LettuceDetect (Kovács & Recski, 2025) | ModernBERT base/large, 8k context | MIT | Token-level hallucinated-span detection, trained on RAGTruth. | arXiv:2502.17125; github.com/KRLabsOrg/LettuceDetect |
| Granite Guardian 3.3 (IBM) | LLM-based guard model | see model card | Appears on the LLM-AggreFact leaderboard above MiniCheck/FactCG. | LLM-AggreFact leaderboard mirror |

Commercial/hosted: Vectara HHEM-2.3 (API), Patronus Lynx, and LLM-judge
features inside observability platforms (Langfuse, Braintrust, etc.).

## Benchmark reference points

From a mirror of the LLM-AggreFact leaderboard (imported 2026-05-29;
macro balanced accuracy across component datasets):
Granite Guardian 3.3 ≈ 76.5, FactCG-DeBERTa-L ≈ 75.6, MiniCheck-Flan-T5-L ≈ 75.0.
These are the numbers our harness must approximately reproduce before any of
our own results are trusted (spike gate G1). Check the official leaderboard at
llm-aggrefact.github.io on the day of the run; it may have moved.

## Implications for MicroJudge

1. **A small DeBERTa verifier is not a differentiator.** FactCG-DeBERTa-L is
   essentially the "initial model" in the original proposal, and it already
   exists. We will not claim novelty for the model architecture.
2. **Binary only.** All of the above output a single supported/not-supported
   score. None, as far as checked, separates *contradicted* from *unsupported*.
   This is MicroJudge's main product hypothesis (ADR-003) and must be tested,
   not assumed (spike gate G2).
3. **Calibration and abstention are usually not reported.** Papers report
   balanced accuracy at a fixed threshold. Whether scores are calibrated
   enough to support "accept / abstain / escalate" decisions is an open,
   measurable question (gate G3).
4. **Domain shift.** LLM-AggreFact covers news, Wikipedia, QA and summaries.
   Enterprise policy documents (dense numbers, conditions, exceptions) are not
   obviously covered.

## Not yet checked
- Exact licences of MiniCheck/FactCG model weights and each LLM-AggreFact component.
- Whether FactCG ships an easy inference API (wrapper not yet written).
- Any 2026 systems newer than the leaderboard snapshot above.
