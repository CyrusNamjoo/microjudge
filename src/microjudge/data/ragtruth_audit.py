"""Blind hand-check of the RAGTruth -> ternary label mapping (spike task 3, RQ-001).

Step 1 - sample (writes a readable sheet and a blank label file; our labels are hidden):
    python -m microjudge.data.ragtruth_audit sample RESPONSE.jsonl SOURCE_INFO.jsonl --n 30 --out audit/

Step 2 - label: read audit/ragtruth_audit.md and fill `your_label` in audit/ragtruth_audit_labels.csv
         with supported / unsupported / contradicted (LABELLING_GUIDE.md rules).

Step 3 - score (compares with the mapping; prints agreement and a confusion table):
    python -m microjudge.data.ragtruth_audit score RESPONSE.jsonl SOURCE_INFO.jsonl audit/ragtruth_audit_labels.csv

The sample is stratified: equal numbers of examples the mapping calls supported,
unsupported and contradicted, so all three are checked. Seeded for reproducibility.
"""

from __future__ import annotations

import argparse
import csv
import random
from collections import Counter
from pathlib import Path

from microjudge.data.loaders import load_ragtruth
from microjudge.schema import TERNARY_LABELS

DOC_CHARS = 6000  # keep the sheet readable; longer documents are cut with a marker


def sample(response: Path, source_info: Path, n: int, out_dir: Path, seed: int = 0, split: str = "test") -> int:
    ex = load_ragtruth(response, source_info, split=split)
    by_label: dict[str, list] = {lab.value: [] for lab in TERNARY_LABELS}
    for e in ex:
        by_label[e.label.value].append(e)
    rng = random.Random(seed)
    per = n // 3
    picked = []
    for lab in by_label:
        picked += rng.sample(by_label[lab], min(per, len(by_label[lab])))
    rng.shuffle(picked)

    out_dir.mkdir(parents=True, exist_ok=True)
    lines = ["# RAGTruth audit (blind)", "",
             "Judge each RESPONSE only against its DOCUMENT. Labels: supported / unsupported / contradicted.",
             "Write your label in ragtruth_audit_labels.csv. Do not look up the original annotations.", ""]
    for k, e in enumerate(picked, 1):
        doc = e.document if len(e.document) <= DOC_CHARS else e.document[:DOC_CHARS] + "\n[... document cut for length ...]"
        lines += [f"## {k}. {e.id}  ({e.source})", ""]
        if e.question:
            lines += [f"**Question:** {e.question}", ""]
        lines += ["**DOCUMENT**", "", "```", doc, "```", "", "**RESPONSE**", "", "> " + e.claim.replace("\n", "\n> "), ""]
    (out_dir / "ragtruth_audit.md").write_text("\n".join(lines), encoding="utf-8")
    with (out_dir / "ragtruth_audit_labels.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item", "id", "your_label", "notes"])
        for k, e in enumerate(picked, 1):
            w.writerow([k, e.id, "", ""])
    return len(picked)


def score(response: Path, source_info: Path, labels_csv: Path, split: str = "test") -> dict:
    mapped = {e.id: e.label.value for e in load_ragtruth(response, source_info, split=split)}
    allowed = {lab.value for lab in TERNARY_LABELS}
    pairs = []
    with labels_csv.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            yours = (r.get("your_label") or "").strip().lower()
            if not yours:
                continue
            if yours not in allowed:
                raise ValueError(f"item {r.get('item')}: label {yours!r} not in {sorted(allowed)}")
            pairs.append((mapped[r["id"]], yours))
    if not pairs:
        raise ValueError("No labels filled in")
    agree = sum(a == b for a, b in pairs)
    conf = Counter(pairs)
    return {"n": len(pairs), "agreement": agree / len(pairs), "confusion": conf,
            "binary_agreement": sum((a == "supported") == (b == "supported") for a, b in pairs) / len(pairs)}


def _print_score(res: dict) -> None:
    labs = [lab.value for lab in TERNARY_LABELS]
    print(f"n={res['n']}  ternary agreement {res['agreement']:.0%}  binary (supported vs not) agreement {res['binary_agreement']:.0%}")
    header = "mapping \\ yours"
    print(f"{header:18s}" + "".join(f"{lab:>14s}" for lab in labs))
    for a in labs:
        print(f"{a:18s}" + "".join(f"{res['confusion'].get((a, b), 0):14d}" for b in labs))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample")
    s.add_argument("response", type=Path)
    s.add_argument("source_info", type=Path)
    s.add_argument("--n", type=int, default=30)
    s.add_argument("--out", type=Path, default=Path("audit"))
    s.add_argument("--seed", type=int, default=0)
    c = sub.add_parser("score")
    c.add_argument("response", type=Path)
    c.add_argument("source_info", type=Path)
    c.add_argument("labels_csv", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "sample":
        k = sample(a.response, a.source_info, a.n, a.out, a.seed)
        print(f"Wrote {k} items to {a.out}/ragtruth_audit.md and {a.out}/ragtruth_audit_labels.csv")
    else:
        _print_score(score(a.response, a.source_info, a.labels_csv))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
