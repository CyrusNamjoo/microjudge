# Learning log (for the project owner)

Concepts used in the project, in the order they matter. Each has a "check
yourself" question; ask the reviewer/mentor to explain any you can't answer.

| # | Concept | Where it appears | Check yourself |
|---|---|---|---|
| 1 | Natural language inference (entailment / neutral / contradiction) | The whole task; our 3 labels map to NLI | Why is "unsupported" ≈ NLI "neutral"? |
| 2 | Balanced accuracy | Headline metric (`metrics.py`) | Why does predicting "supported" for everything score 0.5, not the share of supported examples? |
| 3 | Bootstrap confidence intervals | Every reported number | What does a CI of [0.70, 0.80] tell you that 0.75 alone doesn't? |
| 4 | Paired bootstrap | `compare.py`, go/no-go gates | Why compare two systems on the same resampled examples instead of checking whether their CIs overlap? |
| 5 | Calibration, ECE, Brier score | `calibration.py`, gate G3 | A model with 90% accuracy can still be badly calibrated — how? |
| 6 | Temperature scaling | `calibration.py` | Why can't temperature scaling change AUROC? |
| 7 | Selective prediction, risk–coverage, AURC | Abstention / escalation | What happens to risk as coverage goes down, and why is that the whole point of abstaining? |
| 8 | Data leakage via shared documents | `split_by_document` | Why is a random example-level split leaky when several claims share one document? |
| 9 | Dev vs test discipline | ADR-007 | Why is choosing the threshold on test data cheating even if you never train on it? |
| 10 | Long-document handling (chunking vs long-context encoders) | MiniCheck chunking, LettuceDetect/ModernBERT 8k | What breaks when a 512-token model sees a 3,000-token policy? |
| 11 | `trust_remote_code` risk and revision pinning | HHEM wrapper, ADR-008 | What could a malicious model repository do if you don't pin a revision? |

Suggested order this week: 1 → 2 → 3 → 8 → 9.
