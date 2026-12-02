"""Build the domain evaluation set from a labelling spreadsheet.

    python -m microjudge.data.build_domain data/domain/labels.csv data/domain/docs \
        --out data/domain/domain_v0.jsonl

Inputs
  labels.csv   one row per claim. Required columns:
                 doc_id, question, claim, label
               Optional columns:
                 id, error_type, difficulty, flag, annotator, generator, notes
               `label` is one of: supported, unsupported, contradicted.
               Save from Excel as "CSV UTF-8".
  docs/        one text file per document: <doc_id>.txt (the excerpt you labelled against).

Checks: unknown labels, missing documents, empty cells, duplicate ids, and
error_type values. Prints label counts per document and overall. Rows flagged
"unsure" are excluded by default (use --include-unsure to keep them).
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

from microjudge.schema import TERNARY_LABELS, Example, Label, save_examples

REQUIRED = ("doc_id", "question", "claim", "label")
ERROR_TYPES = {"", "number", "date", "entity", "condition", "negation", "scope", "other"}


def build(labels_csv: Path, docs_dir: Path, include_unsure: bool = False) -> tuple[list[Example], list[str]]:
    with labels_csv.open(encoding="utf-8-sig", newline="") as f:  # utf-8-sig strips Excel's BOM
        reader = csv.DictReader(f)
        cols = {c.strip().lower() for c in (reader.fieldnames or [])}
        missing = [c for c in REQUIRED if c not in cols]
        if missing:
            raise ValueError(f"{labels_csv}: missing required columns {missing}")
        rows = [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in reader]

    problems: list[str] = []
    docs: dict[str, str] = {}
    examples: list[Example] = []
    seen: set[str] = set()
    allowed = {lab.value for lab in TERNARY_LABELS}

    for n, r in enumerate(rows, start=2):  # row 1 is the header
        if not any(r.values()):
            continue
        where = f"row {n}"
        if r.get("flag", "").lower() == "unsure" and not include_unsure:
            continue
        empty = [c for c in REQUIRED if not r.get(c)]
        if empty:
            problems.append(f"{where}: empty {empty}")
            continue
        label = r["label"].lower()
        if label not in allowed:
            problems.append(f"{where}: label {r['label']!r} not in {sorted(allowed)}")
            continue
        et = r.get("error_type", "").lower()
        if et not in ERROR_TYPES:
            problems.append(f"{where}: error_type {et!r} not in {sorted(ERROR_TYPES - {''})}")
        if label == "supported" and et:
            problems.append(f"{where}: supported claim should not have an error_type")
        doc_id = r["doc_id"]
        if doc_id not in docs:
            path = docs_dir / f"{doc_id}.txt"
            if not path.exists():
                problems.append(f"{where}: document file {path} not found")
                continue
            docs[doc_id] = path.read_text(encoding="utf-8").strip()
        ex_id = r.get("id") or f"{doc_id}-{n:04d}"
        if ex_id in seen:
            problems.append(f"{where}: duplicate id {ex_id}")
            continue
        seen.add(ex_id)
        meta = {k: r[k] for k in ("error_type", "difficulty", "flag", "annotator", "generator", "notes") if r.get(k)}
        meta["doc_id"] = doc_id
        examples.append(
            Example(id=ex_id, document=docs[doc_id], claim=r["claim"], question=r["question"],
                    label=Label(label), source=f"domain/{doc_id}", domain="au-public-sector-policy", meta=meta)
        )
    return examples, problems


def summary(examples: list[Example]) -> str:
    total = Counter(e.label.value for e in examples)
    by_doc: dict[str, Counter] = {}
    for e in examples:
        by_doc.setdefault(e.meta["doc_id"], Counter())[e.label.value] += 1
    lines = [f"{'doc_id':28s} supported unsupported contradicted"]
    for d in sorted(by_doc):
        c = by_doc[d]
        lines.append(f"{d:28s} {c['supported']:9d} {c['unsupported']:11d} {c['contradicted']:12d}")
    lines.append(f"{'TOTAL':28s} {total['supported']:9d} {total['unsupported']:11d} {total['contradicted']:12d}"
                 f"   (n={len(examples)}, documents={len(by_doc)})")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("labels_csv", type=Path)
    ap.add_argument("docs_dir", type=Path)
    ap.add_argument("--out", type=Path, default=Path("data/domain/domain_v0.jsonl"))
    ap.add_argument("--include-unsure", action="store_true")
    a = ap.parse_args(argv)
    examples, problems = build(a.labels_csv, a.docs_dir, a.include_unsure)
    for p in problems:
        print("PROBLEM:", p)
    print(summary(examples) if examples else "No valid examples.")
    if problems:
        print(f"\n{len(problems)} problem(s); fix them and rerun. Nothing written.")
        return 1
    save_examples(a.out, examples)
    print(f"\nWrote {len(examples)} examples to {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
