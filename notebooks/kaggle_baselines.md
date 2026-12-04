# Running baselines on Kaggle

Kaggle notebook settings: **Accelerator: GPU T4 x2** (or P100), **Internet: On**.

## One-time setup (accounts and secrets)
1. **Gated Hugging Face resources.** Log in to huggingface.co and click "Agree and access" on:
   - https://huggingface.co/datasets/lytang/LLM-AggreFact (dataset, gated)
   - https://huggingface.co/vectara/hallucination_evaluation_model (HHEM, gated)
2. **HF token.** huggingface.co → Settings → Access Tokens → New token → type **Read**.
3. **GitHub token** (repo is private). GitHub → Settings → Developer settings → Fine-grained token →
   repository access: only `microjudge`; permission: Contents = Read-only.
4. **Kaggle secrets** (Add-ons → Secrets): `HF_TOKEN` and `GH_TOKEN`. Attach both to the notebook.
   Never paste tokens into cells, chat, or files.

## After any session restart (run this first)
Kaggle wipes `/kaggle/working` when a session ends or restarts (including idle timeouts).
This cell restores everything; it is safe to rerun.

```python
# Cell 0 – setup after restart
import os
from kaggle_secrets import UserSecretsClient
s = UserSecretsClient()
os.environ["HF_TOKEN"] = s.get_secret("HF_TOKEN")
tok = s.get_secret("GH_TOKEN")
%cd /kaggle/working
!rm -rf microjudge && git clone -q https://{tok}@github.com/CyrusNamjoo/microjudge.git
!git clone -q https://github.com/ParticleMedia/RAGTruth.git 2>/dev/null || true
%cd /kaggle/working/microjudge
!pip install -q -e ".[baselines,dev]"
```
Paths after this cell: repo `/kaggle/working/microjudge`, RAGTruth `/kaggle/working/RAGTruth/dataset/`.

## Save results before you leave
Run outputs are lost on restart unless you download them. After each batch of runs:

```bash
%%bash
cd /kaggle/working/microjudge
mkdir -p results/curated
for d in results/2*/; do
  n=$(basename "$d"); mkdir -p "results/curated/$n"
  cp "$d"/{predictions.jsonl,metrics.json,run.json} "results/curated/$n/" 2>/dev/null
  cp "$d"/calibration.json "$d"/metrics_rescored.json "results/curated/$n/" 2>/dev/null || true
done
cd results && zip -qr /kaggle/working/curated.zip curated && ls -la /kaggle/working/curated.zip
```
Download `curated.zip` from the Output panel, unzip it into `results/curated/` in your local clone,
then commit and push. Predictions contain only example ids, labels and scores (no document text),
so they can live in the repo (DECISIONS.md, ADR-012).

## Cells
```python
# Cell 1 – secrets, clone, install, unit tests (first time; after a restart use Cell 0)
import os
from kaggle_secrets import UserSecretsClient
s = UserSecretsClient()
os.environ["HF_TOKEN"] = s.get_secret("HF_TOKEN")
tok = s.get_secret("GH_TOKEN")
!git clone https://{tok}@github.com/CyrusNamjoo/microjudge.git
%cd microjudge
!pip install -q -e ".[baselines,dev]"
!pytest -q
```

```bash
# Cell 2 – smoke test on 200 examples first (catches API/field-name errors fast)
!python -m microjudge.eval.run --verifier minicheck-flan-t5-large --dataset llm-aggrefact --split dev --limit 200 --out results
```

```bash
%%bash
# Cell 3 – baselines on the standard subset (100 per source, seed 0).
# Use %%bash, NOT "!" lines: in "!" lines Jupyter replaces $v with a Python variable named v.
for v in minicheck-flan-t5-large minicheck-deberta-v3-large hhem-2.1-open lettucedetect-base; do
  python -m microjudge.eval.run --verifier $v --dataset llm-aggrefact --split test --sample-per-source 100 --out results
done
```

```bash
# Cell 4 – comparison table for EXPERIMENT_LOG.md (reference: first MiniCheck-FT5 run)
!python -m microjudge.eval.compare results/*-sps100
```

```bash
%%bash
# Cell 5 – dev runs + calibration (spike gate G3). Thresholds/temperature are fitted on dev only.
for v in minicheck-flan-t5-large minicheck-deberta-v3-large hhem-2.1-open lettucedetect-base; do
  python -m microjudge.eval.run --verifier $v --dataset llm-aggrefact --split dev --sample-per-source 100 --out results
done
for v in minicheck-flan-t5-large minicheck-deberta-v3-large hhem-2.1-open lettucedetect-base; do
  dev=$(ls -d results/*_${v}_llm-aggrefact-dev-sps100 | tail -1)
  test=$(ls -d results/*_${v}_llm-aggrefact-test-sps100 | tail -1)
  python -m microjudge.eval.calibrate "$dev" "$test"
done
```

Then download the `results/` folder (Output tab) and share it, or commit the
`metrics.json` + `run.json` files of each run under `results/curated/`.

If a cell fails, copy the full traceback into the chat; field-name and API
mismatches are expected on the first run (see PROJECT_STATE.md → blockers).
To pull code fixes into a running notebook: `!git pull` inside `microjudge/`.

## Ternary NLI baseline (ADR-011, EXP-008)
Needs: Cell 0, GPU T4, internet on, the private dataset `microjudge-domain` attached.
```bash
%%bash
cd /kaggle/working/microjudge
D=$(find /kaggle/input -name domain_v0.jsonl | head -1)
R=/kaggle/working/RAGTruth/dataset
python -m microjudge.eval.run --verifier nli-deberta-v3-large --dataset jsonl --path "$D" --out results/nli
python -m microjudge.eval.run --verifier nli-deberta-v3-large --dataset ragtruth --split test \
  --path $R/response.jsonl --source-info $R/source_info.jsonl --sample-per-source 300 --seed 0 --out results/nli
cd results && zip -qr /kaggle/working/nli_results.zip nli && ls -la /kaggle/working/nli_results.zip
```

## CPU latency (gate G4, EXP-007)
Session settings: **Accelerator: None** (CPU only), internet on, `microjudge-domain` attached. Run Cell 0 first.
```bash
%%bash
cd /kaggle/working/microjudge
D=$(find /kaggle/input -name domain_v0.jsonl | head -1)
for v in minicheck-deberta-v3-large minicheck-flan-t5-large hhem-2.1-open lettucedetect-base; do
  CUDA_VISIBLE_DEVICES= python -m microjudge.eval.latency --verifier $v --path "$D" --n 40 --out results/latency
done
cd results && zip -qr /kaggle/working/latency_results.zip latency && ls -la /kaggle/working/latency_results.zip
```

## Cascade validation (ADR-014, EXP-009)
Session: **GPU T4**, internet on, `microjudge-domain` attached (not needed by this cell, harmless). Cell 0 first.
```bash
%%bash
cd /kaggle/working/microjudge
R=/kaggle/working/RAGTruth/dataset
for v in hhem-2.1-open minicheck-deberta-v3-large; do
  python -m microjudge.eval.run --verifier $v --dataset llm-aggrefact --split dev  --sample-per-source 100 --out results/casc
  python -m microjudge.eval.run --verifier $v --dataset llm-aggrefact --split test --sample-per-source 100 --out results/casc
  python -m microjudge.eval.run --verifier $v --dataset ragtruth --split test --path $R/response.jsonl \
    --source-info $R/source_info.jsonl --sample-per-source 300 --seed 0 --out results/casc
done
g() { ls -d $1 | head -1; }
python -m microjudge.eval.cascade \
  --dev  $(g "results/casc/*_hhem-2.1-open_llm-aggrefact-dev*") $(g "results/casc/*_minicheck-deberta-v3-large_llm-aggrefact-dev*") \
  --test aggrefact $(g "results/casc/*_hhem-2.1-open_llm-aggrefact-test*") $(g "results/casc/*_minicheck-deberta-v3-large_llm-aggrefact-test*") \
  --test ragtruth  $(g "results/casc/*_hhem-2.1-open_ragtruth*") $(g "results/casc/*_minicheck-deberta-v3-large_ragtruth*") \
  --test domain    $(g "results/curated/domain-v0-interim/*hhem*") $(g "results/curated/domain-v0-interim/*minicheck-deberta*") \
  --out results/casc
cd results && zip -qr /kaggle/working/cascade_results.zip casc && ls -la /kaggle/working/cascade_results.zip
```

## API smoke test (real HHEM, CPU)
Session: **Accelerator: None**, internet on. Run Cell 0 first.
```bash
%%bash
cd /kaggle/working/microjudge
pip -q install ".[serve]"
nohup python -m microjudge.api --policy configs/policy.json --mode fast --port 8000 > api.log 2>&1 &
for i in $(seq 1 60); do curl -s localhost:8000/health && break; sleep 5; done; echo
curl -s -X POST localhost:8000/verify -H "Content-Type: application/json" \
  -d '{"document":"Employees are entitled to 20 days of paid annual leave per year.","claim":"Employees get 20 days of paid annual leave each year."}'; echo
curl -s -X POST localhost:8000/verify -H "Content-Type: application/json" \
  -d '{"document":"Employees are entitled to 20 days of paid annual leave per year.","claim":"Employees get 30 days of paid annual leave each year."}'; echo
curl -s -X POST localhost:8000/verify -H "Content-Type: application/json" \
  -d '{"document":"Employees are entitled to 20 days of paid annual leave per year.","claim":"Unused leave is paid out when employees resign."}'; echo
curl -s localhost:8000/stats; echo
tail -5 api.log
```
