# Domain set v0 — source documents

Publicly published Australian public-sector workplace policies. Licences were checked
on 2026-12-02 from each publisher's copyright page (links below). Re-check before
redistributing any text. Excerpts are saved locally as `data/domain/docs/<doc_id>.txt`
(git-ignored for now). The .txt files contain only the excerpt text, no attribution lines, because
verifiers read the whole file as evidence. Attribution and the change made ("excerpted, text
unchanged") live in this file; anyone redistributing the excerpts must carry this table with them.

## Licences
| Publisher | Licence | Copyright page | Attribution |
|---|---|---|---|
| Australian Public Service Commission (APSC) | CC BY 4.0 (except logo, Coat of Arms, trade marks) | https://www.apsc.gov.au/copyright | © Commonwealth of Australia (APSC) |
| Department of Finance | CC BY 4.0 (finance.gov.au; assumed to cover maps.finance.gov.au — unverified) | https://www.finance.gov.au/about-us/copyright | © Commonwealth of Australia, Department of Finance |
| Fair Work Ombudsman | **CC BY-NC 4.0** (non-commercial only) | https://www.fairwork.gov.au/website-information/copyright | © Fair Work Ombudsman www.fairwork.gov.au |
| Victorian Government (vic.gov.au) | CC BY 4.0 (except branding, third-party content) | https://www.vic.gov.au/copyright | © State of Victoria |
| Victorian Public Sector Commission | CC BY 4.0 AU | https://www.vpsc.vic.gov.au/copyright | © Victorian Public Sector Commission, CC BY 4.0 |
| Federal Register of Legislation | CC BY 4.0 (except Coat of Arms) | https://legislation.gov.au/terms-of-use | Federal Register of Legislation |

Excluded for now: ACT CMTEDD "Personal Leave Guidelines" (licence on cmtedd.act.gov.au not
confirmed); FOI-released agency policies (public, but licence unclear).

## Documents
Pick a 300–800 word excerpt from each, preferring passages with numbers, conditions and
exceptions. Record the excerpt's section heading in the "Excerpt" column when you save it.

| doc_id | Title | Publisher | Topic | URL | Excerpt (fill in) |
|---|---|---|---|---|---|
| apsc-erl | Guidance for Agency Heads: Paid emergency response leave for APS employees | APSC | leave | https://www.apsc.gov.au/sites/default/files/2020-12/guidance_-_paid_emergency_response_leave_for_aps_employees.pdf | paras 9–28 (Eligible emergency service activities → Refusing a request), text unchanged, 794 words |
| leg-erl-direction | Prime Minister's direction under s21(1) — paid emergency response leave (2019) | Fed. Register of Legislation | leave | https://www.legislation.gov.au/F2019L01713/asmade/2019-12-24/text/original/word | |
| apsc-disaster | Circular 2025/08: Leave and working arrangements during a natural disaster or emergency | APSC | leave / flexible work | https://www.apsc.gov.au/resources/circulars-guidance-and-advice/circular-202508-leave-and-working-arrangements-during-natural-disaster-or-emergency | |
| apsc-flex-principles | Secretaries Board: Principles of flexible work in the APS | APSC | flexible work | https://www.apsc.gov.au/sites/default/files/2023-04/Secretaries%20Board%20Principles%20of%20Flexible%20Work%20in%20the%20APS.pdf | |
| apsc-gifts | Circular 2026/03: APS Gifts and Benefits Guidance Review (and linked guidance) | APSC | conduct | https://www.apsc.gov.au/index.php/resources/circulars-and-guidance | |
| apsc-probation | Circular 2022/3: Probation | APSC | employment | https://apsc.gov.au/resources?page=15 | |
| fin-leave | Leave and public holidays Guideline (November 2023) | Dept of Finance | leave | https://maps.finance.gov.au/sites/default/files/2023-11/Leave%20and%20public%20holidays%20Guideline_November-2023.pdf | |
| fwo-annual-leave | Annual leave fact sheet | Fair Work Ombudsman | leave | https://www.fairwork.gov.au/tools-and-resources/fact-sheets/minimum-workplace-entitlements/annual-leave | |
| fwo-carers-leave | Personal/carer's leave fact sheet (find on the fact sheets index) | Fair Work Ombudsman | leave | https://www.fairwork.gov.au/how-we-will-help/templates-and-guides/fact-sheets | |
| fwo-termination | Notice of termination and redundancy pay fact sheet (find on the fact sheets index) | Fair Work Ombudsman | ending employment | https://www.fairwork.gov.au/how-we-will-help/templates-and-guides/fact-sheets | |
| vic-flex-policy | VPS Flexible work policy | Victorian Government | flexible work | https://www.vic.gov.au/vps-flexible-work-policy-0 | |
| vic-wfh | Working From Home — supplementary guidance (VPS Agreement cl. 22) | Victorian Government | flexible work | https://www.vic.gov.au/sites/default/files/2022-06/Working%20From%20Home.pdf | |
| vic-flex-specific | Flexible Working Arrangements — Specific Circumstances | Victorian Government | flexible work | https://vic.gov.au/sites/default/files/2023-04/Flexible-Working-Arrangements-Specific-Circumstances.pdf | |

Notes
- `apsc-erl` and `leg-erl-direction` cover the same entitlement from two sources; useful for
  checking that verifiers judge against the *given* document, not general knowledge.
- Fair Work material is CC BY-NC: fine for this non-commercial portfolio project; do not use
  it in anything commercial.
- Several Fair Work and APSC entries are index pages: open them and pick the named document.

## Question seeds
Ask each question to a free AI assistant **with the excerpt pasted in**, save the answer as
the `claim`, then label it blind (LABELLING_GUIDE.md). Mix question types so the set contains
all three labels:
- **Answerable** – the excerpt states it (expect *supported*, sometimes *contradicted* if the AI slips).
- **Detail traps** – numbers, dates, durations, thresholds, who approves what (best source of *contradicted*).
- **Out-of-scope** – plausible but not covered by the excerpt, e.g. a different employee group,
  a different state, an edge case (best source of *unsupported*).

Generic templates (adapt per document):
1. How many days/weeks of <leave type> does an employee get, and how is it accrued?
2. Who must approve <request>, and within what time frame?
3. What are the conditions or eligibility requirements for <entitlement>?
4. What happens if <exception> occurs (e.g. public holiday during leave, sickness during leave)?
5. Does this apply to casual / part-time / non-ongoing / executive employees? *(often out of scope)*
6. Can <entitlement> be cashed out, carried over, or taken in advance? What limits apply?
7. What evidence or documentation is required?
8. Is <related but different entitlement> covered here? *(out of scope by design)*
9. What is the maximum / minimum <amount> and when does it reset?
10. How does this interact with <other policy or law> mentioned in the document?

Claim-generation rounds (record the round in the `generator` column):
- `chatgpt-with-excerpt` – excerpt + questions, plain "answer from the excerpt" prompt. Mostly supported
  answers and some non-answers (drop those, LABELLING_GUIDE rule 7).
- `chatgpt-forced-answer` – excerpt + questions, but the AI must answer every question and fall back to
  general knowledge when the excerpt is silent. Mimics a RAG system that fills gaps; good source of
  *unsupported* and *contradicted*.
- `chatgpt-from-memory` – questions only, no excerpt; label the answers against the excerpt.
  Good source of *contradicted* (numbers, conditions).
- `<model>-from-memory` – the same from-memory round with a smaller / older model (e.g. a free small model),
  which makes more detail errors. Added after apsc-erl produced only 2 contradictions out of 29.
Never write or edit claims yourself to reach a label: the set must contain only model-produced claims.
