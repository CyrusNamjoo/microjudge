"""Wrapper around Vectara HHEM-2.1-Open (Apache-2.0, flan-t5-base backbone).

The model ships custom code, so it needs ``trust_remote_code=True``. We pin a
revision to avoid silently running changed remote code (DECISIONS.md, ADR-008).
Set HHEM_REVISION to the commit hash recorded on first run.

Input format follows Vectara's guidance for RAG: premise = context (+ question),
hypothesis = response.

Memory: HHEM has no fixed context limit, so memory grows with input length.
The first Kaggle run (2026-12-02) was OOM-killed on CPU with batch size 8 and
inputs near 10k tokens. Defaults are therefore GPU when available and batch
size 1. Override with HHEM_DEVICE / HHEM_BATCH_SIZE.
"""

from __future__ import annotations

import os
from typing import Sequence

import numpy as np

from microjudge.schema import Example
from microjudge.verifiers.base import Verifier, check_scores

HHEM_ID = "vectara/hallucination_evaluation_model"


class HHEMVerifier(Verifier):
    name = "hhem-2.1-open"

    def __init__(self, revision: str | None = None, batch_size: int | None = None, device: str | None = None):
        import torch
        from transformers import AutoModelForSequenceClassification

        self.revision = revision or os.environ.get("HHEM_REVISION", "main")
        self.batch_size = batch_size or int(os.environ.get("HHEM_BATCH_SIZE", "1"))
        self.device = device or os.environ.get("HHEM_DEVICE") or ("cuda" if torch.cuda.is_available() else "cpu")
        self._model = AutoModelForSequenceClassification.from_pretrained(
            HHEM_ID, trust_remote_code=True, revision=self.revision
        )
        self._model.to(self.device)
        self._model.eval()

    @staticmethod
    def _premise(e: Example) -> str:
        return f"{e.document}\n\nQuestion: {e.question}" if e.question else e.document

    def predict_proba(self, examples: Sequence[Example]) -> np.ndarray:
        import torch

        scores: list[float] = []
        with torch.no_grad():
            for i in range(0, len(examples), self.batch_size):
                batch = examples[i : i + self.batch_size]
                pairs = [(self._premise(e), e.claim) for e in batch]
                out = self._model.predict(pairs)
                if hasattr(out, "detach"):
                    out = out.detach().float().cpu().numpy()
                scores.extend(np.asarray(out, dtype=float).reshape(-1).tolist())
                if self.device == "cuda":
                    torch.cuda.empty_cache()
        return check_scores(np.asarray(scores), len(examples), self.name)

    def info(self) -> dict:
        return {"name": self.name, "hf_id": HHEM_ID, "revision": self.revision,
                "device": self.device, "batch_size": self.batch_size}
