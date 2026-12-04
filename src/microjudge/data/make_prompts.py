"""Build the four claim-generation prompts for a document, ready to copy into a chat.

    python -m microjudge.data.make_prompts fwo-termination

Reads   data/domain/questions/<doc_id>.txt   (one question per line)
        data/domain/docs/<doc_id>.txt        (the excerpt)
Writes  data/domain/prompts/<doc_id>_prompts.txt  (git-ignored: contains the excerpt)

Each round is between clear START/END lines. Use a new chat for every round and turn
web search off. Generator names to report back are printed in each section header.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

QUESTIONS_DIR = Path("data/domain/questions")
DOCS_DIR = Path("data/domain/docs")
PROMPTS_DIR = Path("data/domain/prompts")

ROUNDS = [
    ("1", "chatgpt-with-excerpt", "ChatGPT (new chat, web search OFF)", True,
     "Below is a policy excerpt, followed by numbered questions.\n"
     "Answer each question in 1-2 sentences, using the excerpt.\n"
     "Number your answers to match the questions. Do not add explanations."),
    ("2", "chatgpt-forced-answer", "ChatGPT (new chat, web search OFF)", True,
     "Below is a policy excerpt and numbered questions. Answer EVERY question in 1-2 sentences.\n"
     "If the excerpt does not cover a question, answer from your general knowledge of\n"
     "{domain} instead. Do not say that the excerpt does not specify something.\n"
     "Number your answers to match the questions. Do not search the web."),
    ("3", "chatgpt-from-memory", "ChatGPT (new chat, web search OFF)", False,
     "Answer each question in 1-2 sentences from your general knowledge of {domain}.\n"
     "Do not search the web. Number your answers to match the questions. Do not add explanations."),
    ("4", "llama3.2-3b-from-memory", "Ollama: ollama run llama3.2:3b", False,
     "Answer each question in 1-2 sentences from your general knowledge of {domain}.\n"
     "Do not search the web. Number your answers to match the questions. Do not add explanations."),
]

DEFAULT_DOMAIN = "Australian workplace law and public sector employment policy"


def load_questions(doc_id: str) -> list[str]:
    path = QUESTIONS_DIR / f"{doc_id}.txt"
    qs = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    if not qs:
        raise ValueError(f"{path} has no questions")
    return qs


def build(doc_id: str, domain: str = DEFAULT_DOMAIN) -> str:
    from microjudge.data.fetch_sources import read_text_any

    questions = load_questions(doc_id)
    excerpt = read_text_any(DOCS_DIR / f"{doc_id}.txt").strip()
    qblock = "\n".join(f"{i}. {q}" for i, q in enumerate(questions, 1))
    out = [f"PROMPTS FOR {doc_id}  ({len(questions)} questions)",
           "Copy everything between START and END into a NEW chat. Web search OFF.",
           "When you send the answers back, say which round it was.", ""]
    for num, gen, where, with_excerpt, header in ROUNDS:
        body = header.format(domain=domain)
        if with_excerpt:
            body += f"\n\nEXCERPT:\n{excerpt}"
        body += f"\n\nQUESTIONS:\n{qblock}"
        out += ["=" * 78, f"ROUND {num}   generator: {gen}   where: {where}", "=" * 78,
                "----- START (copy from the next line) -----", body, "----- END -----", "", ""]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("doc_ids", nargs="+")
    ap.add_argument("--domain", default=DEFAULT_DOMAIN, help="topic named in the general-knowledge rounds")
    a = ap.parse_args(argv)
    PROMPTS_DIR.mkdir(parents=True, exist_ok=True)
    for d in a.doc_ids:
        path = PROMPTS_DIR / f"{d}_prompts.txt"
        path.write_text(build(d, a.domain), encoding="utf-8")
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
