"""Two-stage verifier cascade (ADR-014): stage 1 decides when confident, stage 2 otherwise.

Everything is fitted on DEV predictions only and applied unchanged to each TEST set:
  * temperature scaling and a balanced-accuracy threshold for each stage;
  * the uncertainty band m: a request goes to stage 2 when |P1 - t1| < m.
    m maximises dev macro balanced accuracy subject to a stage-2 rate <= --max-stage2
    (ties -> smaller m).

    python -m microjudge.eval.cascade \
        --dev results/HHEM_DEV results/MCDEB_DEV \
        --test aggrefact results/HHEM_TEST results/MCDEB_TEST \
        --test ragtruth results/HHEM_RT results/MCDEB_RT \
        --out results/cascade

The first --test set is the primary one for the ADR-014 ship rule: the cascade ships if its
macro BAcc minus stage 1 alone has a paired-bootstrap CI lower bound >= 0 and the stage-2
rate is <= --max-stage2. Expected latency uses the EXP-007 CPU means unless overridden.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from microjudge.calibration import TemperatureScaler
from microjudge.eval.metrics import balanced_accuracy, macro_bootstrap_ci, tune_threshold
from microjudge.schema import read_jsonl


def load_pair(dir1: Path, dir2: Path):
    """Load two runs over the same examples, aligned by id."""
    r1 = {r["id"]: r for r in read_jsonl(Path(dir1) / "predictions.jsonl")}
    r2 = {r["id"]: r for r in read_jsonl(Path(dir2) / "predictions.jsonl")}
    if set(r1) != set(r2):
        raise ValueError(f"Runs cover different examples: {len(set(r1) ^ set(r2))} ids differ ({dir1} vs {dir2})")
    ids = sorted(r1)
    y = np.array([r1[i]["binary_label"] for i in ids])
    if any(r1[i]["binary_label"] != r2[i]["binary_label"] for i in ids):
        raise ValueError("Label mismatch between runs")
    p1 = np.array([r1[i]["p_supported"] for i in ids])
    p2 = np.array([r2[i]["p_supported"] for i in ids])
    src = np.array([r1[i]["source"] for i in ids])
    return y, p1, p2, src


def macro_bacc(y, pred, groups) -> float:
    vals = [balanced_accuracy(y[groups == g], pred[groups == g]) for g in sorted(set(groups))
            if len(np.unique(y[groups == g])) == 2]
    return float(np.mean(vals))


def paired_macro_diff(y, pred_a, pred_b, groups, n_boot=1000, seed=0) -> dict:
    """Stratified (within-group) paired bootstrap CI of macro BAcc(a) - macro BAcc(b)."""
    groups = np.asarray(groups)
    idx = [np.where(groups == g)[0] for g in sorted(set(groups))]
    idx = [ix for ix in idx if len(np.unique(y[ix])) == 2]
    rng = np.random.default_rng(seed)

    def diff(sel):
        a, b = [], []
        for ix in sel:
            if len(np.unique(y[ix])) < 2:
                return None
            a.append(balanced_accuracy(y[ix], pred_a[ix]))
            b.append(balanced_accuracy(y[ix], pred_b[ix]))
        return float(np.mean(a) - np.mean(b))

    point = diff(idx)
    stats = [d for d in (diff([rng.choice(ix, len(ix)) for ix in idx]) for _ in range(n_boot)) if d is not None]
    lo, hi = np.quantile(stats, [0.025, 0.975])
    return {"diff": point, "lo": float(lo), "hi": float(hi)}


class Cascade:
    def __init__(self, max_stage2: float = 0.30, grid=None):
        self.max_stage2 = max_stage2
        self.grid = np.round(np.arange(0.0, 0.501, 0.01), 2) if grid is None else np.asarray(grid)

    def fit(self, y, p1, p2, groups):
        self.ts1 = TemperatureScaler().fit(y, p1)
        self.ts2 = TemperatureScaler().fit(y, p2)
        q1, q2 = self.ts1.transform(p1), self.ts2.transform(p2)
        self.t1, self.t2 = tune_threshold(y, q1), tune_threshold(y, q2)
        best = (-1.0, None, None)
        self.dev_curve = []
        for m in self.grid:
            pred, esc = self._decide(q1, q2, m)
            rate = float(esc.mean())
            score = macro_bacc(y, pred, groups)
            self.dev_curve.append({"m": float(m), "stage2_rate": rate, "macro_bacc": score})
            if rate <= self.max_stage2 and score > best[0] + 1e-9:
                best = (score, float(m), rate)
        self.m = best[1]
        self.dev_macro, self.dev_rate = best[0], best[2]
        return self

    def _decide(self, q1, q2, m):
        esc = np.abs(q1 - self.t1) < m
        pred = np.where(esc, q2 >= self.t2, q1 >= self.t1).astype(int)
        return pred, esc

    def predict(self, p1, p2):
        return self._decide(self.ts1.transform(p1), self.ts2.transform(p2), self.m)

    def stage_preds(self, p1, p2):
        return (self.ts1.transform(p1) >= self.t1).astype(int), (self.ts2.transform(p2) >= self.t2).astype(int)

    def params(self) -> dict:
        return {"T1": self.ts1.temperature, "T2": self.ts2.temperature, "t1": self.t1, "t2": self.t2,
                "band_m": self.m, "max_stage2": self.max_stage2, "dev_macro_bacc": self.dev_macro,
                "dev_stage2_rate": self.dev_rate}


def evaluate_set(c: Cascade, y, p1, p2, src, lat1: float, lat2: float) -> dict:
    pred, esc = c.predict(p1, p2)
    s1, s2 = c.stage_preds(p1, p2)
    rate = float(esc.mean())
    out = {"n": int(len(y)), "stage2_rate": rate, "expected_cpu_seconds": lat1 + rate * lat2,
           "stage1_cpu_seconds": lat1, "stage2_alone_cpu_seconds": lat2}
    multi = len(set(src)) > 1
    for name, pr in (("stage1", s1), ("stage2", s2), ("cascade", pred)):
        if multi:
            out[name] = macro_bootstrap_ci(y, pr.astype(float), src)
        else:
            out[name] = {"point": balanced_accuracy(y, pr)}
    if multi:
        out["cascade_minus_stage1"] = paired_macro_diff(y, pred, s1, src)
        out["cascade_minus_stage2"] = paired_macro_diff(y, pred, s2, src)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Fit a two-stage cascade on dev, evaluate on test sets")
    ap.add_argument("--dev", nargs=2, required=True, metavar=("STAGE1_RUN", "STAGE2_RUN"))
    ap.add_argument("--test", nargs=3, action="append", required=True, metavar=("NAME", "STAGE1_RUN", "STAGE2_RUN"))
    ap.add_argument("--max-stage2", type=float, default=0.30)
    ap.add_argument("--lat1", type=float, default=3.52, help="stage-1 mean CPU seconds (EXP-007 HHEM)")
    ap.add_argument("--lat2", type=float, default=12.94, help="stage-2 mean CPU seconds (EXP-007 MiniCheck-DeBERTa)")
    ap.add_argument("--out", default="results/cascade")
    args = ap.parse_args(argv)

    y, p1, p2, src = load_pair(*args.dev)
    c = Cascade(args.max_stage2).fit(y, p1, p2, src)
    report = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "dev": args.dev, "params": c.params(),
              "dev_curve": c.dev_curve, "tests": {}}
    print(f"fitted on dev (n={len(y)}): band m={c.m}, dev stage-2 rate {c.dev_rate:.2f}, dev macro BAcc {c.dev_macro:.3f}")
    for name, d1, d2 in args.test:
        yt, q1, q2, st = load_pair(d1, d2)
        r = evaluate_set(c, yt, q1, q2, st, args.lat1, args.lat2)
        report["tests"][name] = r
        line = (f"{name} (n={r['n']}): stage1 {r['stage1']['point']:.3f} | stage2 {r['stage2']['point']:.3f} | "
                f"cascade {r['cascade']['point']:.3f} | stage-2 rate {r['stage2_rate']:.2f} | ~{r['expected_cpu_seconds']:.1f}s/request")
        print(line)
        if "cascade_minus_stage1" in r:
            d = r["cascade_minus_stage1"]
            print(f"    cascade - stage1: {d['diff']:+.3f} [{d['lo']:+.3f}, {d['hi']:+.3f}]")
    primary = report["tests"][args.test[0][0]]
    d = primary.get("cascade_minus_stage1")
    ships = bool(d and d["lo"] >= 0 and primary["stage2_rate"] <= args.max_stage2)
    report["ship_rule"] = {"primary": args.test[0][0], "cascade_ships": ships}
    print(f"ADR-014 ship rule on {args.test[0][0]}: {'CASCADE SHIPS' if ships else 'stage 1 alone ships'}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = Path(args.out) / f"{stamp}_cascade"
    out.mkdir(parents=True, exist_ok=True)
    (out / "cascade.json").write_text(json.dumps(report, indent=2))
    print(f"-> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
