"""Wrapper around Vectara HHEM-2.1-Open (Apache-2.0, flan-t5-base backbone).

The model ships custom code, so it needs ``trust_remote_code=True``. We pin a
revision to avoid silently running changed remote code (DECISIONS.md, ADR-008).
Set HHEM_REVISION to the commit hash recorded on first run.

Input format follows Vectara's guidance for RAG: premise = context (+ question),
hypothesis = response.

Memory: HHEM has no fixed context limit and attention memory grows
quadratically with input length. Run history (2026-12-02):
  1. CPU, batch 8           -> host RAM OOM (process killed).
  2. GPU T4, batch 1        -> CUDA OOM on one long example (~12k tokens).
  3. OOM-triggered chunking -> chunk also OOMed: memory from the failed forward
     was still referenced inside the ``except`` block, so it could not be freed.
Current behaviour (ADR-010, revised):
  * documents longer than HHEM_MAX_WORDS words (default 2000) are chunked
    up front (400 words, 50 overlap; max P(supported) over chunks). A fixed
    rule keeps results independent of GPU size.
  * shorter documents are scored whole; if that still OOMs, memory is freed
    *after* leaving the except block and the example is chunked.
``n_chunked`` in run.json counts chunked examples.
"""

from __future__ import annotations

import os
from typing import Sequence

import numpy as np

from microjudge.schema import Example
from microjudge.verifiers.base import Verifier, check_scores

HHEM_ID = "vectara/hallucination_evaluation_model"
# Revision observed on the first successful load (Kaggle, 2026-12-02); pinned per ADR-008.
HHEM_DEFAULT_REVISION = "de9a5e6ba9ba49531a022dba17e35ffeb2a6fad8"


def chunk_words(text: str, size: int = 400, overlap: int = 50) -> list[str]:
    """Split text into overlapping chunks of about ``size`` words."""
    if size <= overlap:
        raise ValueError("size must be larger than overlap")
    words = text.split()
    if len(words) <= size:
        return [text]
    step = size - overlap
    return [" ".join(words[i : i + size]) for i in range(0, max(len(words) - overlap, 1), step)]


class HHEMVerifier(Verifier):
    name = "hhem-2.1-open"

    def __init__(self, revision: str | None = None, batch_size: int | None = None, device: str | None = None):
        import torch
        from transformers import AutoModelForSequenceClassification

        self.revision = revision or os.environ.get("HHEM_REVISION", HHEM_DEFAULT_REVISION)
        self.n_chunked = 0
        self.max_words = int(os.environ.get("HHEM_MAX_WORDS", "2000"))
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

    def _score(self, pairs: list[tuple[str, str]]) -> list[float]:
        out = self._model.predict(pairs)
        if hasattr(out, "detach"):
            out = out.detach().float().cpu().numpy()
        return np.asarray(out, dtype=float).reshape(-1).tolist()

    def _score_chunked(self, e: Example) -> float:
        self.n_chunked += 1
        q = f"\n\nQuestion: {e.question}" if e.question else ""
        return max(self._score([(c + q, e.claim)])[0] for c in chunk_words(e.document))

    def _score_one(self, e: Example) -> float:
        import torch

        if len(e.document.split()) > self.max_words:
            return self._score_chunked(e)
        oom = False
        try:
            return self._score([(self._premise(e), e.claim)])[0]
        except torch.OutOfMemoryError:
            oom = True
        # Outside the except block the failed forward's tensors are unreferenced and can be freed.
        if oom and self.device == "cuda":
            torch.cuda.empty_cache()
        return self._score_chunked(e)

    def predict_proba(self, examples: Sequence[Example]) -> np.ndarray:
        import torch

        scores: list[float] = []
        with torch.no_grad():
            if self.batch_size == 1:
                for e in examples:
                    scores.append(self._score_one(e))
                    if self.device == "cuda":
                        torch.cuda.empty_cache()
            else:  # faster, no OOM fallback; use only when inputs are known to be short
                for i in range(0, len(examples), self.batch_size):
                    batch = examples[i : i + self.batch_size]
                    scores.extend(self._score([(self._premise(e), e.claim) for e in batch]))
        return check_scores(np.asarray(scores), len(examples), self.name)

    def info(self) -> dict:
        return {"name": self.name, "hf_id": HHEM_ID, "revision": self.revision,
                "device": self.device, "batch_size": self.batch_size,
                "n_chunked": self.n_chunked, "max_words_before_chunking": self.max_words,
                "chunking": "400 words, 50 overlap, max over chunks"}
