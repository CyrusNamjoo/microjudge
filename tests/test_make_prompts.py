from microjudge.data import make_prompts as mp


def test_build_contains_four_rounds_and_excerpt_only_where_needed(tmp_path, monkeypatch):
    (tmp_path / "q").mkdir(); (tmp_path / "d").mkdir()
    (tmp_path / "q" / "doc.txt").write_text("First question?\n# comment\n\nSecond question?\n", encoding="utf-8")
    (tmp_path / "d" / "doc.txt").write_text("EXCERPT BODY TEXT", encoding="utf-8")
    monkeypatch.setattr(mp, "QUESTIONS_DIR", tmp_path / "q")
    monkeypatch.setattr(mp, "DOCS_DIR", tmp_path / "d")
    out = mp.build("doc")
    assert out.count("----- START") == 4 and out.count("----- END") == 4
    assert out.count("EXCERPT BODY TEXT") == 2  # rounds 1 and 2 only
    assert "1. First question?" in out and "2. Second question?" in out and "comment" not in out
    for g in ("chatgpt-with-excerpt", "chatgpt-forced-answer", "chatgpt-from-memory", "llama3.2-3b-from-memory"):
        assert g in out


def test_repo_question_files_load():
    for d in ("apsc-erl", "fwo-annual-leave", "fwo-termination"):
        assert len(mp.load_questions(d)) >= 18
