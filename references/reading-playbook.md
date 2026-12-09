# Reading playbook — failure and exception handling

Read this when `parse_paper.py` returns `warning`/`error`, when `verify_note.py`
fails a quote, or when the paper is not a clean single-column English PDF.

## Detection → disposition matrix

| Situation | Detect by | Disposition | Record where |
|-|-|-|-|
| Scanned / image-only PDF | `parse_paper.py` status `warning`, `<200 chars/page` | Do NOT guess text. Render pages (`pdf-render-tool`) then OCR (`ocr-tool`); re-run parse on the OCR text layer | `result.json` uncertainty + `run_status: partial` if OCR incomplete |
| Encrypted / permission PDF | `pdftotext` returns nonzero / empty | Try the provided decrypt path if any; otherwise stop and report the exact error — do not fabricate text | `run_status: error`, `null_reasons` |
| Two-column mis-ordered text | a quote that is logically in "Results" appears as an interleaved line of the left/right column | Prefer the quote's own words over column order; anchor to `page` + `quote`, not to column position | note `section` may be soft; report in `uncertainty` |
| Figure/table/formula content absent from text layer | caption present in `paper_index.captions` but the figure body is an image | Anchor to the caption (Figure/Table number + page) and quote the caption, not the figure contents; mark `kind: figure_reference` | evidence `kind` |
| Very long paper (>60 pages) | page count over `--max-pages` | Raise `--max-pages`; summarise per section and anchor the summary, not every sentence | `partial_limits` |
| Non-English paper | language differs from the task's language | Keep quotes verbatim in the original language; translate the `statement`/`summary` and note the translation is not a quote | evidence `kind: translated`, `uncertainty` |
| Missing abstract / methods / limitations | section absent from `paper_index.sections` | Do NOT invent the section; state "paper has no separate X section" and put the closest available content under the real heading | `uncertainty` |
| Conflicting statements (two numbers disagree) | two evidence quotes contradict | Keep both quotes with their locations; write the conflict explicitly, do not silently pick one | `uncertainty` |
| `verify_note.py` fails a quote | exit 1, `n_missing > 0` | Re-read the source at the claimed location; fix the quote to match the paper verbatim, or drop the claim; never weaken the verifier | rerun verify until exit 0 |

## Rule of thumb

- The paper is the only source of truth. Anything not in the paper is
  `not reported`, never an inferred "should be".
- A failed verification is a defect in the note, not in the verifier: fix the
  quote or the anchor, then re-run.
- Save a partial honest note early (Step 2) and improve it; a partial note with
  verified quotes beats a complete one with invented quotes.
