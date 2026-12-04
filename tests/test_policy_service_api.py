import json

import numpy as np
import pytest

from microjudge.policy import ABSTAIN, Policy, StagePolicy, evaluate_verdicts, fit_policy
from microjudge.service import MicroJudge


def _data(n=800, seed=0):
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 2, n)
    p1 = np.clip(0.5 + (y - 0.5) * 0.5 + rng.normal(0, 0.2, n), 0.01, 0.99)
    p2 = np.clip(0.5 + (y - 0.5) * 0.8 + rng.normal(0, 0.1, n), 0.01, 0.99)
    return y, p1, p2


def test_fit_fast_policy_hits_coverage_and_lowers_risk():
    y, p1, _ = _data()
    pol = fit_policy(y, p1, "s1", coverage=0.8)
    v = pol.decide_batch(p1, mode="fast")
    r = evaluate_verdicts(y, v)
    assert abs(r["coverage"] - 0.8) < 0.02
    full_risk = np.mean((pol.stage1.calibrated(p1) >= pol.stage1.threshold).astype(int) != y)
    assert r["risk_answered"] < full_risk


def test_fit_accurate_policy_roundtrip(tmp_path):
    y, p1, p2 = _data()
    pol = fit_policy(y, p1, "s1", p2, "s2", band=0.2, coverage=0.8)
    path = tmp_path / "p.json"
    path.write_text(pol.to_json())
    again = Policy.load(path)
    assert again.stage2.verifier == "s2" and again.band == 0.2
    v = again.decide_batch(p1, p2, mode="accurate")
    esc = np.abs(again.stage1.calibrated(p1) - again.stage1.threshold) < again.band
    # abstentions only happen after stage 2, and never more than the target allows
    assert not (v[~esc] == ABSTAIN).any()
    assert (v != ABSTAIN).mean() >= 0.8 - 0.02


class _Fake:
    def __init__(self, p):
        self.p = p
        self.calls = 0

    def predict_proba(self, ex):
        self.calls += 1
        return np.array([self.p])


def _policy():
    return Policy(stage1=StagePolicy("s1", 1.0, 0.5, abstain_margin=0.1),
                  stage2=StagePolicy("s2", 1.0, 0.5, abstain_margin=0.05), band=0.2)


def test_service_fast_and_accurate_paths():
    fakes = {"s1": _Fake(0.55), "s2": _Fake(0.9)}
    fast = MicroJudge(_policy(), "fast", verifier_factory=lambda n: fakes[n])
    r = fast.check("doc", "claim")
    assert r["verdict"] == ABSTAIN and r["escalate"] and r["stage"] == 1
    acc = MicroJudge(_policy(), "accurate", verifier_factory=lambda n: fakes[n])
    r = acc.check("doc", "claim")
    assert r["verdict"] == "supported" and r["stage"] == 2
    fakes["s1"].p = 0.95  # confident -> no stage 2
    calls = fakes["s2"].calls
    assert acc.check("doc", "claim")["stage"] == 1 and fakes["s2"].calls == calls
    s = acc.stats()
    assert s["total"] == 2 and 0 < s["stage2_rate"] < 1
    with pytest.raises(ValueError):
        acc.check("", "claim")


def test_api_endpoints():
    from fastapi.testclient import TestClient

    from microjudge.api import create_app

    fakes = {"s1": _Fake(0.95), "s2": _Fake(0.9)}
    client = TestClient(create_app(MicroJudge(_policy(), "fast", verifier_factory=lambda n: fakes[n])))
    r = client.post("/verify", json={"document": "The leave is 20 days.", "claim": "Leave is 20 days."})
    assert r.status_code == 200 and r.json()["verdict"] == "supported"
    assert client.post("/verify", json={"document": " ", "claim": "x"}).status_code == 422
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/stats").json()["total"] == 1


def test_shipped_policy_file_is_valid():
    pol = Policy.load("configs/policy.json")
    assert pol.stage1.verifier == "hhem-2.1-open" and pol.stage2.verifier == "minicheck-deberta-v3-large"
    assert json.loads(open("configs/policy.json").read())["fitted_on"]["experiment"] == "EXP-010"
