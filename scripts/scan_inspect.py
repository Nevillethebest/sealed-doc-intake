#!/usr/bin/env python3
"""Inspect a scanned PDF page by page: blank detection / ink ratio / OCR text / date candidates / renders.

Typical use:
  python scan_inspect.py scan.pdf                      # quick look: which pages are blank, what they say
  python scan_inspect.py scan.pdf --render-dir out/    # render every page to PNG for visual checks
  python scan_inspect.py scan.pdf --render-dir out/ --crop-bottom

Why: scanners feed blank backs into the PDF, OCR misreads handwritten dates, and a page being
"non-blank" does not mean it is signed. This gives you the per-page facts first, then you look
at the signature pages with your own eyes.
"""
import argparse
import json
import os
import re
import sys

import fitz  # pymupdf
import numpy as np

DATE_RE = re.compile(r"(20\d{2})\s*[.\-/年]*\s*(\d{1,2})\s*[.\-/月]*\s*(\d{1,2})")
BLANK_INK = 0.002  # ink ratio below this = blank page (the scanner's blank back side)


def norm_ocr(text):
    """OCR often reads 0 as o/O and '2026/12/28' as '2o26年/2月28日'. Normalize before matching dates."""
    return text.translate(str.maketrans({"o": "0", "O": "0", "ｌ": "1", "|": "1"})).replace("。", ".")


def ocr_pages(doc, dpi):
    from rapidocr_onnxruntime import RapidOCR

    ocr = RapidOCR()
    out = []
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=dpi)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        if pix.n == 4:
            img = img[:, :, :3]
        ink = float((img.mean(axis=2) < 200).mean())
        res, _ = ocr(img[:, :, ::-1].copy())
        text = "\n".join(r[1] for r in (res or []))
        out.append({"page": i + 1, "ink": round(ink, 5), "text": text})
    return out


def main():
    ap = argparse.ArgumentParser(description="Page-by-page inspection of a scanned PDF.")
    ap.add_argument("pdf")
    ap.add_argument("--dpi", type=int, default=100, help="DPI used for ink ratio + OCR (default 100)")
    ap.add_argument("--render-dir", default="", help="if set, render each page to PNG here")
    ap.add_argument("--render-dpi", type=int, default=200, help="DPI for rendered PNGs (default 200)")
    ap.add_argument("--crop-bottom", action="store_true", help="also save the bottom half of each page (pXX_bottom.png)")
    ap.add_argument("--no-ocr", action="store_true", help="skip OCR (faster, blank detection only)")
    a = ap.parse_args()

    doc = fitz.open(a.pdf)
    print(f"# {os.path.basename(a.pdf)}: {len(doc)} page(s)", file=sys.stderr)

    if not a.no_ocr:
        pages = ocr_pages(doc, a.dpi)
    else:
        pages = []
        for i in range(len(doc)):
            pix = doc[i].get_pixmap(dpi=a.dpi)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            pages.append({"page": i + 1, "ink": round(float((arr.mean(axis=2) < 200).mean()), 5), "text": ""})

    for p in pages:
        p["blank"] = p["ink"] < BLANK_INK
        p["dates"] = sorted({f"{m.group(1)}.{int(m.group(2))}.{int(m.group(3))}"
                             for m in DATE_RE.finditer(norm_ocr(p["text"]))})
        print(json.dumps({"page": p["page"], "blank": p["blank"], "ink": p["ink"],
                          "dates": p["dates"], "text": p["text"][:300]}, ensure_ascii=False))

    blanks = [p["page"] for p in pages if p["blank"]]
    no_date = [p["page"] for p in pages if not p["blank"] and not p["dates"]]
    print(f"# blank pages: {blanks or 'none'}", file=sys.stderr)
    print(f"# pages with no date candidate: {no_date or 'none'}", file=sys.stderr)

    if a.render_dir:
        os.makedirs(a.render_dir, exist_ok=True)
        for i, page in enumerate(doc):
            pix = page.get_pixmap(dpi=a.render_dpi)
            fp = os.path.join(a.render_dir, f"p{i + 1:02d}.png")
            pix.save(fp)
            if a.crop_bottom:
                from PIL import Image

                im = Image.open(fp)
                w, h = im.size
                im.crop((0, int(h * 0.45), w, h)).save(os.path.join(a.render_dir, f"p{i + 1:02d}_bottom.png"))
        print(f"# rendered {len(doc)} page(s) to {a.render_dir}", file=sys.stderr)


if __name__ == "__main__":
    main()
