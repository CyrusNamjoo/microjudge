from pathlib import Path

from microjudge.data.build_domain import build, main, summary
from microjudge.schema import Label, load_examples

TEMPLATE = Path(__file__).parents[1] / "data" / "domain" / "labels_template.csv"


def _docs(tmp_path):
    d = tmp_path / "docs"
    d.mkdir(exist_ok=True)
    (d / "example-doc.txt").write_text("Full-time employees are entitled to 20 days of paid annual leave.", encoding="utf-8")
    return d


def test_template_builds(tmp_path):
    ex, problems = build(TEMPLATE, _docs(tmp_path))
    assert problems == []
    assert [e.label for e in ex] == [Label.SUPPORTED, Label.CONTRADICTED, Label.UNSUPPORTED]
    assert ex[1].meta["error_type"] == "number" and ex[0].source == "domain/example-doc"
    assert "TOTAL" in summary(ex)


def test_detects_problems(tmp_path):
    csv = tmp_path / "bad.csv"
    csv.write_text(
        "doc_id,question,claim,label,error_type\n"
        "example-doc,q,c,maybe,\n"            # bad label
        "missing-doc,q,c,supported,\n"        # no document file
        "example-doc,q,,supported,\n"         # empty claim
        "example-doc,q,c,supported,number\n"  # supported with error_type
        "example-doc,q,c,contradicted,typo\n",  # bad error_type
        encoding="utf-8",
    )
    _, problems = build(csv, _docs(tmp_path))
    assert len(problems) == 5


def test_unsure_excluded_by_default_and_bom_ok(tmp_path):
    csv = tmp_path / "u.csv"
    csv.write_text("﻿doc_id,question,claim,label,flag\nexample-doc,q,c,supported,unsure\nexample-doc,q,c2,supported,\n",
                   encoding="utf-8")
    ex, problems = build(csv, _docs(tmp_path))
    assert problems == [] and len(ex) == 1
    ex2, _ = build(csv, _docs(tmp_path), include_unsure=True)
    assert len(ex2) == 2


def test_main_writes_loadable_jsonl(tmp_path):
    out = tmp_path / "domain.jsonl"
    assert main([str(TEMPLATE), str(_docs(tmp_path)), "--out", str(out)]) == 0
    assert len(load_examples(out)) == 3
