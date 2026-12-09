#!/usr/bin/env python3
"""nanopub_verify.py — validate nanopublications against the source paper.

Reads every nanopublication back: checks required fields, unique ids, relation
types against the controlled vocabulary, and every evidence quote against the
parsed paper (exact, then whitespace/hyphenation-insensitive). A quote that is
not in the paper is a hard failure — never let a paraphrase pass as evidence.

Checks (summary of exit codes):
  * quote missing from paper        -> hard fail (exit 1)
  * required field absent           -> hard fail (exit 1)
  * duplicate id                    -> hard fail (exit 1)
  * relation not in vocab (non-custom) -> warning (report; agent decides)
  * section/page mismatch           -> warning

Usage:
  python nanopub_verify.py --nanopubs nanopubs.json --index paper_index.json \
      [--vocab relation-vocab.json] [--out report.json]
Exit codes: 0 = pass, 1 = hard failure, 2 = bad input.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

WORD_RE = re.compile(r"[\w]+", re.UNICODE)

REQUIRED = [
    "id",
    "assertion.subject", "assertion.relation", "assertion.object",
    "assertion.claim_text",
    "evidence.quote", "evidence.directness",
    "provenance.paper_title", "provenance.authors", "provenance.year",
    "metadata.confidence", "metadata.confidence_basis",
]
DIRECTNESS = {"direct", "inferred"}
CONFIDENCE = {"stated", "inferred", "low"}


def normalize(s):
    return re.sub(r"\s+", " ", str(s)).strip()


def loose(s):
    return "".join(WORD_RE.findall(str(s)))


def get_path(d, dotted):
    cur = d
    for k in dotted.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur


def load_vocab(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            v = json.load(f)
    except (OSError, json.JSONDecodeError):
        return set()
    ids = set()
    for group in v.get("relations", {}).values():
        ids.update(group.keys())
    return ids


def find_pages(quote, page_texts):
    q, lq = normalize(quote), loose(quote)
    hits = []
    for p in page_texts:
        t, lt = normalize(p["text"]), loose(p["text"])
        if q and q in t:
            hits.append(p["page"])
        elif lq and lq in lt:
            hits.append(p["page"])
    return hits


def section_exists(section, index):
    if not section:
        return True
    s = normalize(section).lower()
    for sec in index.get("sections", []):
        if normalize(sec["heading"]).lower() == s:
            return True
    for p in index.get("pages", []):
        for line in p["text"].splitlines():
            if normalize(line).lower() == s:
                return True
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--nanopubs", required=True, help="nanopubs.json path")
    ap.add_argument("--index", required=True, help="paper_index.json path")
    ap.add_argument("--vocab", default=None, help="relation-vocab.json path")
    ap.add_argument("--out", default=None, help="verification report output")
    args = ap.parse_args()

    try:
        with open(args.nanopubs, "r", encoding="utf-8-sig") as f:
            doc = json.load(f)
        with open(args.index, "r", encoding="utf-8-sig") as f:
            index = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print("[nanopub_verify] cannot read inputs: %s" % e, file=sys.stderr)
        sys.exit(2)

    vocab = load_vocab(args.vocab) if args.vocab else set()
    nps = doc.get("nanopublications")
    if not isinstance(nps, list):
        print("[nanopub_verify] no 'nanopublications' list", file=sys.stderr)
        sys.exit(2)

    full_text = normalize(index.get("full_text", ""))
    loose_full = loose(full_text)
    page_texts = index.get("pages", [])

    seen_ids = set()
    checked = []
    hard_errors = []

    for i, np in enumerate(nps):
        path = "nanopublications[%d]" % i
        row = {"index": i, "id": np.get("id")}
        missing = [f for f in REQUIRED if get_path(np, f) in (None, "")]
        row["missing_fields"] = missing
        if missing:
            hard_errors.append("%s: missing %s" % (path, ", ".join(missing)))

        np_id = np.get("id")
        if np_id in seen_ids:
            hard_errors.append("%s: duplicate id %r" % (path, np_id))
            row["dup_id"] = True
        seen_ids.add(np_id)

        rel = get_path(np, "assertion.relation")
        if rel and vocab and rel not in vocab and rel != "custom":
            row["relation_warning"] = "relation %r not in vocabulary" % rel

        direct = get_path(np, "evidence.directness")
        if direct and direct not in DIRECTNESS:
            hard_errors.append("%s: directness %r invalid" % (path, direct))

        conf = get_path(np, "metadata.confidence")
        if conf and conf not in CONFIDENCE:
            hard_errors.append("%s: confidence %r invalid" % (path, conf))

        quote = get_path(np, "evidence.quote")
        if quote:
            q, lq = normalize(quote), loose(quote)
            exact = bool(q) and q in full_text
            fuzzy = (not exact) and bool(lq) and lq in loose_full
            row["quote_found"] = exact or fuzzy
            row["quote_exact"] = exact
            row["actual_pages"] = find_pages(quote, page_texts)
            if not row["quote_found"]:
                hard_errors.append("%s: quote not found in paper: %r"
                                   % (path, q[:80]))
            sec = get_path(np, "evidence.section")
            row["section_ok"] = section_exists(sec, index) if sec else True
        else:
            row["quote_found"] = False
        checked.append(row)

    n_q = len(checked)
    n_quote_ok = sum(1 for r in checked if r.get("quote_found"))
    n_missing_quote = n_q - n_quote_ok
    n_field_bad = sum(1 for r in checked if r.get("missing_fields"))
    n_dup = sum(1 for r in checked if r.get("dup_id"))
    n_relation_warn = sum(1 for r in checked if r.get("relation_warning"))
    n_section_bad = sum(1 for r in checked if r.get("section_ok") is False)

    report = {
        "status": "pass" if not hard_errors else "fail",
        "n_nanopubs": n_q,
        "n_quote_found": n_quote_ok,
        "n_missing_quote": n_missing_quote,
        "n_field_errors": n_field_bad,
        "n_duplicate_ids": n_dup,
        "n_relation_warnings": n_relation_warn,
        "n_section_mismatch": n_section_bad,
        "coverage": (n_q - n_missing_quote) / n_q if n_q else 1.0,
        "hard_errors": hard_errors,
        "checked": checked,
    }
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in report.items() if k not in ("checked", "hard_errors")},
                     ensure_ascii=False))
    if hard_errors:
        print("hard_errors:")
        for e in hard_errors:
            print("  -", e)
    sys.exit(0 if not hard_errors else 1)


if __name__ == "__main__":
    main()
