"""Wrapper around LettuceDetect (Kovacs & Recski, 2025; MIT licence).

LettuceDetect is a token-classification model (ModernBERT, up to 8k tokens)
that marks hallucinated spans in an answer. MicroJudge needs a response-level
score, so we use:

    P(supported) = 1 - max(span confidence)      (1.0 when no span is flagged)

This aggregation is our choice, not the authors'; it is logged as an open
question in REVIEW_QUEUE.md.

Install: pip install lettucedetect
"""

from __future__ import annotations

from typing import Sequence

import numpy as np

from microjudge.schema import Example
from microjudge.verifiers.base import Verifier, check_scores


def spans_to_support_prob(spans: Sequence[dict]) -> float:
    if not spans:
        return 1.0
    return 1.0 - max(float(s.get("confidence", 1.0)) for s in spans)


class LettuceDetectVerifier(Verifier):
    def __init__(self, model_path: str):
        from lettucedetect.models.inference import HallucinationDetector

        self.model_path = model_path
        self.name = f"lettucedetect:{model_path.split('/')[-1]}"
        self._det = HallucinationDetector(method="transformer", model_path=model_path)

    def predict_proba(self, examples: Sequence[Example]) -> np.ndarray:
        scores = []
        for e in examples:
            spans = self._det.predict(
                context=[e.document], question=e.question or "", answer=e.claim, output_format="spans"
            )
            scores.append(spans_to_support_prob(spans))
        return check_scores(np.asarray(scores), len(examples), self.name)

    def info(self) -> dict:
        return {"name": self.name, "model_path": self.model_path, "aggregation": "1-max_span_conf"}
