"""Core data schema for MicroJudge.

A verification example is a (document, claim) pair, optionally with the user
question that produced the claim. The label says whether the claim is grounded
in the document. Grounded means "supported by the supplied evidence"; it says
nothing about real-world truth.

Label granularity
-----------------
Most public benchmarks are binary (supported / not supported). MicroJudge's
product goal is ternary: it must separate "the source says otherwise"
(CONTRADICTED) from "the source does not say" (UNSUPPORTED). To keep both kinds
of data in one schema:

* ``SUPPORTED``     - the document entails the claim.
* ``UNSUPPORTED``   - the document neither entails nor contradicts the claim.
* ``CONTRADICTED``  - the document contradicts the claim.
* ``NOT_SUPPORTED`` - binary negative from a binary dataset; the subtype
  (unsupported vs contradicted) is unknown.

Binary metrics use all examples. Ternary metrics use only examples whose label
is one of the three fine-grained values.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Iterable, Iterator


class Label(str, Enum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    CONTRADICTED = "contradicted"
    NOT_SUPPORTED = "not_supported"

    @property
    def is_fine_grained(self) -> bool:
        return self is not Label.NOT_SUPPORTED

    @property
    def binary(self) -> int:
        """1 if grounded (supported), else 0."""
        return int(self is Label.SUPPORTED)


TERNARY_LABELS: tuple[Label, ...] = (Label.SUPPORTED, Label.UNSUPPORTED, Label.CONTRADICTED)


@dataclass(frozen=True)
class Example:
    id: str
    document: str
    claim: str
    label: Label
    question: str | None = None
    source: str = "unknown"  # dataset of origin, e.g. "llm-aggrefact/ExpertQA"
    domain: str = "unknown"  # topical domain, e.g. "hr-policy"
    meta: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id:
            raise ValueError("Example.id must be non-empty")
        if not self.document or not self.document.strip():
            raise ValueError(f"Example {self.id}: empty document")
        if not self.claim or not self.claim.strip():
            raise ValueError(f"Example {self.id}: empty claim")
        if not isinstance(self.label, Label):
            object.__setattr__(self, "label", Label(self.label))

    @property
    def binary_label(self) -> int:
        return self.label.binary

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["label"] = self.label.value
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Example":
        known = {"id", "document", "claim", "label", "question", "source", "domain", "meta"}
        unknown = set(d) - known
        if unknown:
            raise ValueError(f"Unknown fields in example {d.get('id')!r}: {sorted(unknown)}")
        return cls(
            id=str(d["id"]),
            document=d["document"],
            claim=d["claim"],
            label=Label(d["label"]),
            question=d.get("question"),
            source=d.get("source", "unknown"),
            domain=d.get("domain", "unknown"),
            meta=d.get("meta") or {},
        )


def write_jsonl(path: str | Path, rows: Iterable[dict[str, Any]]) -> int:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    return n


def read_jsonl(path: str | Path) -> Iterator[dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"{path}:{lineno}: invalid JSON ({e})") from e


def load_examples(path: str | Path) -> list[Example]:
    examples = [Example.from_dict(d) for d in read_jsonl(path)]
    ids = [e.id for e in examples]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path}: duplicate example ids")
    return examples


def save_examples(path: str | Path, examples: Iterable[Example]) -> int:
    return write_jsonl(path, (e.to_dict() for e in examples))


def split_by_document(
    examples: list[Example], dev_fraction: float = 0.5, seed: int = 0
) -> tuple[list[Example], list[Example]]:
    """Split so that no source document appears in both dev and test (prevents leakage
    through shared documents when thresholds/calibration are fitted on dev)."""
    import random

    docs = sorted({e.document for e in examples})
    random.Random(seed).shuffle(docs)
    n_dev = round(len(docs) * dev_fraction)
    dev_docs = set(docs[:n_dev])
    dev = [e for e in examples if e.document in dev_docs]
    test = [e for e in examples if e.document not in dev_docs]
    return dev, test
