#!/usr/bin/env python3
"""Split a scanned PDF into documents by page, verifying every output page against the source.

Use non-contiguous page lists for duplex scans: the usual layout is front p3, blank p4, back p5,
so a two-page document is "pages=3,5".

  python split_pages.py scan.pdf \
      --item "pages=1;out=party-a-entrustment.pdf" \
      --item "pages=3,5;out=party-a-applicant-undertaking.pdf"

Each output is re-hashed page by page (content stream sha256) against the source; the run fails
loudly if anything does not match, so a bad split never gets filed silently.
"""
import argparse
import hashlib
import json
import os
import sys

from pypdf import PdfReader, PdfWriter


def page_hash(page):
    data = page.get_contents().get_data() if page.get_contents() is not None else b""
    return hashlib.sha256(data).hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser(description="Split a PDF by pages with per-page hash verification.")
    ap.add_argument("pdf")
    ap.add_argument("--item", action="append", required=True, help='pages=1,3;out=name.pdf')
    a = ap.parse_args()

    src = PdfReader(a.pdf)
    total = len(src.pages)
    src_hash = [page_hash(p) for p in src.pages]
    results = []
    for item in a.item:
        pages, out = None, None
        for kv in item.split(";"):
            k, _, v = kv.partition("=")
            if k.strip() == "pages":
                pages = [int(x) for x in v.split(",") if x.strip()]
            elif k.strip() == "out":
                out = v.strip()
        if not pages or not out:
            sys.exit(f"bad item: {item}")
        bad = [p for p in pages if p < 1 or p > total]
        if bad:
            sys.exit(f"page out of range {bad} (source has {total} pages): {out}")
        w = PdfWriter()
        for p in pages:
            w.add_page(src.pages[p - 1].get_object() if hasattr(src.pages[p - 1], "get_object") else src.pages[p - 1])
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "wb") as f:
            w.write(f)
        chk = PdfReader(out)
        ok = all(page_hash(chk.pages[i]) == src_hash[p - 1] for i, p in enumerate(pages)) and len(chk.pages) == len(pages)
        results.append({"out": out, "pages": len(pages), "src_pages": pages,
                        "size": os.path.getsize(out), "hash_ok": bool(ok)})
    print(json.dumps(results, ensure_ascii=False, indent=1))
    if not all(r["hash_ok"] for r in results):
        sys.exit("hash check failed - the output does not match the source pages")


if __name__ == "__main__":
    main()
