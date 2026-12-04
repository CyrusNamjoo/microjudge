"""Ternary verifier from an off-the-shelf 3-class NLI model (ADR-011).

Default model: MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli (MIT).
NLI labels map directly onto ours: entailment -> supported, neutral -> unsupported,
contradiction -> contradicted. No training.

Premise = document chunk, hypothesis = claim. The model reads at most 512 tokens,
so documents are split into overlapping word windows (NLI_CHUNK_WORDS, default 300,
overlap 50) and each chunk is scored. Aggregation (``aggregate_chunks``):
take the chunk with the strongest *decisive* evidence, i.e. the largest
P(entailment) or P(contradiction), and use that chunk's full distribution.
A claim is supported if some passage entails it and contradicted if some passage
contradicts it more strongly than any passage entails it; otherwise neutral wins.
"""

from __future__ import annotations

import os
from typing import Sequence

import numpy as np

from microjudge.schema import Example
from microjudge.verifiers.base import Verifier, check_scores
from microjudge.verifiers.hhem import chunk_words

NLI_DEFAULT_ID = "MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli"
# order of our ternary columns
TERNARY_COLUMNS = ("supported", "unsupported", "contradicted")
_NLI_TO_OURS = {"entailment": 0, "neutral": 1, "contradiction": 2}


def aggregate_chunks(chunk_probs: np.ndarray) -> np.ndarray:
    """chunk_probs: (m, 3) rows in TERNARY_COLUMNS order. Returns one (3,) row."""
    cp = np.asarray(chunk_probs, dtype=float)
    if cp.ndim != 2 or cp.shape[1] != 3 or cp.shape[0] == 0:
        raise ValueError("expected shape (m, 3) with m >= 1")
    decisive = np.maximum(cp[:, 0], cp[:, 2])
    return cp[int(np.argmax(decisive))]


def label_order(id2label: dict) -> list[int]:
    """Column permutation from the model's output order to TERNARY_COLUMNS."""
    names = {int(i): str(n).lower() for i, n in id2label.items()}
    perm = [None, None, None]
    for i, n in names.items():
        for key, col in _NLI_TO_OURS.items():
            if n.startswith(key[:7]):  # 'entailm', 'neutral', 'contrad'
                perm[col] = i
    if None in perm:
        raise ValueError(f"cannot map NLI labels {names} to entailment/neutral/contradiction")
    return perm


class NLIVerifier(Verifier):
    def __init__(self, model_id: str = NLI_DEFAULT_ID, batch_size: int | None = None, device: str | None = None):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.model_id = model_id
        self.name = "nli:" + model_id.split("/")[-1]
        self.batch_size = batch_size or int(os.environ.get("NLI_BATCH_SIZE", "8"))
        self.chunk_size = int(os.environ.get("NLI_CHUNK_WORDS", "300"))
        self.overlap = int(os.environ.get("NLI_CHUNK_OVERLAP", "50"))
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self._torch = torch
        self._tok = AutoTokenizer.from_pretrained(model_id)
        self._model = AutoModelForSequenceClassification.from_pretrained(model_id).to(self.device).eval()
        self._perm = label_order(self._model.config.id2label)
        self.revision = getattr(self._model.config, "_commit_hash", None)
        self.n_chunks_total = 0
        self.n_truncated = 0
        self._cache: dict[int, np.ndarray] = {}

    def _score_pairs(self, pairs: list[tuple[str, str]]) -> np.ndarray:
        out = []
        for i in range(0, len(pairs), self.batch_size):
            batch = pairs[i : i + self.batch_size]
            enc = self._tok(
                [p for p, _ in batch], [h for _, h in batch],
                truncation="only_first", max_length=512, padding=True, return_tensors="pt",
            )
            self.n_truncated += int((enc["attention_mask"].sum(1) >= 512).sum())
            enc = {k: v.to(self.device) for k, v in enc.items()}
            with self._torch.no_grad():
                probs = self._torch.softmax(self._model(**enc).logits.float(), dim=-1).cpu().numpy()
            out.append(probs[:, self._perm])
        return np.concatenate(out, axis=0)

    def predict_ternary(self, examples: Sequence[Example]) -> np.ndarray:
        key = id(examples)
        if key in self._cache:
            return self._cache[key]
        pairs, owner = [], []
        for j, e in enumerate(examples):
            for ch in chunk_words(e.document, self.chunk_size, self.overlap):
                pairs.append((ch, e.claim))
                owner.append(j)
        self.n_chunks_total = len(pairs)
        probs = self._score_pairs(pairs)
        owner = np.asarray(owner)
        res = np.stack([aggregate_chunks(probs[owner == j]) for j in range(len(examples))])
        self._cache = {key: res}
        return res

    def predict_proba(self, examples: Sequence[Example]) -> np.ndarray:
        return check_scores(self.predict_ternary(examples)[:, 0], len(examples), self.name)

    def info(self) -> dict:
        return {
            "name": self.name, "model_id": self.model_id, "revision": self.revision,
            "chunk_words": self.chunk_size, "chunk_overlap": self.overlap,
            "n_chunks_total": self.n_chunks_total, "n_truncated_chunks": self.n_truncated,
            "aggregation": "chunk with max(P(entail), P(contra)); its full distribution",
        }
