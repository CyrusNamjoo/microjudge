"""Loaders that convert public benchmarks into MicroJudge ``Example`` objects.

Field names below come from the datasets' public documentation and have NOT yet
been checked against a live download (the dev sandbox has no Hugging Face
access). The first Kaggle run must confirm them; see PROJECT_STATE.md.

Licences: check each source before redistributing anything. Nothing from these
datasets is committed to the repository; they are downloaded at run time.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from microjudge.schema import Example, Label, read_jsonl

# --------------------------------------------------------------------------- #
# LLM-AggreFact (Tang et al., 2024) - binary, human-annotated, multi-dataset.
# HF id: lytang/LLM-AggreFact ; splits: dev, test
# Expected columns: dataset, doc, claim, label (1 = supported)
# --------------------------------------------------------------------------- #

LLM_AGGREFACT_HF_ID = "lytang/LLM-AggreFact"


def aggrefact_row_to_example(row: dict[str, Any], idx: int, split: str) -> Example:
    missing = {"dataset", "doc", "claim", "label"} - set(row)
    if missing:
        raise KeyError(f"LLM-AggreFact row {idx} missing columns {sorted(missing)}; schema changed?")
    return Example(
        id=f"aggrefact-{split}-{idx}",
        document=row["doc"],
        claim=row["claim"],
        label=Label.SUPPORTED if int(row["label"]) == 1 else Label.NOT_SUPPORTED,
        source=f"llm-aggrefact/{row['dataset']}",
        domain=str(row["dataset"]),
        meta={"split": split, "granularity": "binary"},
    )


def load_llm_aggrefact(split: str = "test", limit: int | None = None) -> list[Example]:
    from datasets import load_dataset  # heavy optional dependency

    try:
        ds = load_dataset(LLM_AGGREFACT_HF_ID, split=split)
    except Exception as e:  # datasets raises DatasetNotFoundError for gated repos
        if "gated" in str(e).lower() or "authenticated" in str(e).lower():
            raise RuntimeError(
                f"{LLM_AGGREFACT_HF_ID} is gated on Hugging Face. Accept its terms at "
                f"https://huggingface.co/datasets/{LLM_AGGREFACT_HF_ID} with your HF account, "
                "then set HF_TOKEN (a read token) in the environment. See notebooks/kaggle_baselines.md."
            ) from e
        raise
    out = []
    for i, row in enumerate(ds):
        if limit is not None and i >= limit:
            break
        out.append(aggrefact_row_to_example(row, i, split))
    return out


# --------------------------------------------------------------------------- #
# RAGTruth (Niu et al., 2024) - span-level annotations on RAG responses.
# Original release: github.com/ParticleMedia/RAGTruth  dataset/response.jsonl
# and dataset/source_info.jsonl.
#
# Response-level ternary label derived from span types:
#   no spans                         -> SUPPORTED
#   any "* Conflict" span            -> CONTRADICTED  (conflict dominates)
#   only "* Baseless Info" spans     -> UNSUPPORTED
# The mapping is a project decision (DECISIONS.md, ADR-003), not part of the
# original dataset, and must be spot-checked by hand before results are trusted.
# --------------------------------------------------------------------------- #

CONFLICT_TYPES = {"evident conflict", "subtle conflict"}
BASELESS_TYPES = {"evident baseless info", "subtle baseless info"}


def ragtruth_label(spans: Iterable[dict[str, Any]]) -> Label:
    types = set()
    for s in spans:
        t = str(s.get("label_type", "")).strip().lower()
        if t not in CONFLICT_TYPES | BASELESS_TYPES:
            raise ValueError(f"Unknown RAGTruth label_type: {s.get('label_type')!r}")
        types.add(t)
    if not types:
        return Label.SUPPORTED
    if types & CONFLICT_TYPES:
        return Label.CONTRADICTED
    return Label.UNSUPPORTED


def _ragtruth_document(source: dict[str, Any]) -> tuple[str, str | None]:
    """Return (document, question) for a RAGTruth source record."""
    info = source.get("source_info")
    task = source.get("task_type", "")
    if isinstance(info, dict) and "passages" in info:
        return str(info["passages"]), info.get("question")
    if isinstance(info, (dict, list)):
        return json.dumps(info, ensure_ascii=False), None  # Data2txt: structured record
    if isinstance(info, str):
        return info, None
    raise ValueError(f"Unrecognised RAGTruth source_info for task {task!r}")


def load_ragtruth(
    response_path: str | Path,
    source_info_path: str | Path,
    split: str | None = "test",
    limit: int | None = None,
) -> list[Example]:
    sources = {str(s["source_id"]): s for s in read_jsonl(source_info_path)}
    out: list[Example] = []
    for r in read_jsonl(response_path):
        if split is not None and r.get("split") != split:
            continue
        src = sources.get(str(r["source_id"]))
        if src is None:
            raise KeyError(f"RAGTruth response {r.get('id')} references unknown source {r['source_id']}")
        document, question = _ragtruth_document(src)
        out.append(
            Example(
                id=f"ragtruth-{r['id']}",
                document=document,
                claim=r["response"],
                question=question,
                label=ragtruth_label(r.get("labels") or []),
                source=f"ragtruth/{src.get('task_type', 'unknown')}",
                domain=str(src.get("task_type", "unknown")),
                meta={"split": r.get("split"), "granularity": "ternary-derived", "model": r.get("model")},
            )
        )
        if limit is not None and len(out) >= limit:
            break
    return out
