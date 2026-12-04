# Review queue

Items needing independent technical review (ChatGPT as reviewer, or any
other reviewer). Status stays **pending** until an actual review is recorded
here; nothing is assumed approved.

| ID | Item | Question for reviewer | Files | Status |
|---|---|---|---|---|
| RQ-001 | RAGTruth → ternary label mapping (G2(b) result in EXP-002 depends on it; blind audit tool added) | Is "any Conflict span ⇒ contradicted, only Baseless ⇒ unsupported" defensible? Are "Subtle" types reliable enough to include? | `data/loaders.py`, ADR-003 | pending |
| RQ-002 | LettuceDetect response-level score = 1 − max span confidence | Better aggregation (e.g. length-normalised, noisy-OR)? Does this disadvantage LettuceDetect unfairly? | `verifiers/lettucedetect.py` | pending |
| RQ-003 | Spike gates G1–G4 and decision rule | Are the gates falsifiable and sufficient? Any missing failure mode? | `docs/spike_plan.md` | pending |
| RQ-004 | Domain set size (≥150, 50/50 by document) | Is this enough for the exploratory claims we make? Better split strategy? | `docs/spike_plan.md` | pending |
| RQ-005 | Metric choice | Balanced accuracy as headline vs F1 on unsupported detection vs AURC — what should lead the README? | `eval/metrics.py`, ADR-007 | pending |
| RQ-007 | Fairness of LettuceDetect comparison | It is trained on RAGTruth train and evaluated on LLM-AggreFact's RAGTruth subset; inputs >8,192 tokens are truncated by the library. How should results be reported? | EXPERIMENT_LOG EXP-001b | pending |
| RQ-008 | HHEM long-input fallback | Is max-over-chunks fair to HHEM, or should results exclude chunked examples / report both? | `verifiers/hhem.py`, ADR-010 | pending |
| RQ-006 | Bootstrap implementation | Correctness of CI and paired-difference code; resamples with one class are skipped — acceptable? | `eval/metrics.py`, `tests/test_metrics.py` | pending |
| RQ-009 | Interim G2 outcome (EXP-005) and the GO/PIVOT call | G2(a) clearly fails. G2(b) fails only because MiniCheck-FT5 scores contradictions *higher* than unsupported claims (AUROC lower bound 0.510). Should a "wrong-direction" separation count against the product gap? Is "contradictions are missed more often" (not pre-registered, CIs include 0) worth a pre-registered follow-up? | EXPERIMENT_LOG EXP-005, `docs/spike_plan.md` | reviewed 2026-12-04 (see below) |

## Recorded reviews
### RQ-009 — reviewed 2026-12-04 by ChatGPT (independent reviewer; prompt and full reply relayed by the owner)
Verdict: **HOLD** — decide GO / PIVOT only after further checks; also consider a third option, a ternary product
built on an existing NLI model without custom training.
Points:
1. G2(a) not met so far; macro BAcc over different benchmark structures does not establish robustness; more
   documents could change it.
2. G2(b) not met under the rule, but a CI containing 0.5 does not establish chance-level performance. The
   contradiction false-acceptance pattern is exploratory, not confirmed.
3. Llama producing nearly all contradictions is a serious shortcut risk.
4. Missing baseline: a pretrained ternary NLI model.
5. MiniCheck-DeBERTa is a reasonable provisional choice; CPU cost and held-out evaluation still needed.
6. Required: keep the original gates and document their limits; generator-only and claim-only bias diagnostics;
   freeze an improved protocol and finish the 8 documents with more generator diversity; audit contradiction
   labels and the RAGTruth mapping; ternary NLI baseline; pre-register the false-acceptance hypothesis on unseen
   data; CPU latency/memory/throughput; keep ambiguous examples for abstention evaluation.
Lead engineer's response:
- **Agree:** 2 (EXP-002 wording to be softened), 3, 4 (the most valuable point), 5, and all items in 6.
- **Partly disagree, 1:** a reversal of G2(a) needs the 8 new documents to average roughly ≤0.69 for the best
  model, versus 0.65–0.95 so far; unlikely, but cheap to verify because the documents are needed as a test set
  in every branch.
- **Partly disagree, HOLD:** holding the *decision* is right; holding *all building* is not. Work needed in every
  branch (calibration on domain, CPU benchmark, API skeleton) can proceed.
- **Partly disagree, contradiction audit:** a third LLM pass adds little independence; target the audit at rows
  where the ternary NLI baseline disagrees with the gold label.
- **Not answered:** a fairer cross-benchmark comparison (Q2). Proposal: report it descriptively only, and add a
  within-generator comparison on the domain set.
Action taken: execution plan in PROJECT_STATE (week 2); decision moved to end of spike week 2.

Format for a recorded review:
```
### RQ-00N — reviewed <date> by <reviewer>
Verdict: agree / disagree / partially
Points:
Action taken:
```
