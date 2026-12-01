# Product scope and requirements (v0, 2026-12-01)

## Problem
Organisations deploy LLM assistants over their own documents (policies,
contracts, product docs). Answers that are not backed by the source cause
real harm (wrong leave entitlements, wrong refund terms). Checking every
answer with a large hosted LLM is slow, costly, and sends documents to a
third party.

## What MicroJudge does
Input: `document`, `claim` (an AI response or a sentence of one), optional `question`.
Output:
```json
{"verdict": "supported | unsupported | contradicted | abstain",
 "p_supported": 0.12,
 "confidence": 0.81,
 "evidence": "optional: source span(s) most related to the decision"}
```
* **supported** – the document entails the claim.
* **unsupported** – the document neither confirms nor denies it.
* **contradicted** – the document says otherwise.
* **abstain** – the model is not confident enough; route to escalation.

Grounded ≠ true. MicroJudge never judges real-world truth.

## Functional requirements
- F1 Binary verdict with calibrated `p_supported` (v0).
- F2 Ternary verdict separating unsupported vs contradicted (target, depends on G2).
- F3 Abstention with a threshold chosen on dev data for a stated risk level.
- F4 Escalation hook: abstained items go to a pluggable handler. Default handler
  is a human-review queue or a larger *local* model; a hosted LLM judge only
  for non-sensitive data and only with owner approval (ADR-005).
- F5 Documents longer than the model context are handled (chunking or a long-context backbone).
- F6 HTTP API (FastAPI) with typed request/response schema (Phase 3).

## Non-functional requirements
- N1 Runs on CPU on an ordinary laptop for the default path; latency measured and reported (p50/p95).
- N2 No document leaves the machine on the default path.
- N3 Every reported number is reproducible from a committed config + code version, with bootstrap CIs.
- N4 Evaluation data is never used for training, threshold tuning or calibration.

## Out of scope (for now)
Real-world fact-checking, multilingual support, multimodal inputs, agent trajectories,
a UI beyond a minimal demo, user/tenant management.
