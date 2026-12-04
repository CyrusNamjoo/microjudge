import json

import pytest

from microjudge.data.fetch_sources import clean_text, cut, html_to_text, load_config

pytest.importorskip("bs4")

RAW = """Contents
Leave rules ........ 3

Leave rules
Staff get 20 days. It’s paid.

Other matters
Not part of the excerpt.
"""


def test_cut_uses_occurrence_and_excludes_end():
    out = cut(RAW, "Leave rules", "Other matters", start_occurrence=2)
    assert out.startswith("Leave rules\nStaff get 20 days")
    assert "Other matters" not in out and "Contents" not in out


def test_cut_normalises_quotes_case_and_whitespace():
    out = cut(RAW, "staff  GET 20 days. it's", None)
    assert out.startswith("Staff get 20 days. It’s paid.")  # original text untouched


def test_cut_missing_marker_raises():
    with pytest.raises(ValueError, match="start marker"):
        cut(RAW, "Not there", None)
    with pytest.raises(ValueError, match="end marker"):
        cut(RAW, "Leave rules", "Not there")


def test_html_to_text_keeps_main_drops_nav():
    html = """<html><body><nav>Menu Home</nav><main><h2>Annual leave</h2>
    <p>Employees get <b>4 weeks</b>.</p><ul><li>Item one</li><li>Item two</li></ul></main>
    <footer>Copyright</footer></body></html>"""
    t = html_to_text(html)
    assert "Menu" not in t and "Copyright" not in t
    assert "Annual leave" in t and "Employees get 4 weeks." in t and "Item two" in t


def test_clean_text_collapses_blank_lines():
    assert clean_text("a\n\n\n\nb  c\n") == "a\n\nb c\n"


def test_repo_config_is_valid(tmp_path):
    from pathlib import Path

    cfg = load_config(Path(__file__).parents[1] / "data" / "domain" / "sources.json")
    assert all({"doc_id", "kind", "url"} <= set(c) for c in cfg)
    assert {c["kind"] for c in cfg} <= {"html", "pdf", "docx"}


def test_cut_strips_dangling_heading_at_end():
    raw = "Intro\nRule one applies.\nNext section\nWhat applies next?\nBody."
    assert cut(raw, "Rule one", "What applies next?") == "Rule one applies.\n"


def test_read_text_any_handles_cp1252(tmp_path):
    from microjudge.data.fetch_sources import read_text_any

    p = tmp_path / "a.txt"
    p.write_bytes("Prime Minister’s direction".encode("cp1252"))
    assert read_text_any(p) == "Prime Minister’s direction"


def test_cut_drops_page_artefacts():
    raw = "Start here.\nOFFICIAL\n3 of 6\nMore text.\n1 | Board header\nEnd text.\n5.\n"
    out = cut(raw, "Start here", None, drop_lines=r"^\d+ \| Board")
    assert out == "Start here.\nMore text.\nEnd text.\n"
