#!/usr/bin/env python3
"""parse_paper.py — turn one paper into a section-aligned, page-annotated index.

Reads a PDF (or Markdown / plain text) and writes a JSON index the agent uses
to write anchored, chapter-aligned notes. The index is the only thing
verify_note.py reads back against, so parsing stays deterministic and honest:

  * sections: the paper's OWN headings with their page ranges (not a template)
  * pages:     per-page text (verbatim, whitespace-normalised) for quote search
  * paragraphs: best-effort blocks per page (page + section + text)
  * captions:  Figure/Table captions with page, for figure-level anchors
  * full_text: concatenated text for whole-paper quote search

Never fabricates content: unparseable input is reported as status "warning" or
"error" with a reason, and a scanned (image-only) PDF is flagged for OCR.

Usage:
  python parse_paper.py --input paper.pdf --out paper_index.json [--max-pages N]
Exit codes: 0 ok, 2 bad input, 3 no readable text (needs OCR / wrong file).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

MAX_PAGE_CHARS = 6000
MAX_PARA_CHARS = 1200

KNOWN_HEADINGS = (
    "Abstract", "Introduction", "Background", "Related Work",
    "Methods", "Materials and Methods", "Method", "Experimental",
    "Results", "Discussion", "Conclusion", "Conclusions",
    "Conclusion and Future Work", "Limitations",
    "Acknowledgments", "Acknowledgements", "References", "Bibliography",
    "Appendix", "Supplementary", "Supplementary Materials", "Data Availability",
)
KNOWN_PAT = re.compile(
    r"^\s*(" + "|".join(re.escape(h) for h in KNOWN_HEADINGS) + r")\s*:?\s*$",
    re.IGNORECASE,
)
NUMBERED_PAT = re.compile(
    r"^\s*(\d{1,2}(?:\.\d{1,2}){0,3})[.\s]+([A-Z][A-Za-z][A-Za-z \-&]{1,60})\s*$"
)
ALLCAPS_PAT = re.compile(r"^\s*([A-Z][A-Z0-9 \-&]{2,60})\s*$")
CAPTION_PAT = re.compile(
    r"^\s*((?:Figure|Fig\.?|Table|图|表)\s*[A-Za-z0-9.:\-]+)[:.，。]?\s*(.{0,160})",
    re.IGNORECASE,
)
MD_HEADING_PAT = re.compile(r"^(#{1,4})\s+(.*)$")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize(text):
    """Collapse all whitespace so quotes match across line wraps."""
    return re.sub(r"\s+", " ", text).strip()


def _looks_like_heading(line, prev_numered):
    s = line.strip()
    if not s:
        return None
    m = re.match(r"^(#{1,4})\s+(.*)$", s)
    if m:
        s = m.group(2).strip()  # strip markdown heading markers
    if not s or len(s) > 80:
        return None
    m = NUMBERED_PAT.match(s)
    if m and not s.endswith((".", ",", ";", ":")):
        return (int(m.group(1).split(".")[0]), s)
    if KNOWN_PAT.match(s):
        return (None, s)
    if ALLCAPS_PAT.match(s) and len(s.split()) >= 2 and s == s.upper():
        return (None, s)
    return None


def _paragraphs_from_text(text):
    """Split page text into best-effort blocks; never lose text."""
    text = text.strip()
    if not text:
        return []
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]
    out = []
    for b in blocks:
        if len(b) > MAX_PARA_CHARS:
            # split long blocks on sentence boundaries
            parts = re.split(r"(?<=[.!?])\s+", b)
            buf = ""
            for p in parts:
                if len(buf) + len(p) > MAX_PARA_CHARS and buf:
                    out.append(buf.strip())
                    buf = p
                else:
                    buf = (buf + " " + p).strip()
            if buf:
                out.append(buf)
        else:
            out.append(b)
    return out


def extract_pdf_pdftotext(path, max_pages):
    exe = shutil.which("pdftotext")
    if not exe:
        return None
    try:
        r = subprocess.run(
            [exe, "-layout", "-f", "1", "-l", str(max_pages), path, "-"],
            capture_output=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"status": "error", "reason": "pdftotext failed: %s" % e}
    if r.returncode != 0:
        return {"status": "error", "reason": "pdftotext: %s"
                % r.stderr.decode("utf-8", "replace")[:300]}
    text = r.stdout.decode("utf-8", errors="replace")
    return {"status": "ok", "backend": "pdftotext",
            "pages": text.split("\x0c")[:max_pages]}


def extract_pdf_python(path, max_pages):
    for mod, back in (("pdfplumber", "pdfplumber"), ("pypdf", "pypdf")):
        try:
            if back == "pdfplumber":
                import pdfplumber
                with pdfplumber.open(path) as pdf:
                    return {"status": "ok", "backend": "pdfplumber",
                            "pages": [p.extract_text() or "" for p in pdf.pages[:max_pages]]}
            else:
                from pypdf import PdfReader
                return {"status": "ok", "backend": "pypdf",
                        "pages": [p.extract_text() or "" for p in PdfReader(path).pages[:max_pages]]}
        except ImportError:
            continue
        except Exception as e:  # noqa: BLE001
            return {"status": "error", "reason": "%s: %s" % (back, e)}
    return None


def parse_file(path, max_pages):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        res = extract_pdf_pdftotext(path, max_pages) or extract_pdf_python(path, max_pages)
        if res is None:
            return {"status": "error", "reason": "no PDF backend available"}
        return res
    if ext in (".md", ".markdown", ".txt", ".tex"):
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            raw = f.read()
        pages = [raw]
        # markdown headings -> page sections are handled by the same heading scan
        return {"status": "ok", "backend": "text", "pages": pages}
    return {"status": "error", "reason": "unsupported file type: %s" % ext}


def build_index(path, max_pages):
    parsed = parse_file(path, max_pages)
    if parsed["status"] == "error":
        return parsed

    pages = []
    captions = []
    for pno, raw in enumerate(parsed["pages"], 1):
        text = raw if isinstance(raw, str) else ""
        for line in text.splitlines():
            cm = CAPTION_PAT.match(line)
            if cm and len(cm.group(1)) <= 14:
                captions.append({"label": cm.group(1).strip(),
                                 "caption": cm.group(2).strip(), "page": pno})
        pages.append({"page": pno, "chars": len(text),
                      "text": text[:MAX_PAGE_CHARS],
                      "paragraphs": _paragraphs_from_text(text)})

    # section detection: scan lines in page order, track current section
    sections = []
    cur = {"heading": "(front matter)", "start_page": 1, "end_page": 1, "level": None}
    for p in pages:
        for line in p["text"].splitlines():
            h = _looks_like_heading(line, None)
            if h:
                level, heading = h
                cur["end_page"] = p["page"]
                sections.append(cur)
                cur = {"heading": heading, "start_page": p["page"],
                       "level": level, "end_page": p["page"]}
        cur["end_page"] = p["page"]
    sections.append(cur)
    # merge duplicate consecutive headings, keep the first "(front matter)"
    merged = []
    for s in sections:
        if s["heading"] == "(front matter)":
            if not merged and s["start_page"] == 1:
                merged.append(s)
            continue
        if merged and merged[-1]["heading"] == s["heading"]:
            merged[-1]["end_page"] = s["end_page"]
        else:
            merged.append(s)
    sections = merged

    full_text = " ".join(normalize(p["text"]) for p in pages)
    total_chars = sum(p["chars"] for p in pages)
    out = {
        "status": "ok",
        "backend": parsed["backend"],
        "source": {"path": os.path.abspath(path), "bytes": os.path.getsize(path),
                   "sha256": sha256_file(path), "page_count": len(pages)},
        "sections": sections,
        "captions": captions,
        "pages": [{"page": p["page"], "chars": p["chars"],
                   "text": p["text"],
                   "paragraphs": [{"para_index": i, "text": t}
                                  for i, t in enumerate(p["paragraphs"])]}
                  for p in pages],
        "full_text": full_text,
        "full_text_chars": len(full_text),
    }
    if total_chars < 200 * max(1, len(pages)):
        out["status"] = "warning"
        out["reason"] = ("very little text per page — likely a scanned PDF; "
                         "run OCR (pdf-render-tool/ocr-tool) before taking notes")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, help="paper PDF/MD/TXT path")
    ap.add_argument("--out", required=True, help="output paper_index.json")
    ap.add_argument("--max-pages", type=int, default=80)
    args = ap.parse_args()

    if not os.path.isfile(args.input):
        print(json.dumps({"status": "error", "reason": "input not found: %s" % args.input},
                         ensure_ascii=False))
        sys.exit(2)

    index = build_index(args.input, args.max_pages)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    n_sections = len(index.get("sections", []))
    print(json.dumps({
        "status": index.get("status", "error"),
        "backend": index.get("backend"),
        "reason": index.get("reason"),
        "pages": len(index.get("pages", [])),
        "sections": n_sections,
        "captions": len(index.get("captions", [])),
        "out": os.path.abspath(args.out),
    }, ensure_ascii=False))
    if index.get("status") == "error":
        sys.exit(2)
    sys.exit(0 if index.get("status") == "ok" else 3)


if __name__ == "__main__":
    main()
