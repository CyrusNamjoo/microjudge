# Running baselines on Kaggle

Kaggle notebook settings: **Accelerator: GPU T4 x2** (or P100), **Internet: On**.
HHEM is gated on Hugging Face: accept its terms on the model page with your HF
account, then add an `HF_TOKEN` Kaggle secret.

```bash
# Cell 1 – install
!git clone https://github.com/CyrusNamjoo/microjudge.git
%cd microjudge
!pip install -q -e ".[baselines,dev]"
!pytest -q
```

```python
# Cell 2 – HF login for gated models
from kaggle_secrets import UserSecretsClient
import os
os.environ["HF_TOKEN"] = UserSecretsClient().get_secret("HF_TOKEN")
```

```bash
# Cell 3 – smoke test on 200 examples first (catches API/field-name errors fast)
!python -m microjudge.eval.run --verifier minicheck-flan-t5-large --dataset llm-aggrefact --split dev --limit 200 --out results
```

```bash
# Cell 4 – full runs (dev for threshold/calibration, test for reporting)
!for v in minicheck-flan-t5-large minicheck-deberta-v3-large hhem-2.1-open lettucedetect-base; do \
    for s in dev test; do \
      python -m microjudge.eval.run --verifier $v --dataset llm-aggrefact --split $s --out results; \
    done; done
```

```bash
# Cell 5 – comparison table for EXPERIMENT_LOG.md
!python -m microjudge.eval.compare results/*_llm-aggrefact-test
```

Then download the `results/` folder (Output tab) and share it, or commit the
`metrics.json` + `run.json` files of each run under `results/curated/`.

If a cell fails, copy the full traceback into the chat; field-name and API
mismatches are expected on the first run (see PROJECT_STATE.md → blockers).
