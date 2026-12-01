"""Compare saved runs on the same evaluation set.

    python -m microjudge.eval.compare results/RUN_A results/RUN_B [...] --ref results/RUN_A

Prints a markdown table (ready to paste into EXPERIMENT_LOG.md) with balanced
accuracy, its bootstrap CI, ECE, AURC, latency, and the paired-bootstrap
difference against a reference run.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from microjudge.eval.metrics import balanced_accuracy, paired_bootstrap_diff
from microjudge.schema import read_jsonl


def _load(run_dir: Path) -> tuple[dict, dict, dict[str, tuple[int, float]]]:
    metrics = json.loads((run_dir / "metrics.json").read_text())
    run = json.loads((run_dir / "run.json").read_text())
    preds = {r["id"]: (int(r["binary_label"]), float(r["p_supported"])) for r in read_jsonl(run_dir / "predictions.jsonl")}
    return metrics, run, preds


def compare(run_dirs: list[Path], ref: Path | None = None) -> str:
    loaded = {d: _load(d) for d in run_dirs}
    ids = set.intersection(*(set(v[2]) for v in loaded.values()))
    if not ids:
        raise ValueError("Runs share no example ids; they were not run on the same set")
    for d, (_, _, preds) in loaded.items():
        if len(preds) != len(ids):
            print(f"warning: {d.name} has {len(preds) - len(ids)} examples not shared by all runs; using intersection")
    ids = sorted(ids)
    ref = ref or run_dirs[0]
    y = np.array([loaded[ref][2][i][0] for i in ids])
    p_ref = np.array([loaded[ref][2][i][1] for i in ids])

    rows = ["| run | n | BAcc [95% CI] | ECE | AURC | s/example | Δ BAcc vs ref [95% CI] |",
            "|---|---|---|---|---|---|---|"]
    for d, (m, run, preds) in loaded.items():
        p = np.array([preds[i][1] for i in ids])
        b = m["balanced_accuracy"]
        if d == ref:
            delta = "ref"
        else:
            diff = paired_bootstrap_diff(lambda yy, pp: balanced_accuracy(yy, pp), y, p, p_ref)
            delta = f"{diff['diff']:+.3f} [{diff['lo']:+.3f}, {diff['hi']:+.3f}]"
        rows.append(
            f"| {run['verifier']['name']} | {len(ids)} | {b['point']:.3f} [{b['lo']:.3f}, {b['hi']:.3f}] | "
            f"{m['ece']:.3f} | {m['aurc']:.3f} | {run['seconds_per_example']:.3f} | {delta} |"
        )
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--ref", type=Path)
    a = ap.parse_args(argv)
    print(compare(a.runs, a.ref))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
