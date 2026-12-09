# Nanopublication Craft — atomic, evidence-bound, traceable assertions

A Skill for the Playground task **阅读14｜微型出版物（Nanopublication）**. It
decomposes a paper's conclusions into nanopublications — one atomic,
independently checkable assertion each — bound to its minimal verbatim evidence
and full provenance, and validates that every quote reads back against the
parsed paper.

The failure it prevents: a whole paragraph stuffed into one "assertion" field,
with no way to check which sentence supports which claim.

## The four goals, mechanically

- **拆得细 (atomic)**: one `claim_text` + one `relation` per nanopublication;
  compound sentences are split.
- **对得上 (evidence-aligned)**: each assertion carries a minimal verbatim
  `quote`; `directness` separates `direct` quotes from `inferred` claims.
- **追得回 (traceable)**: `provenance` (paper/authors/year/version/DOI) +
  `evidence` location + unique `id` form the full chain.
- **读得懂 (machine-readable)**: fixed field names, `relation` from a
  controlled vocabulary, valid JSON, unique ids.

## Layout

```
SKILL.md                       # agent-facing workflow (start here)
SUBMISSION.md                  # 好任务 / 好作品 / 好效果 (required by the task)
README.md                      # this file
references/
  nanopub-schema.md            # nanopublication field contract + rules
  relation-vocab.json          # controlled relation types (~30 ids, 7 groups)
  reading-playbook.md          # failure/exception matrix
scripts/
  parse_paper.py               # paper -> section-aligned, page-annotated index
  nanopub_verify.py            # read-back verification (quotes, fields, ids, relations)
  init_result.py               # contract-shaped result.json scaffold
  check_result.py              # result.json vs output_contract validation
  smoke_test.py                # end-to-end self-check
examples/
  sample-paper.md              # synthetic fixture (clearly marked, NOT a real paper)
  sample-nanopubs.json         # example nanopublications (marked as example)
  run.md                       # commands + example outputs
GITHUB_URL.txt
```

## Requirements

- Python 3 stdlib only for parse/verify; `pdftotext` preferred for PDFs
  (`pdfplumber` / `pypdf` fallback). No network access at runtime.
- Scanned PDFs are flagged for OCR — see `references/reading-playbook.md`.

## Quick start

```
python scripts/parse_paper.py --input paper.pdf --out work/paper_index.json
python scripts/nanopub_verify.py --nanopubs nanopubs.json \
    --index work/paper_index.json --vocab references/relation-vocab.json \
    --out work/verification_report.json
python scripts/smoke_test.py
```

## Method

Compile, then read back: `parse_paper.py` is the deterministic compiler
(paper → section-aligned index); the agent writes the nanopublications
following `nanopub-schema.md`; `nanopub_verify.py` is the independent reader.
The agent's judgement is exercised at the extraction step; anchor and field
validation is fully automatic. A quote not in the paper is a hard failure, not
a warning.

## Limitations

- Section auto-detection is best-effort; section/page are soft checks, while
  the quote is the hard check.
- Relation vocabulary is extensible; `custom` is allowed but requires an
  explanation in `confidence_basis`.
- This skill records what the paper states; it does not judge statistical
  validity or perform causal inference beyond what the paper claims.

## Maintenance

Run `python scripts/smoke_test.py` after any change. The example
(`sample-paper.md`) is a synthetic fixture, clearly marked as not a real paper.
