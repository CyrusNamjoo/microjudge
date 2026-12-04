# Architecture decision records

Format: context → decision → alternatives → consequences. Status: Accepted /
Proposed (needs owner approval) / Superseded.

## ADR-001 Frame the task as grounded verification, not general LLM judging — Accepted (2026-12-01)
**Context.** Earlier proposals compared MicroJudge with JudgeLM, Prometheus and
JudgeBench. Those score answer quality in general. MicroJudge checks whether a
response is backed by a given document.
**Decision.** Treat this as grounded factuality / RAG hallucination detection. Compare
against MiniCheck, FactCG, HHEM, LettuceDetect, Granite Guardian; use LLM-AggreFact
and RAGTruth as public benchmarks.
**Consequences.** Clearer baselines and benchmarks; novelty cannot rest on "a small
verifier model" because several exist.

## ADR-002 Baselines first, our model second — Accepted
**Decision.** No training until existing verifiers are reproduced (gate G1) and run on
our domain set. Initial set: MiniCheck (Flan-T5-L, DeBERTa-v3-L, RoBERTa-L), HHEM-2.1-Open,
LettuceDetect-base, a constant baseline. FactCG to be added once its inference API is confirmed.
**Alternatives.** Start fine-tuning DeBERTa immediately (original plan) — rejected: we
would not know whether we beat anything.

## ADR-003 Ternary label schema with binary compatibility — Accepted
**Decision.** Labels `supported | unsupported | contradicted`, plus `not_supported` for
binary datasets where the subtype is unknown. Binary metrics use all data; ternary metrics
only fine-grained labels. RAGTruth response-level labels are derived from span types:
any Conflict span → contradicted; only Baseless spans → unsupported; none → supported.
**Consequences.** The RAGTruth mapping is our construction; it is in REVIEW_QUEUE (RQ-001)
and is hand-checked on 30 examples in the spike.

## ADR-004 No infrastructure in the spike — Accepted
**Decision.** No MLflow, Langfuse, ONNX, Docker or API during weeks 1–2. Runs write
`predictions.jsonl`, `metrics.json`, `run.json` (config, verifier info, git SHA, timing).
CI runs unit tests only.
**Revisit** at Phase 3, and only adopt a tool if it solves a problem we actually have.

## ADR-005 Escalation is local or human by default — Accepted
**Context.** "Local-first/private" conflicts with "escalate to a hosted LLM".
**Decision.** Default escalation targets: human review queue, or a larger model running
locally. A hosted LLM judge is optional, only for non-sensitive data, and requires owner
approval (cost + data disclosure).

## ADR-006 Compute: owner's free GPU runtime; CPU latency on owner's laptop — Accepted
**Context.** Claude's sandbox cannot reach Hugging Face.
**Decision.** Model runs happen on Kaggle (T4/P100) or Colab; CPU latency is measured on
the owner's laptop. Code must therefore be runnable from a clean `pip install -e ".[baselines]"`.

## ADR-007 Evaluation protocol — Accepted
- Thresholds and calibration are fitted on dev splits only and applied unchanged to test.
- Domain set split by document (no document in both dev and test).
- Headline binary metric: balanced accuracy (comparable to the LLM-AggreFact leaderboard);
  also P/R/F1 for unsupported-claim detection, Brier, ECE, AURC.
- Every reported number has a 95% bootstrap CI; system comparisons use paired bootstrap
  on identical examples.
- Small sets (<200) are labelled exploratory.

## ADR-008 Pin remote code — Accepted
HHEM requires `trust_remote_code=True`. Pin the model revision (env `HHEM_REVISION`) to
the commit hash recorded on first run, and record it in `run.json`.
Update 2026-12-02: pinned to `de9a5e6ba9ba49531a022dba17e35ffeb2a6fad8` (default in `hhem.py`).

## ADR-010 Long inputs for unlimited-context verifiers — Accepted (2026-12-02)
**Context.** HHEM OOMs on long LLM-AggreFact documents even at batch size 1 on a 16 GB GPU.
**Decision (revised same day).** Chunk the document (400 words, 50 overlap; max chunk score)
whenever it exceeds 2,000 words; otherwise score the full input, with chunking as a last-resort
OOM fallback. Record how many examples were chunked.
*First version* (chunk only after an OOM) was rejected: it made results depend on GPU memory,
and the fallback failed because memory is not freed inside the `except` block.
**Alternatives.** Always truncate (silently drops evidence); always chunk (changes HHEM's
intended setting for every example); larger GPU (not available for free).
**Consequences.** HHEM results are "HHEM with chunked fallback" and are labelled as such.
Note: the decision memo for the spike moves from ADR-010 to ADR-011.

## ADR-009 Differentiation hypothesis — Proposed (tested by the spike)
Because small binary verifiers already exist, MicroJudge's possible contributions are:
(a) unsupported vs contradicted separation, (b) calibrated abstention + escalation,
(c) robustness on enterprise-policy text, (d) a production-quality local service.
The spike gates G2/G3 decide which of (a)–(c) survive. (d) alone is the PIVOT outcome.

## ADR-012 Commit curated run outputs — Accepted (2026-12-02)
**Context.** A Kaggle session restart deleted all run outputs; only the numbers copied into
EXPERIMENT_LOG.md survived. Predictions are needed to rescore after metric or label-mapping changes
(e.g. after the RAGTruth audit) without rerunning models.
**Decision.** For every reported run, commit `predictions.jsonl`, `metrics.json`, `run.json` (and
`calibration.json` / `metrics_rescored.json` when present) under `results/curated/<run>/`.
They hold ids, labels and scores only, no document text, so dataset licences are not an issue.
Each is ~100 KB per 1,000 examples.
**Consequence.** Runs reported before this ADR (EXP-001 to EXP-004, EXP-002) have no committed
predictions; they will be regenerated if a rescore is needed.

## ADR-013 Double annotation of the domain set — Accepted (2026-12-02, revised 2026-12-03)
**Context.** One annotator labelling alone gives no measure of label reliability; one annotator
"correcting" the other's labels would anchor them.
**Decision.** Every row is labelled independently and blind by two annotators: one human and one LLM
(Claude). Per-row notes and reports refer to them only as **Annotator A** and **Annotator B**.
Agreement (raw and Cohen's kappa) is reported per document before discussion; disagreements are
resolved by discussion and the final label is recorded with both initial labels in `notes`.
Rows flagged `unsure` stay out of the set. Disagreement patterns are turned into explicit rules in
LABELLING_GUIDE.md.
**Disclosure.** Because one annotator is an LLM, any public description of the dataset must say so.

## ADR-011 Spike decision: no custom training; ternary from an existing NLI model — Accepted (2026-12-04)
Decided by the lead engineer (owner delegated the call; review RQ-009 considered).
**Evidence.** G1 met (EXP-001). G3 met, modest (EXP-004). RAGTruth: no binary verifier separates contradicted
from unsupported (EXP-002), so a ternary output is a real gap in the binary tools. Domain set v0 cannot settle
G2(a): its labels are predictable from the generator (EXP-006), and labelling 8 more documents the same way
would cost the owner ~10 hours without fixing that.
**Decision.**
1. No custom model training. Fine-tuning has not been shown to be needed, and an unjustified fine-tune is weaker
   portfolio evidence than a well-evaluated system.
2. Test the reviewer's third option: a pretrained 3-class NLI model
   (`MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli`, MIT) for the ternary verdict, evaluated on
   RAGTruth (subtype AUROC, macro-F1) and on the domain set. If it separates the subtypes, MicroJudge ships
   ternary verdicts from it; if not, ternary is documented as an open gap and the product is binary.
3. Binary verifier: MiniCheck-DeBERTa-v3-L provisionally (best domain calibration/AURC, faster than MC-FT5);
   confirmed after the CPU benchmark (EXP-007).
4. Domain labelling stops at 4 documents (158 examples). The set is kept for sanity checks, the demo and
   qualitative error analysis, with its construction bias stated. Main quantitative claims rest on
   LLM-AggreFact and RAGTruth.
5. Remaining work optimises for a finished, demonstrable system: calibration + abstention + escalation, local
   API, Docker, CI, report.
**Consequences.** Spike closes in week 2. Roadmap compressed (ROADMAP.md). Owner time goes to running Kaggle
cells and understanding the system, not labelling.
**Outcome (2026-12-04, EXP-008).** The NLI model fails as a ternary verifier (macro-F1 0.37 domain, 0.30 RAGTruth;
it labels most unsupported claims as entailed). Per point 2, MicroJudge is **binary**; ternary is an open gap.

## ADR-014 Verifier choice: two-stage cascade (HHEM first, MiniCheck-DeBERTa for uncertain cases) — Accepted, pending validation (2026-12-04)
Supersedes ADR-011 point 3 (MiniCheck-DeBERTa alone).
**Why.** MiniCheck-DeBERTa takes ~13 s per request on CPU; HHEM takes ~3.3 s with similar accuracy on the domain set
and on RAGTruth (EXP-007). An exploratory cascade suggests most of MiniCheck's benefit at ~15% of its cost.
**Design.** Stage 1 HHEM-2.1-Open (Apache-2.0). If its calibrated P(supported) is inside an uncertainty band, stage 2
MiniCheck-DeBERTa-v3-L decides. If stage 2 is also uncertain, the request is escalated (abstain → human/larger model,
G3 machinery).
**Validation rule (fixed before running).** Band and thresholds are tuned on LLM-AggreFact dev only, then evaluated
on LLM-AggreFact test, RAGTruth and domain v0. The cascade ships if its macro BAcc on LLM-AggreFact test is not
worse than HHEM alone (paired bootstrap CI lower bound ≥ 0) at ≤ 30% stage-2 rate; otherwise HHEM ships alone and
MiniCheck-DeBERTa is offered as an optional slower mode.
**Outcome (2026-12-04, EXP-009).** Ship rule not met (cascade − HHEM on LLM-AggreFact test +0.027 [−0.006, +0.056]).
Default verifier: **HHEM-2.1-Open** with dev-fitted temperature 1.56 and threshold 0.54. Optional accurate mode: the cascade
(band 0.24), not MiniCheck alone, because it matches or beats MiniCheck at lower cost (EXP-009). Escalation rate is
monitored because the band shifts across domains.
