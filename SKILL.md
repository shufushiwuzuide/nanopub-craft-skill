---
name: nanopub-craft
description: Extract atomic, source-anchored nanopublications (single-checkable scientific assertions) from a research paper. Splits conclusions into subject-relation-object assertions with conditions, binds each to a minimal verbatim evidence quote with section/page location, records full provenance (paper/authors/year/version/DOI), and validates the output so every quote reads back against the parsed paper and every relation comes from a controlled vocabulary. Use when a task asks to decompose a paper's claims into assertions, build nanopublications, bind evidence to claims, or export machine-readable structured knowledge from a scientific document.
---

# Nanopublication craft: atomic, evidence-bound, traceable assertions

Turn a paper's conclusions into nanopublications — one atomic, independently
checkable assertion each, bound to its minimal evidence and full provenance.
The failure this skill prevents: a whole paragraph stuffed into one "assertion"
field, with no way to check which sentence supports which claim.

Pipeline: `parse_paper.py` compiles the paper into a section-aligned index; the
agent writes the nanopublications following `references/nanopub-schema.md`;
`nanopub_verify.py` reads every quote and field back. Four goals, mechanically:
拆得细 (atomic), 对得上 (evidence-aligned), 追得回 (traceable), 读得懂
(machine-readable).

## Step 0 — Read input, write the floor result

Read `/input/case.json` and `task.md` completely. Identify the paper file(s),
the requested assertion/evidence scope, and the `output_contract` fields. Read
actual files — never assume content from names.

Write the contract-shaped floor deliverable immediately (survives a later
failure); it mirrors `output_contract` dict/list/absent with every field
explicit-null + reason:

```bash
python /skills/weekly-skill/scripts/init_result.py \
  --case /input/case.json --work /app/work --output /app/output
```

## Step 1 — Parse the paper

```bash
python /skills/weekly-skill/scripts/parse_paper.py \
  --input <paper.pdf|md|txt> --out /app/work/paper_index.json
```

On `warning`/`error` follow `references/reading-playbook.md` before proceeding —
never extract assertions from text you have not actually read.

## Step 2 — Write the nanopublications (agent judgement)

Read `references/nanopub-schema.md` and `references/relation-vocab.json`, then
read the paper. Write `/app/work/nanopubs.json` with a `nanopublications` array:

- `assertion` — subject / relation (from the vocabulary) / object / conditions /
  one-sentence `claim_text`;
- `evidence` — a minimal **verbatim `quote`** + section/page/paragraph +
  `directness` (`direct` vs `inferred`);
- `provenance` — paper title / authors / year / venue / doi / version / sha256;
- `metadata` — `confidence` (`stated`/`inferred`/`low`) + `confidence_basis`.

Split compound sentences into several nanopublications. Do not mark an inferred
claim as `direct`. Write a first honest version early.

## Step 3 — Verify by read-back

```bash
python /skills/weekly-skill/scripts/nanopub_verify.py \
  --nanopubs /app/work/nanopubs.json --index /app/work/paper_index.json \
  --vocab /skills/weekly-skill/references/relation-vocab.json \
  --out /app/work/verification_report.json
```

Every `evidence.quote` must appear in the paper; required fields must be
present; ids must be unique. Missing quote / missing field / duplicate id are
hard failures. A relation outside the vocabulary (other than `custom`) is a
warning.

## Step 4 — Fix failures and re-verify

For each failure: copy the paper's words verbatim (or drop the claim), fill the
missing field from the source, or merge/rename duplicate ids. Re-run Step 3
until `status: pass`. Record `not reported` / `cannot judge` / `conflicting`
cases in `uncertainty` with both locations.

## Step 5 — Export reusable formats

Write `/app/output/nanopubs.json` (the machine-readable result) and, when the
case wants human review, `/app/output/nanopubs.md` (one assertion per line with
its `> quote (section, p.N)`). The JSON is the downstream-consumable artifact.

## Step 6 — Fill result.json (deliver early, improve in place)

Fill the Step 0 scaffold: keep every `output_contract` field AT TOP LEVEL, set
`case_id`. Canonical value shapes:

```json
{
  "case_id": "<from case.json>",
  "nanopublications": {"path": "output/nanopubs.json", "count": 6,
    "schema": "references/nanopub-schema.md"},
  "evidence_map": {"path": "output/nanopubs.json",
    "description": "each assertion -> verbatim quote + section/page anchor"},
  "provenance": {"paper_title": "...", "authors": "...", "year": ...,
    "source_file": "<paper.pdf>", "sha256": "..."},
  "exported_files": [{"path": "output/nanopubs.json", "format": "json"}],
  "verification_report": {"path": "work/verification_report.json",
    "passed": true, "n_nanopubs": 6, "n_missing_quote": 0, "coverage": 1.0},
  "sources": [{"file": "<paper.pdf>", "pages": 12}],
  "uncertainty": ["relation 'custom' used for np-5; see confidence_basis"],
  "change_records": [{"change": "split np-2 into two assertions", "reason": "compound sentence", "step": "2->3 rerun"}],
  "run_status": "complete | partial",
  "partial_limits": null
}
```

## Step 7 — Final check

Re-read result.json against `output_contract`; then validate the contract
mechanically:

```bash
python /skills/weekly-skill/scripts/check_result.py \
  --case /input/case.json --result /app/output/result.json
```

## Reference files

- /skills/weekly-skill/references/nanopub-schema.md — field contract + rules
- /skills/weekly-skill/references/relation-vocab.json — controlled relation types
- /skills/weekly-skill/references/reading-playbook.md — failure/exception matrix
- /skills/weekly-skill/examples/ — worked example (input, nanopubs, report)

## Dependencies

Python 3 stdlib only for parse/verify (pdftotext preferred, pdfplumber/pypdf
fallback). No network access needed. OCR via `ocr-tool` for scanned pages.
