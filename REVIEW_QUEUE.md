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
| RQ-009 | Interim G2 outcome (EXP-005) and the GO/PIVOT call | G2(a) clearly fails. G2(b) fails only because MiniCheck-FT5 scores contradictions *higher* than unsupported claims (AUROC lower bound 0.510). Should a "wrong-direction" separation count against the product gap? Is "contradictions are missed more often" (not pre-registered, CIs include 0) worth a pre-registered follow-up? | EXPERIMENT_LOG EXP-005, `docs/spike_plan.md` | pending |

## Recorded reviews
_None yet._

Format for a recorded review:
```
### RQ-00N — reviewed <date> by <reviewer>
Verdict: agree / disagree / partially
Points:
Action taken:
```
