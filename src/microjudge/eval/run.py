"""Run one verifier on one evaluation set and save predictions + metrics.

Examples
--------
On a GPU runtime (Kaggle/Colab):

    python -m microjudge.eval.run --verifier minicheck-flan-t5-large \
        --dataset llm-aggrefact --split test --out results/

    python -m microjudge.eval.run --verifier hhem-2.1-open \
        --dataset jsonl --path data/domain/domain_v0.jsonl --out results/

Outputs (one directory per run):
    predictions.jsonl  - id, source, label, binary_label, p_supported
    metrics.json       - summary metrics with bootstrap CIs, per-source breakdown
    run.json           - config, verifier info, timing, environment
"""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import numpy as np

from microjudge.eval.metrics import macro_bootstrap_ci, per_group, subtype_separation, summarize, ternary_report
from microjudge.schema import Example, Label, load_examples, write_jsonl
from microjudge.verifiers import available, get_verifier
from microjudge.verifiers.base import Verifier, check_scores


def load_eval_set(dataset: str, split: str, path: str | None, limit: int | None, source_info: str | None):
    if dataset == "jsonl":
        if not path:
            raise SystemExit("--path is required for --dataset jsonl")
        ex = load_examples(path)
        return ex[:limit] if limit else ex
    if dataset == "llm-aggrefact":
        from microjudge.data.loaders import load_llm_aggrefact

        return load_llm_aggrefact(split=split, limit=limit)
    if dataset == "ragtruth":
        from microjudge.data.loaders import load_ragtruth

        if not (path and source_info):
            raise SystemExit("--path (response.jsonl) and --source-info are required for ragtruth")
        return load_ragtruth(path, source_info, split=split, limit=limit)
    raise SystemExit(f"Unknown dataset {dataset!r}")


def sample_per_source(examples: Sequence[Example], n: int, seed: int = 0) -> list[Example]:
    """Take up to n examples from each source dataset (seeded), so small runs cover every
    source instead of the first rows of one. Order: by source, then original order."""
    import random

    by_src: dict[str, list[Example]] = {}
    for e in examples:
        by_src.setdefault(e.source, []).append(e)
    rng = random.Random(seed)
    out: list[Example] = []
    for src in sorted(by_src):
        group = by_src[src]
        idx = sorted(rng.sample(range(len(group)), min(n, len(group))))
        out.extend(group[i] for i in idx)
    return out


def _git_sha() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return None


def evaluate(
    verifier: Verifier, examples: Sequence[Example], out_dir: Path, run_name: str, config: dict, threshold: float = 0.5
) -> dict:
    if not examples:
        raise ValueError("No examples to evaluate")
    t0 = time.perf_counter()
    p = check_scores(verifier.predict_proba(examples), len(examples), verifier.name)
    elapsed = time.perf_counter() - t0

    y = np.array([e.binary_label for e in examples])
    metrics = summarize(y, p, threshold=threshold)
    sources = [e.source for e in examples]
    metrics["per_source_balanced_accuracy"] = per_group(y, p, sources, threshold)
    if len(set(sources)) > 1:
        metrics["macro_balanced_accuracy"] = macro_bootstrap_ci(y, p, sources, threshold)
    labels = [e.label for e in examples]
    if Label.CONTRADICTED in labels and Label.UNSUPPORTED in labels:
        metrics["subtype_separation_auroc"] = subtype_separation(labels, p)
    tern = None
    if hasattr(verifier, "predict_ternary"):
        tern = np.asarray(verifier.predict_ternary(examples), dtype=float)
        if all(lab in (Label.SUPPORTED, Label.UNSUPPORTED, Label.CONTRADICTED) for lab in labels):
            metrics["ternary"] = ternary_report(labels, tern)
        if Label.CONTRADICTED in labels and Label.UNSUPPORTED in labels:
            # among not-supported: does P(contra) relative to P(unsup) rank contradictions first?
            share = tern[:, 2] / np.clip(tern[:, 1] + tern[:, 2], 1e-12, None)
            metrics["subtype_separation_auroc_pcontra"] = subtype_separation(labels, share)

    run_dir = out_dir / run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(
        run_dir / "predictions.jsonl",
        (
            {"id": e.id, "source": e.source, "label": e.label.value, "binary_label": e.binary_label, "p_supported": float(s),
             **({"p_unsupported": float(tern[i, 1]), "p_contradicted": float(tern[i, 2])} if tern is not None else {})}
            for i, (e, s) in enumerate(zip(examples, p))
        ),
    )
    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=2))
    run_info = {
        "run_name": run_name,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "config": config,
        "verifier": verifier.info(),
        "n_examples": len(examples),
        "wall_seconds": elapsed,
        "seconds_per_example": elapsed / len(examples),
        "git_sha": _git_sha(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
    }
    (run_dir / "run.json").write_text(json.dumps(run_info, indent=2))
    return {"metrics": metrics, "run": run_info, "dir": str(run_dir)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--verifier", required=True, help=f"one of {available()}")
    ap.add_argument("--dataset", required=True, choices=["llm-aggrefact", "ragtruth", "jsonl"])
    ap.add_argument("--split", default="test")
    ap.add_argument("--path", help="jsonl examples, or RAGTruth response.jsonl")
    ap.add_argument("--source-info", help="RAGTruth source_info.jsonl")
    ap.add_argument("--limit", type=int, help="first N rows only (smoke tests; biased for metrics)")
    ap.add_argument("--sample-per-source", type=int, help="seeded sample of up to N rows per source dataset")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--threshold", type=float, default=0.5, help="fit on dev, never on test")
    ap.add_argument("--out", default="results")
    args = ap.parse_args(argv)

    if args.limit and args.sample_per_source:
        raise SystemExit("Use either --limit or --sample-per-source, not both")
    examples = load_eval_set(args.dataset, args.split, args.path, args.limit, args.source_info)
    suffix = ""
    if args.sample_per_source:
        examples = sample_per_source(examples, args.sample_per_source, args.seed)
        suffix = f"-sps{args.sample_per_source}"
    verifier = get_verifier(args.verifier)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_name = f"{stamp}_{args.verifier}_{args.dataset}-{args.split}{suffix}"
    res = evaluate(verifier, examples, Path(args.out), run_name, vars(args), args.threshold)
    b = res["metrics"]["balanced_accuracy"]
    print(f"{args.verifier} on {args.dataset}/{args.split} (n={b['n']}): "
          f"pooled BAcc {b['point']:.3f} [{b['lo']:.3f}, {b['hi']:.3f}]  -> {res['dir']}")
    mac = res["metrics"].get("macro_balanced_accuracy")
    if mac:
        print(f"macro BAcc over {mac['n_groups']} sources: {mac['point']:.3f} [{mac['lo']:.3f}, {mac['hi']:.3f}]")
        for k, v in res["metrics"]["per_source_balanced_accuracy"].items():
            if k != "_macro":
                print(f"  {k}: {v:.3f}")
    m = res["metrics"]
    for key in ("subtype_separation_auroc", "subtype_separation_auroc_pcontra"):
        if key in m:
            print(f"{key}: {m[key]['point']:.3f} [{m[key]['lo']:.3f}, {m[key]['hi']:.3f}]")
    if "ternary" in m:
        t = m["ternary"]
        print(f"ternary acc {t['accuracy']:.3f}, macro-F1 {t['macro_f1']['point']:.3f} "
              f"[{t['macro_f1']['lo']:.3f}, {t['macro_f1']['hi']:.3f}]; confusion (gold rows S/U/C): {t['confusion']['matrix']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
