# Interview notes: MicroJudge

These are for the owner to prepare for interviews. Every number here is in EXPERIMENT_LOG.md. If you can't
explain a line in your own words, re-read the linked experiment before using it.

## 30-second version
"I built a service that checks whether an AI answer is supported by its source document, for example a
chatbot answering from HR policies. It runs on CPU and abstains when it's unsure, so a human can check
those cases. On a standard benchmark, abstaining on about 19% of requests cut errors on the rest from 21%
to 17%. On RAGTruth the same settings abstained on 40%, which is why the service monitors that rate. I'd planned to train my own model, but a two-week feasibility
study with pass/fail criteria written in advance showed the existing open models were good enough, so I
built the system around them."

## The story in five decisions
1. **Reproduced a published number before trusting my code.** MiniCheck: 0.769 [0.735, 0.802] vs the published
   0.750 (EXP-001). Why: if the harness is wrong, every later number is wrong.
2. **Wrote pass/fail gates before running experiments.** For example, "train only if existing verifiers can't
   tell 'contradicted' from 'unsupported'" (docs/spike_plan.md). Why: so results couldn't be reinterpreted
   after seeing them.
3. **Found a bias in my own dataset.** In my 158-claim policy set, which LLM wrote a claim predicted its label
   with 0.92 balanced accuracy (EXP-006). So that set couldn't support the claim that "verifiers do fine on
   policy documents", and an effect I'd seen ("contradictions slip through more") mostly disappeared when I
   held the generator fixed.
4. **Picked the model on cost, not just accuracy.** MiniCheck-DeBERTa: ~13 s per request on CPU. HHEM:
   3.3 s at similar accuracy (EXP-007).
5. **Kept my own rule when it went against me.** A two-model cascade improved accuracy on all three test
   sets, but the gain on the main set had a CI lower bound of −0.006, below my pre-set bar. So HHEM ships as
   the default and the cascade is an optional mode (EXP-009).

## Numbers to know
| What | Number |
|---|---|
| Error, all answered → with abstention (LLM-AggreFact / RAGTruth / policy set) | 21.0→17.1% / 25.4→13.1% / 19.0→15.0% |
| Share answered (target 80%) | 81% / 60% / 80% |
| CPU latency, HHEM vs MiniCheck-DeBERTa | 3.3 s vs ~13 s per request; 1.2 GB vs 2.5 GB RAM |
| Cascade: requests sent to stage 2 | 29% on LLM-AggreFact, 52% on RAGTruth |
| NLI model as three-way verifier | macro-F1 0.37 (policy set), 0.30 (RAGTruth): failed |
| Annotation agreement (Cohen's kappa) per document | 0.67, 0.40, 0.63, 0.83 |

## Questions you will likely get
**Why didn't you fine-tune a model?**
Fine-tuning only makes sense if there's a gap the existing models don't cover. I tested for one and couldn't
show it on binary verification. The three-way gap I did find, an off-the-shelf NLI model didn't close.
Training to close it would need hundreds of carefully labelled contradiction examples, which I didn't have.
A fine-tune without evidence it's needed would have been weaker work.

**What is calibration and why does it matter here?**
A model's 0.9 should be right about 90% of the time. Abstention uses the confidence to decide when to hand
off, so if confidences are off, you abstain on the wrong cases. I used temperature scaling: one parameter,
fitted on dev data. HHEM's ECE on the benchmark went from 0.094 to 0.043.

**How did you avoid overfitting your thresholds?**
Everything (temperature, threshold, abstention margin, cascade band) was fitted on LLM-AggreFact dev only and
applied unchanged to three test sets. Where something didn't transfer, I reported it: coverage dropped to
60% on RAGTruth.

**What would break in production?**
Distribution shift. The abstain and escalation rates change with the document type. That's why the API
reports them on `/stats`. In production I'd alert when they drift from what dev predicts, and re-fit on a
small labelled in-domain sample.

**Why balanced accuracy, and why bootstrap CIs?**
The classes are imbalanced, and LLM-AggreFact is reported as a macro average over its sources, so I followed
that. Bootstrap CIs, because with about 1,000 examples a 2-point difference can be noise. Several of my
"improvements" were exactly that.

**How was the dataset labelled?**
Two annotators labelled blind and then adjudicated: me, and an LLM (Claude). I disclose that. Agreement
ranged from κ 0.40 to 0.83. After the low-agreement document, the labelling guide was tightened with a fixed
decision order, and agreement went up.

**What would you do with more time?**
A larger in-domain test set where labels aren't predictable from the generator. A pre-registered test of
whether contradictions get through more often than unsupported claims. And INT8/ONNX quantisation to cut
CPU latency.

## Weak points to own, not hide
* Binary only. Three-way separation is unsolved here.
* The policy set is small, biased, and partly LLM-labelled.
* Latency was measured on a weak cloud CPU, not a real laptop.
* No real users or production traffic.
