# Nanopublication schema — the assertion-level contract

A nanopublication is one atomic, independently checkable scientific claim,
bound to its minimal supporting evidence and full provenance. The note is a
single JSON file (`nanopubs.json`) with a `nanopublications` array.
`nanopub_verify.py` reads it back and checks quotes, fields, relation types and
identifiers.

## One nanopublication

```json
{
  "id": "np-0001",
  "assertion": {
    "subject": "catalyst X yield",
    "relation": "peaks_at",
    "object": "72.4% at 60 °C",
    "conditions": "single catalyst batch, one atmosphere",
    "claim_text": "Catalyst X yield peaked at 72.4% at 60 °C."
  },
  "evidence": {
    "quote": "reaching 72.4%",
    "section": "3. Results",
    "page": 1,
    "paragraph": 2,
    "directness": "direct"
  },
  "provenance": {
    "paper_title": "Effect of reaction temperature on the yield of catalyst X",
    "authors": "A. Example, B. Demo",
    "year": 2026,
    "venue": "Journal of Synthetic Examples",
    "doi": null,
    "version": null,
    "source_file": "sample-paper.md",
    "sha256": null
  },
  "metadata": {
    "confidence": "stated",
    "confidence_basis": "quote is a verbatim statement in Results"
  }
}
```

## Field rules

| field | required | rule |
|-|-|-|
| `id` | yes | unique within the file, stable, e.g. `np-0001` |
| `assertion.subject` | yes | the entity/factor the claim is about; non-empty |
| `assertion.relation` | yes | one id from `references/relation-vocab.json`, or the literal `custom` + `metadata.confidence_basis` must explain |
| `assertion.object` | yes | the target/value; non-empty |
| `assertion.conditions` | recommended | qualifiers/scope that make the claim true (批次、条件、样本); missing conditions -> `null` |
| `assertion.claim_text` | yes | one-sentence natural-language form of the atomic claim |
| `evidence.quote` | yes | verbatim minimal fragment from the paper (never paraphrased) |
| `evidence.section` / `page` / `paragraph` | recommended | location; `page` is 1-based PDF page |
| `evidence.directness` | yes | `direct` (the quote states the claim) or `inferred` (the claim is an inference from the quote) — inferred claims must say so |
| `provenance.paper_title` / `authors` / `year` | yes | from the paper, not the file name |
| `provenance.doi` / `version` | optional | only if the source states them; otherwise `null` |
| `metadata.confidence` | yes | `stated` (verbatim in source) / `inferred` (computed or re-phrased) / `low` (partial/ambiguous support) |
| `metadata.confidence_basis` | yes | one line justifying the confidence |

## The four goals, mechanically

- **拆得细 (atomic)**: one `claim_text` per nanopublication, one `relation`;
  a compound sentence is split into several nanopublications, each with its own
  evidence.
- **对得上 (evidence-aligned)**: `evidence.quote` is the minimal fragment that
  supports THIS claim; `directness` separates direct quotes from inference.
- **追得回 (traceable)**: `provenance` + `evidence` location + `id` form a
  complete chain back to the paper.
- **读得懂 (machine-readable)**: fixed field names, `relation` from the
  controlled vocabulary, valid JSON, unique ids.

## What must NOT happen

- Do not put a whole sentence/paragraph in one `claim_text` and call it atomic.
- Do not invent `provenance` fields the paper does not state.
- Do not mark an inferred claim as `direct`.
- Do not reuse an evidence quote that does not actually support the specific
  subject/relation/object (subject confusion, reversed direction).
- Every `not reported` / `cannot judge` / `conflicting` case goes in the
  top-level `uncertainty` array.
