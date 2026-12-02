# Labelling guide — domain set v0

Each example: a source `document` (policy excerpt), a `question`, and a `claim`
(an AI answer or one sentence of it). Judge **only against the document**.
Ignore what you know about the world.

| Label | Use when | Example (doc: "Full-time staff get 20 days annual leave.") |
|---|---|---|
| `supported` | Every factual part of the claim is stated or directly implied by the document. Paraphrase is fine. | "Full-time employees receive twenty days of leave a year." |
| `contradicted` | At least one part of the claim conflicts with the document (wrong number, date, condition, negation, entity). | "Full-time staff get 25 days." |
| `unsupported` | Nothing conflicts, but at least one part is not in the document. | "Part-time staff get 10 days." |

Rules
1. If a claim has both a contradicted part and an unsupported part → `contradicted`.
2. Hedged claims ("usually", "may") are judged on their content; a hedge does not rescue a wrong number.
3. Arithmetic the reader can do from the document (e.g. "4 weeks" when the doc says "20 working days" for a 5-day week) counts as supported only if unambiguous; otherwise unsupported.
4. Mark `meta.difficulty` as `easy` / `hard`, and `meta.error_type` for non-supported claims:
   `number`, `date`, `entity`, `condition`, `negation`, `scope`, `other`.
5. Unsure after 60 seconds → put it in `meta.flag: "unsure"` and move on; we review flagged items together.
6. Record `meta.annotator` and keep labelling blind to model scores.

Balance target: roughly equal counts of the three labels; aim for varied error types.

Privacy: use only publicly published documents. Record each document's URL and
licence in `data/domain/SOURCES.md`. Labelled `.jsonl` files stay out of git
until licences are confirmed (see .gitignore).

## Workflow
1. Save each excerpt as `data/domain/docs/<doc_id>.txt` (doc_ids from SOURCES.md).
2. Copy `labels_template.csv` to `labels.csv`, delete the example rows, and add one row per claim
   (Excel is fine; save as "CSV UTF-8").
3. Build and validate:
   `python -m microjudge.data.build_domain data/domain/labels.csv data/domain/docs --out data/domain/domain_v0.jsonl`
   It lists any problems and the label counts per document. Fix problems until it writes the file.
`docs/`, `labels.csv` and the built `.jsonl` stay out of git for now (.gitignore).
