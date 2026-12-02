"""Fit threshold + temperature on a DEV run, apply them unchanged to a TEST run.

    python -m microjudge.eval.calibrate results/DEV_RUN results/TEST_RUN [--coverage 0.8]

Both runs must come from the same verifier. Reports, on test:
  * balanced accuracy (pooled and macro) at 0.5 vs the dev-tuned threshold
  * ECE / Brier before and after temperature scaling
  * selective prediction (spike gate G3): the confidence cut-off that answers
    ``--coverage`` of DEV examples is applied to TEST; we report test coverage,
    risk among answered examples, risk at full coverage, and a paired-bootstrap
    CI for the risk reduction. Abstained examples would be escalated.

The 0.8 coverage default is an operating point chosen for illustration, not a
requirement; the risk-coverage curve (AURC) is reported alongside it.
Writes calibration.json into the TEST run directory.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from microjudge.calibration import TemperatureScaler
from microjudge.eval.metrics import (
    aurc,
    balanced_accuracy,
    bootstrap_ci,
    brier,
    expected_calibration_error,
    macro_bootstrap_ci,
    tune_threshold,
)
from microjudge.schema import read_jsonl


def _load(run_dir: Path):
    rows = list(read_jsonl(run_dir / "predictions.jsonl"))
    run = json.loads((run_dir / "run.json").read_text())
    y = np.array([r["binary_label"] for r in rows])
    p = np.array([r["p_supported"] for r in rows])
    src = np.array([r["source"] for r in rows])
    return y, p, src, run


def selective_risk(y, p, threshold: float, conf_cutoff: float):
    """Answer examples whose confidence |p - threshold| >= conf_cutoff; return (coverage, risk)."""
    pred = (p >= threshold).astype(int)
    answered = np.abs(p - threshold) >= conf_cutoff
    cov = float(answered.mean())
    risk = float((pred[answered] != y[answered]).mean()) if answered.any() else float("nan")
    return cov, risk


def risk_reduction_ci(y, p, threshold, conf_cutoff, n_boot=1000, seed=0):
    """Paired bootstrap CI for (risk at full coverage) - (risk among answered)."""
    rng = np.random.default_rng(seed)
    pred = (p >= threshold).astype(int)
    err = (pred != y).astype(float)
    ans = np.abs(p - threshold) >= conf_cutoff

    def diff(ix):
        a = ans[ix]
        if not a.any():
            return None
        return err[ix].mean() - err[ix][a].mean()

    point = diff(np.arange(len(y)))
    stats = [d for d in (diff(rng.integers(0, len(y), len(y))) for _ in range(n_boot)) if d is not None]
    lo, hi = np.quantile(stats, [0.025, 0.975])
    return {"reduction": float(point), "lo": float(lo), "hi": float(hi)}


def calibrate(dev_dir: Path, test_dir: Path, coverage: float = 0.8) -> dict:
    yd, pd, sd, run_d = _load(dev_dir)
    yt, pt, st, run_t = _load(test_dir)
    if run_d["verifier"]["name"] != run_t["verifier"]["name"]:
        raise ValueError(f"Different verifiers: {run_d['verifier']['name']} vs {run_t['verifier']['name']}")
    if run_d["config"].get("split") == run_t["config"].get("split"):
        raise ValueError("Dev and test runs use the same split; refusing to fit and evaluate on the same data")

    thr = tune_threshold(yd, pd)
    ts = TemperatureScaler().fit(yd, pd)
    pt_cal = ts.transform(pt)
    # Temperature scaling maps 0.5 -> 0.5 and is monotone, so the tuned threshold is
    # re-expressed on the calibrated scale for the selective-prediction step.
    thr_cal = float(ts.transform(np.array([thr]))[0])
    pd_cal = ts.transform(pd)
    conf_d = np.abs(pd_cal - thr_cal)
    cutoff = float(np.quantile(conf_d, 1 - coverage))  # answers `coverage` of dev

    cov_t, risk_ans = selective_risk(yt, pt_cal, thr_cal, cutoff)
    risk_full = float(((pt_cal >= thr_cal).astype(int) != yt).mean())
    bacc = lambda t: (lambda yy, pp: balanced_accuracy(yy, pp, t))  # noqa: E731

    out = {
        "verifier": run_t["verifier"]["name"],
        "dev_run": dev_dir.name,
        "test_run": test_dir.name,
        "fitted_on_dev": {"threshold": thr, "temperature": ts.temperature, "n_dev": int(len(yd))},
        "test": {
            "n": int(len(yt)),
            "pooled_bacc_at_0.5": bootstrap_ci(bacc(0.5), yt, pt),
            "pooled_bacc_at_dev_threshold": bootstrap_ci(bacc(thr), yt, pt),
            "macro_bacc_at_0.5": macro_bootstrap_ci(yt, pt, st, 0.5),
            "macro_bacc_at_dev_threshold": macro_bootstrap_ci(yt, pt, st, thr),
            "ece_before": expected_calibration_error(yt, pt),
            "ece_after": expected_calibration_error(yt, pt_cal),
            "brier_before": brier(yt, pt),
            "brier_after": brier(yt, pt_cal),
            "aurc_at_dev_threshold": aurc(yt, pt_cal, thr_cal),
            "selective": {
                "target_dev_coverage": coverage,
                "test_coverage": cov_t,
                "risk_full_coverage": risk_full,
                "risk_answered": risk_ans,
                "risk_reduction": risk_reduction_ci(yt, pt_cal, thr_cal, cutoff),
                "escalation_rate": 1 - cov_t,
            },
        },
    }
    (test_dir / "calibration.json").write_text(json.dumps(out, indent=2))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dev_run", type=Path)
    ap.add_argument("test_run", type=Path)
    ap.add_argument("--coverage", type=float, default=0.8)
    a = ap.parse_args(argv)
    r = calibrate(a.dev_run, a.test_run, a.coverage)
    t, f, sel = r["test"], r["fitted_on_dev"], r["test"]["selective"]
    rr = sel["risk_reduction"]
    print(f"{r['verifier']}: dev threshold {f['threshold']:.2f}, temperature {f['temperature']:.2f}")
    print(f"  macro BAcc  @0.5 {t['macro_bacc_at_0.5']['point']:.3f}  @dev-thr {t['macro_bacc_at_dev_threshold']['point']:.3f} "
          f"[{t['macro_bacc_at_dev_threshold']['lo']:.3f}, {t['macro_bacc_at_dev_threshold']['hi']:.3f}]")
    print(f"  ECE {t['ece_before']:.3f} -> {t['ece_after']:.3f}   Brier {t['brier_before']:.3f} -> {t['brier_after']:.3f}")
    print(f"  selective: coverage {sel['test_coverage']:.2f}, risk {sel['risk_full_coverage']:.3f} -> {sel['risk_answered']:.3f} "
          f"(reduction {rr['reduction']:.3f} [{rr['lo']:.3f}, {rr['hi']:.3f}]), escalate {sel['escalation_rate']:.0%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
