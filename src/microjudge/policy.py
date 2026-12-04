"""Decision policy: calibrated score -> verdict, abstention and (optionally) a second stage.

Modes (ADR-014 outcome):
  * fast:     HHEM only. q1 = temperature-scaled P(supported). If |q1 - t1| < abstain1 the
              request is escalated (verdict "abstain"); otherwise supported iff q1 >= t1.
  * accurate: cascade. If |q1 - t1| < band, stage 2 (MiniCheck-DeBERTa) decides with its own
              calibration; if |q2 - t2| < abstain2 the request is escalated.

Every number is fitted on DEV predictions (``fit``) and stored in a JSON policy file that the
service loads. Abstention margins are set so that a target share of DEV requests is answered
(``--coverage``, default 0.8); this operating point is a product choice, not a law.

    python -m microjudge.policy fit --dev1 results/HHEM_DEV --dev2 results/MCDEB_DEV --out configs/policy.json
    python -m microjudge.policy evaluate --policy configs/policy.json --test aggrefact results/HHEM_TEST results/MCDEB_TEST
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from microjudge.calibration import TemperatureScaler
from microjudge.eval.metrics import balanced_accuracy, tune_threshold

SUPPORTED, NOT_SUPPORTED, ABSTAIN = "supported", "not_supported", "abstain"


def _scale(p, temperature: float):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return 1 / (1 + np.exp(-np.log(p / (1 - p)) / temperature))


@dataclass
class StagePolicy:
    verifier: str
    temperature: float
    threshold: float
    abstain_margin: float = 0.0

    def calibrated(self, p):
        return _scale(p, self.temperature)


@dataclass
class Policy:
    stage1: StagePolicy
    stage2: StagePolicy | None = None
    band: float = 0.0  # accurate mode: |q1 - t1| < band -> stage 2
    fitted_on: dict | None = None

    # ---- decisions -------------------------------------------------------
    def decide_stage1(self, p1: float) -> dict:
        q = float(self.stage1.calibrated(p1))
        margin = abs(q - self.stage1.threshold)
        return {"q": q, "margin": margin, "needs_stage2": self.stage2 is not None and margin < self.band,
                "abstain_fast": margin < self.stage1.abstain_margin,
                "verdict": SUPPORTED if q >= self.stage1.threshold else NOT_SUPPORTED}

    def decide_stage2(self, p2: float) -> dict:
        if self.stage2 is None:
            raise ValueError("policy has no stage 2")
        q = float(self.stage2.calibrated(p2))
        margin = abs(q - self.stage2.threshold)
        verdict = ABSTAIN if margin < self.stage2.abstain_margin else (SUPPORTED if q >= self.stage2.threshold else NOT_SUPPORTED)
        return {"q": q, "margin": margin, "verdict": verdict}

    def decide_batch(self, p1, p2=None, mode: str = "fast") -> np.ndarray:
        """Vectorised decisions for evaluation. Returns an array of verdict strings."""
        q1 = self.stage1.calibrated(p1)
        m1 = np.abs(q1 - self.stage1.threshold)
        v = np.where(q1 >= self.stage1.threshold, SUPPORTED, NOT_SUPPORTED).astype(object)
        if mode == "fast":
            v[m1 < self.stage1.abstain_margin] = ABSTAIN
            return v
        if self.stage2 is None or p2 is None:
            raise ValueError("accurate mode needs stage 2 and its scores")
        q2 = self.stage2.calibrated(p2)
        m2 = np.abs(q2 - self.stage2.threshold)
        esc = m1 < self.band
        v2 = np.where(q2 >= self.stage2.threshold, SUPPORTED, NOT_SUPPORTED).astype(object)
        v2[m2 < self.stage2.abstain_margin] = ABSTAIN
        v[esc] = v2[esc]
        return v

    # ---- persistence -----------------------------------------------------
    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)

    @classmethod
    def from_dict(cls, d: dict) -> "Policy":
        return cls(stage1=StagePolicy(**d["stage1"]), stage2=StagePolicy(**d["stage2"]) if d.get("stage2") else None,
                   band=d.get("band", 0.0), fitted_on=d.get("fitted_on"))

    @classmethod
    def load(cls, path) -> "Policy":
        return cls.from_dict(json.loads(Path(path).read_text()))


# ---- fitting ------------------------------------------------------------
def _fit_stage(name, y, p) -> StagePolicy:
    ts = TemperatureScaler().fit(y, p)
    q = ts.transform(p)
    return StagePolicy(verifier=name, temperature=ts.temperature, threshold=tune_threshold(y, q))


def fit_policy(y, p1, name1, p2=None, name2=None, band=0.0, coverage=0.8) -> Policy:
    s1 = _fit_stage(name1, y, p1)
    m1 = np.abs(s1.calibrated(p1) - s1.threshold)
    s1.abstain_margin = float(np.quantile(m1, 1 - coverage)) if coverage < 1 else 0.0
    if p2 is None:
        return Policy(stage1=s1)
    s2 = _fit_stage(name2, y, p2)
    esc = m1 < band
    target_abstain = 1 - coverage
    if esc.any() and target_abstain > 0:
        share = min(target_abstain / esc.mean(), 1.0)
        m2 = np.abs(s2.calibrated(p2[esc]) - s2.threshold)
        s2.abstain_margin = float(np.quantile(m2, share)) if share < 1 else float(m2.max() + 1e-9)
    return Policy(stage1=s1, stage2=s2, band=float(band))


def evaluate_verdicts(y, verdicts, groups=None) -> dict:
    y = np.asarray(y)
    v = np.asarray(verdicts, dtype=object)
    answered = v != ABSTAIN
    pred = (v == SUPPORTED).astype(int)
    err_all = float(np.mean(pred != y))  # abstentions counted as their stage decision would be unknown -> use answered only below
    out = {"n": int(len(y)), "coverage": float(answered.mean()), "abstain_rate": float(1 - answered.mean()),
           "risk_answered": float(np.mean(pred[answered] != y[answered])) if answered.any() else None,
           "bacc_answered": balanced_accuracy(y[answered], pred[answered]) if len(np.unique(y[answered])) == 2 else None}
    if groups is not None:
        g = np.asarray(groups)
        vals = [balanced_accuracy(y[answered & (g == k)], pred[answered & (g == k)]) for k in sorted(set(g))
                if len(np.unique(y[answered & (g == k)])) == 2]
        out["macro_bacc_answered"] = float(np.mean(vals)) if vals else None
    del err_all
    return out


# ---- CLI ----------------------------------------------------------------
def _cli(argv=None) -> int:
    from microjudge.eval.cascade import load_pair
    from microjudge.schema import read_jsonl

    def load_one(d):
        rows = list(read_jsonl(Path(d) / "predictions.jsonl"))
        return (np.array([r["binary_label"] for r in rows]), np.array([r["p_supported"] for r in rows]),
                np.array([r["source"] for r in rows]))

    def vname(d):
        return json.loads((Path(d) / "run.json").read_text())["verifier"]["name"]

    ap = argparse.ArgumentParser(description="Fit or evaluate a MicroJudge decision policy")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fit")
    f.add_argument("--dev1", required=True)
    f.add_argument("--dev2")
    f.add_argument("--band", type=float, default=0.24, help="cascade band (EXP-009)")
    f.add_argument("--coverage", type=float, default=0.8)
    f.add_argument("--out", required=True)
    e = sub.add_parser("evaluate")
    e.add_argument("--policy", required=True)
    e.add_argument("--test", nargs="+", action="append", required=True, metavar="NAME RUN1 [RUN2]")
    args = ap.parse_args(argv)

    if args.cmd == "fit":
        if args.dev2:
            y, p1, p2, _ = load_pair(args.dev1, args.dev2)
            pol = fit_policy(y, p1, vname(args.dev1), p2, vname(args.dev2), band=args.band, coverage=args.coverage)
        else:
            y, p1, _ = load_one(args.dev1)
            pol = fit_policy(y, p1, vname(args.dev1), coverage=args.coverage)
        pol.fitted_on = {"dev1": args.dev1, "dev2": args.dev2, "coverage_target": args.coverage, "n": int(len(y))}
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(pol.to_json())
        print(pol.to_json())
        return 0

    pol = Policy.load(args.policy)
    for t in args.test:
        name, runs = t[0], t[1:]
        if len(runs) == 2:
            y, p1, p2, src = load_pair(*runs)
        else:
            (y, p1, src), p2 = load_one(runs[0]), None
        for mode in (["fast", "accurate"] if p2 is not None and pol.stage2 else ["fast"]):
            r = evaluate_verdicts(y, pol.decide_batch(p1, p2, mode), src)
            print(f"{name} [{mode}] n={r['n']}: coverage {r['coverage']:.2f}, risk on answered {r['risk_answered']:.3f}, "
                  f"macro BAcc on answered {r['macro_bacc_answered']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
