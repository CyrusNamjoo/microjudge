"""Wrapper around MiniCheck (Tang et al., EMNLP 2024).

Install on the GPU runtime:
    pip install "minicheck @ git+https://github.com/Liyan06/MiniCheck.git@main"

MiniCheck chunks long documents internally and returns P(supported).
The API used here follows the project README; confirm on first run.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np

from microjudge.schema import Example
from microjudge.verifiers.base import Verifier, check_scores


class MiniCheckVerifier(Verifier):
    def __init__(self, model_name: str, cache_dir: str | None = None):
        from minicheck.minicheck import MiniCheck

        self.model_name = model_name
        self.name = f"minicheck-{model_name}"
        self._scorer = MiniCheck(model_name=model_name, cache_dir=cache_dir)

    def predict_proba(self, examples: Sequence[Example]) -> np.ndarray:
        docs = [e.document for e in examples]
        claims = [e.claim for e in examples]
        _labels, raw_prob, _, _ = self._scorer.score(docs=docs, claims=claims)
        return check_scores(np.asarray(raw_prob), len(examples), self.name)

    def info(self) -> dict:
        return {"name": self.name, "package": "minicheck", "model_name": self.model_name}
