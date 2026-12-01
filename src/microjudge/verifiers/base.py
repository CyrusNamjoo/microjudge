from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Sequence

import numpy as np

from microjudge.schema import Example


class Verifier(ABC):
    """Scores (document, claim) pairs. Higher score = more likely supported."""

    name: str = "verifier"

    @abstractmethod
    def predict_proba(self, examples: Sequence[Example]) -> np.ndarray:
        """Return an array of shape (n,) with P(supported) for each example."""

    def info(self) -> dict:
        """Metadata recorded with every run (model id, revision, etc.)."""
        return {"name": self.name}


class ConstantVerifier(Verifier):
    """Trivial baseline: same score for every example. Useful as a sanity floor."""

    def __init__(self, p: float):
        if not 0.0 <= p <= 1.0:
            raise ValueError("p must be in [0, 1]")
        self.p = p
        self.name = f"constant-{p}"

    def predict_proba(self, examples: Sequence[Example]) -> np.ndarray:
        return np.full(len(examples), self.p, dtype=float)


def check_scores(scores: np.ndarray, n: int, name: str) -> np.ndarray:
    scores = np.asarray(scores, dtype=float).reshape(-1)
    if scores.shape[0] != n:
        raise ValueError(f"{name}: expected {n} scores, got {scores.shape[0]}")
    if np.isnan(scores).any() or (scores < 0).any() or (scores > 1).any():
        raise ValueError(f"{name}: scores must be finite probabilities in [0, 1]")
    return scores
