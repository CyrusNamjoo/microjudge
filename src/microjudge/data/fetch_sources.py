"""Download domain-set source documents and cut the labelled excerpts.

Step 1 – download full text of every source in data/domain/sources.json:
    python -m microjudge.data.fetch_sources fetch
  -> data/domain/raw/<doc_id>.txt   (full extracted text, git-ignored)

Step 2 – set "start" / "end" markers (short heading strings) for each source in
         sources.json after reading the raw text.

Step 3 – cut excerpts between the markers:
    python -m microjudge.data.fetch_sources cut
  -> data/domain/docs/<doc_id>.txt  (never overwrites an existing file unless --force)

Markers are matched case-insensitively with whitespace and curly quotes normalised.
`start` is included in the excerpt; `end` is excluded. `start_occurrence` (default 1)
skips earlier matches such as a table of contents. Standalone page headers/footers
('OFFICIAL', '3 of 6') are removed; `drop_lines` (regex) removes source-specific ones. Text is not edited in any way
beyond extraction and whitespace clean-up.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
from pathlib import Path

DEFAULT_CONFIG = Path("data/domain/sources.json")
RAW_DIR = Path("data/domain/raw")
DOCS_DIR = Path("data/domain/docs")
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MicroJudge-research/0.1"


# --------------------------------------------------------------------------- #
# Extraction
# --------------------------------------------------------------------------- #

def clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    out, blank = [], 0
    for ln in lines:
        if ln:
            out.append(ln)
            blank = 0
        else:
            blank += 1
            if blank == 1:
                out.append("")
    return "\n".join(out).strip() + "\n"


def html_to_text(html: str) -> str:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "noscript", "form", "aside"]):
        tag.decompose()
    root = soup.find("main") or soup.find("article") or soup.body or soup
    for br in root.find_all("br"):
        br.replace_with("\n")
    blocks = []
    for el in root.find_all(["h1", "h2", "h3", "h4", "h5", "p", "li", "td", "th", "dt", "dd"]):
        if el.find(["p", "li"]):  # avoid duplicating nested blocks
            continue
        txt = el.get_text(" ", strip=True)
        txt = re.sub(r"\s+([.,;:!?)\]])", r"\1", txt)  # inline tags add spaces before punctuation
        txt = re.sub(r"([(\[])\s+", r"\1", txt)
        if txt:
            blocks.append(txt)
    return clean_text("\n\n".join(blocks) if blocks else root.get_text("\n"))


def pdf_to_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return clean_text("\n\n".join((page.extract_text() or "") for page in reader.pages))


def docx_to_text(data: bytes) -> str:
    import docx  # python-docx

    d = docx.Document(io.BytesIO(data))
    return clean_text("\n\n".join(p.text for p in d.paragraphs))


def extract(kind: str, content: bytes) -> str:
    if kind == "html":
        return html_to_text(content.decode("utf-8", errors="replace"))
    if kind == "pdf":
        return pdf_to_text(content)
    if kind == "docx":
        return docx_to_text(content)
    raise ValueError(f"unknown kind {kind!r}")


# --------------------------------------------------------------------------- #
# Cutting
# --------------------------------------------------------------------------- #

def _norm(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", s).lower()


def _find(text: str, marker: str, occurrence: int = 1, start_at: int = 0) -> int:
    """Index in `text` of the n-th normalised match of `marker` at or after start_at; -1 if absent."""
    norm_chars, index_map = [], []
    prev_space = False
    for i, ch in enumerate(text):
        c = _norm(ch) if ch.strip() else " "
        if c == " ":
            if prev_space:
                continue
            prev_space = True
        else:
            prev_space = False
        norm_chars.append(c)
        index_map.append(i)
    norm_text = "".join(norm_chars)
    target = _norm(marker).strip()
    pos, found = 0, 0
    while True:
        j = norm_text.find(target, pos)
        if j < 0:
            return -1
        if index_map[j] >= start_at:
            found += 1
            if found == occurrence:
                return index_map[j]
        pos = j + 1


PAGE_ARTEFACT = re.compile(r"^(OFFICIAL|\d+ of \d+|Page \d+( of \d+)?|[ivx\d]+[.)]?)$", re.IGNORECASE)


def drop_page_artefacts(text: str, extra_pattern: str | None = None) -> str:
    """Remove standalone page headers/footers (e.g. 'OFFICIAL', '3 of 6', lone list numbers) left by PDF extraction."""
    extra = re.compile(extra_pattern) if extra_pattern else None
    keep = []
    for ln in text.split("\n"):
        s = ln.strip()
        if s and (PAGE_ARTEFACT.match(s) or (extra and extra.search(s))):
            continue
        keep.append(ln)
    return "\n".join(keep)


def cut(text: str, start: str | None, end: str | None, start_occurrence: int = 1,
        drop_lines: str | None = None) -> str:
    s = 0
    if start:
        s = _find(text, start, start_occurrence)
        if s < 0:
            raise ValueError(f"start marker not found: {start!r}")
    e = len(text)
    if end:
        e = _find(text, end, 1, start_at=s + 1)
        if e < 0:
            raise ValueError(f"end marker not found after start: {end!r}")
    return clean_text(_strip_trailing_headings(drop_page_artefacts(text[s:e], drop_lines)))


def _strip_trailing_headings(text: str) -> str:
    """Drop short heading-like lines left dangling at the end of an excerpt (no body text follows them)."""
    lines = text.rstrip().split("\n")
    while lines:
        last = lines[-1].strip()
        if not last:
            lines.pop()
            continue
        if len(last.split()) <= 8 and not last.endswith((".", ":", ";", "?", "!", ")")):
            lines.pop()
            continue
        break
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def read_text_any(path: Path) -> str:
    """Read UTF-8, falling back to Windows-1252 (files saved by hand on Windows are often ANSI)."""
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def load_config(path: Path) -> list[dict]:
    cfg = json.loads(path.read_text(encoding="utf-8"))
    ids = [c["doc_id"] for c in cfg]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate doc_id in config")
    return cfg


def cmd_fetch(cfg: list[dict], only: set[str] | None) -> int:
    import requests

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    failed = 0
    for c in cfg:
        if only and c["doc_id"] not in only:
            continue
        if c.get("excluded"):
            print(f"SKIP  {c['doc_id']:22s} excluded ({c.get('note', '')})")
            continue
        try:
            r = requests.get(c["url"], headers={"User-Agent": USER_AGENT}, timeout=60)
            r.raise_for_status()
            text = extract(c["kind"], r.content)
            (RAW_DIR / f"{c['doc_id']}.txt").write_text(text, encoding="utf-8")
            print(f"OK    {c['doc_id']:22s} {len(text.split()):6d} words")
        except Exception as ex:  # report and continue with the rest
            failed += 1
            print(f"FAIL  {c['doc_id']:22s} {type(ex).__name__}: {ex}")
    return 1 if failed else 0


def cmd_cut(cfg: list[dict], only: set[str] | None, force: bool) -> int:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    failed = 0
    for c in cfg:
        if only and c["doc_id"] not in only:
            continue
        raw = RAW_DIR / f"{c['doc_id']}.txt"
        out = DOCS_DIR / f"{c['doc_id']}.txt"
        if not raw.exists():
            print(f"SKIP  {c['doc_id']:22s} no raw text (run fetch first)")
            continue
        if not (c.get("start") or c.get("end")):
            print(f"SKIP  {c['doc_id']:22s} no markers set yet")
            continue
        if out.exists() and not force:
            print(f"KEEP  {c['doc_id']:22s} {out} exists (use --force to overwrite)")
            continue
        try:
            excerpt = cut(read_text_any(raw), c.get("start"), c.get("end"), c.get("start_occurrence", 1),
                          c.get("drop_lines"))
            out.write_text(excerpt, encoding="utf-8")
            n = len(excerpt.split())
            note = "" if 250 <= n <= 1100 else "  <-- outside 250-1100 words, adjust markers"
            print(f"OK    {c['doc_id']:22s} {n:6d} words{note}")
        except ValueError as ex:
            failed += 1
            print(f"FAIL  {c['doc_id']:22s} {ex}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "cut"])
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    ap.add_argument("--only", nargs="*", help="doc_ids to process")
    ap.add_argument("--force", action="store_true", help="overwrite existing excerpts (cut)")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    only = set(a.only) if a.only else None
    return cmd_fetch(cfg, only) if a.cmd == "fetch" else cmd_cut(cfg, only, a.force)


if __name__ == "__main__":
    sys.exit(main())
