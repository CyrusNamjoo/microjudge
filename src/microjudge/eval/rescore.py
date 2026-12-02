"""Recompute metrics for a saved run from its predictions.jsonl (no model needed).

    python -m microjudge.eval.rescore results/RUN_DIR [--threshold 0.5]

Use after metric code changes, or to try a dev-fitted threshold. Writes
metrics_rescored.json next to the original and never overwrites metrics.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from microjudge.eval.metrics import macro_bootstrap_ci, per_group, subtype_separation, summarize
from microjudge.schema import read_jsonl


def rescore(run_dir: Path, threshold: float = 0.5) -> dict:
    rows = list(read_jsonl(run_dir / "predictions.jsonl"))
    if not rows:
        raise ValueError(f"{run_dir}: no predictions")
    y = np.array([r["binary_label"] for r in rows])
    p = np.array([r["p_supported"] for r in rows])
    sources = [r["source"] for r in rows]
    labels = [r["label"] for r in rows]
    m = summarize(y, p, threshold=threshold)
    m["per_source_balanced_accuracy"] = per_group(y, p, sources, threshold)
    if len(set(sources)) > 1:
        m["macro_balanced_accuracy"] = macro_bootstrap_ci(y, p, sources, threshold)
    if "contradicted" in labels and "unsupported" in labels:
        m["subtype_separation_auroc"] = subtype_separation(labels, p)
    (run_dir / "metrics_rescored.json").write_text(json.dumps(m, indent=2))
    return m


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--threshold", type=float, default=0.5)
    a = ap.parse_args(argv)
    m = rescore(a.run_dir, a.threshold)
    b = m["balanced_accuracy"]
    print(f"pooled BAcc {b['point']:.3f} [{b['lo']:.3f}, {b['hi']:.3f}] (n={b['n']})")
    mac = m.get("macro_balanced_accuracy")
    if mac:
        print(f"macro BAcc over {mac['n_groups']} sources: {mac['point']:.3f} [{mac['lo']:.3f}, {mac['hi']:.3f}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
