"""MicroJudge service core: one call = one verdict, with monitoring counters.

    judge = MicroJudge.from_policy("configs/policy.json", mode="fast")
    judge.check(document="...", claim="...", question=None)
    -> {"verdict": "supported" | "not_supported" | "abstain", "p_supported": 0.83,
        "stage": 1, "escalate": False, "latency_ms": 3200.0, "mode": "fast"}

"abstain" means the system is not confident enough and the request should go to a human or a
larger model (escalate=True). Verifier models are loaded on first use.

Monitoring (EXP-009 lesson): the share of requests going to stage 2 and to escalation shifts
across document types, so ``stats()`` reports both over a rolling window. A rise means the
policy should be re-fitted on in-domain data.
"""

from __future__ import annotations

import time
from collections import deque
from typing import Callable

import numpy as np

from microjudge.policy import ABSTAIN, Policy
from microjudge.schema import Example, Label

MODES = ("fast", "accurate")


class MicroJudge:
    def __init__(self, policy: Policy, mode: str = "fast", verifier_factory: Callable | None = None, window: int = 500):
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        if mode == "accurate" and policy.stage2 is None:
            raise ValueError("accurate mode needs a policy with stage 2")
        self.policy, self.mode = policy, mode
        if verifier_factory is None:
            from microjudge.verifiers import get_verifier

            verifier_factory = get_verifier
        self._factory = verifier_factory
        self._verifiers: dict[str, object] = {}
        self._recent: deque = deque(maxlen=window)
        self.total = 0

    @classmethod
    def from_policy(cls, path, mode: str = "fast", **kw) -> "MicroJudge":
        return cls(Policy.load(path), mode, **kw)

    def _verifier(self, name: str):
        if name not in self._verifiers:
            self._verifiers[name] = self._factory(name)
        return self._verifiers[name]

    def warm_up(self) -> None:
        self._verifier(self.policy.stage1.verifier)
        if self.mode == "accurate":
            self._verifier(self.policy.stage2.verifier)

    @staticmethod
    def _example(document: str, claim: str, question: str | None) -> Example:
        if not document or not document.strip() or not claim or not claim.strip():
            raise ValueError("document and claim must be non-empty")
        # label is unused at inference time
        return Example(id="request", document=document, claim=claim, label=Label.SUPPORTED, question=question)

    def check(self, document: str, claim: str, question: str | None = None) -> dict:
        t0 = time.perf_counter()
        ex = [self._example(document, claim, question)]
        p1 = float(self._verifier(self.policy.stage1.verifier).predict_proba(ex)[0])
        d1 = self.policy.decide_stage1(p1)
        stage, q, verdict = 1, d1["q"], d1["verdict"]
        if self.mode == "fast":
            if d1["abstain_fast"]:
                verdict = ABSTAIN
        elif d1["needs_stage2"]:
            p2 = float(self._verifier(self.policy.stage2.verifier).predict_proba(ex)[0])
            d2 = self.policy.decide_stage2(p2)
            stage, q, verdict = 2, d2["q"], d2["verdict"]
        latency_ms = (time.perf_counter() - t0) * 1000
        self.total += 1
        self._recent.append((verdict, stage, latency_ms))
        return {"verdict": verdict, "p_supported": round(q, 4), "stage": stage, "escalate": verdict == ABSTAIN,
                "latency_ms": round(latency_ms, 1), "mode": self.mode}

    def stats(self) -> dict:
        if not self._recent:
            return {"total": self.total, "window": 0}
        v = [r[0] for r in self._recent]
        lat = np.array([r[2] for r in self._recent])
        return {
            "total": self.total,
            "window": len(self._recent),
            "abstain_rate": v.count(ABSTAIN) / len(v),
            "supported_rate": v.count("supported") / len(v),
            "stage2_rate": sum(r[1] == 2 for r in self._recent) / len(v),
            "latency_ms_p50": float(np.percentile(lat, 50)),
            "latency_ms_p95": float(np.percentile(lat, 95)),
            "expected_dev_abstain_rate": None if self.policy.fitted_on is None
            else round(1 - self.policy.fitted_on.get("coverage_target", 0.8), 3),
        }
