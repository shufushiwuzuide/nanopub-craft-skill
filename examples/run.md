# Run commands and outputs (EXAMPLE OUTPUTS)

`sample-paper.md` is a **synthetic fixture written only to demonstrate the
interface** — it is NOT a real paper. `sample-nanopubs.json` is the
corresponding example nanopublication set. Both are examples, not official
case results.

Environment: Python 3.x, stdlib only (no pdftotext needed for the `.md` input).

## Commands

```
python scripts/parse_paper.py --input examples/sample-paper.md --out work/paper_index.json
python scripts/nanopub_verify.py --nanopubs examples/sample-nanopubs.json \
    --index work/paper_index.json --vocab references/relation-vocab.json \
    --out work/verification_report.json
python scripts/smoke_test.py
```

## parse_paper stdout

```json
{"status": "ok", "backend": "text", "pages": 1, "sections": 7, "captions": 0}
```

## nanopub_verify stdout

```json
{"status": "pass", "n_nanopubs": 6, "n_quote_found": 6, "n_missing_quote": 0,
 "n_field_errors": 0, "n_duplicate_ids": 0, "n_relation_warnings": 0,
 "n_section_mismatch": 0, "coverage": 1.0}
```

All 6 quotes appear verbatim in the paper; all required fields present; all
ids unique; all relations in the vocabulary (one is an explicitly `custom`
generalisation-scope relation, which is allowed). Tamper detection: changing
`reaching 72.4%` to `reaching 73.4%` makes `nanopub_verify.py` report
`n_missing_quote: 1` and exit 1.

## Sample read-back check (from the verification report)

```json
{
  "index": 0,
  "id": "np-0001",
  "quote_found": true,
  "quote_exact": true,
  "actual_pages": [1]
}
```
