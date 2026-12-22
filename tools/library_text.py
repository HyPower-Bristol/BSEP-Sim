# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Extract page-marked text from every PDF under data/, OCR-ing pages that have no text layer.

Output: data/text/<relative path>.txt with '=== page N (text|ocr) ===' markers, plus data/text/INDEX.tsv.
Needs poppler (pdftotext, pdftoppm, pdfinfo) and tesseract on PATH. Stdlib only.
"""
import concurrent.futures as cf
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1] / "data"
OUT = ROOT / "text"
MIN_CHARS = 200  # a page with fewer extracted characters is treated as image-only and OCR'd


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout


def n_pages(pdf):
    m = re.search(r"^Pages:\s+(\d+)", run(["pdfinfo", str(pdf)]), re.M)
    if not m:
        raise RuntimeError(f"pdfinfo gave no page count for {pdf}")
    return int(m.group(1))


def ocr_page(pdf, page):
    with tempfile.TemporaryDirectory() as td:
        stem = pathlib.Path(td) / "p"
        subprocess.run(["pdftoppm", "-r", "300", "-gray", "-png", "-f", str(page), "-l", str(page),
                        "-singlefile", str(pdf), str(stem)], check=True, capture_output=True)
        return run(["tesseract", str(stem) + ".png", "-", "--psm", "6"])


def extract(pdf):
    rel = pdf.relative_to(ROOT)
    dst = OUT / (str(rel) + ".txt")
    if dst.exists() and dst.stat().st_mtime > pdf.stat().st_mtime:
        return rel, "cached", 0, 0
    pages = n_pages(pdf)
    parts, n_ocr = [], 0
    for p in range(1, pages + 1):
        txt = run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), str(pdf), "-"])
        mode = "text"
        if len(txt.strip()) < MIN_CHARS:
            txt, mode = ocr_page(pdf, p), "ocr"
            n_ocr += 1
        parts.append(f"=== page {p} ({mode}) ===\n{txt}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("\n".join(parts), encoding="utf-8")
    return rel, "ok", pages, n_ocr


def is_pdf(path):
    if path.name.startswith("._") or not path.is_file():
        return False
    with open(path, "rb") as f:
        return f.read(5) == b"%PDF-"


def main():
    pdfs = sorted(p for p in ROOT.rglob("*") if OUT not in p.parents and is_pdf(p))
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    rows, failures = [], []
    with cf.ProcessPoolExecutor(workers) as ex:
        futs = {ex.submit(extract, p): p for p in pdfs}
        for f in cf.as_completed(futs):
            try:
                rows.append(f.result())
            except Exception as e:  # report, never skip silently
                failures.append((futs[f].relative_to(ROOT), repr(e)))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "INDEX.tsv", "w", encoding="utf-8") as fh:
        fh.write("file\tstatus\tpages\tocr_pages\n")
        for rel, st, n, o in sorted(rows, key=lambda r: str(r[0])):
            fh.write(f"{rel}\t{st}\t{n}\t{o}\n")
        for rel, err in failures:
            fh.write(f"{rel}\tFAILED: {err}\t\t\n")
    print(f"{len(rows)} extracted, {len(failures)} failed")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
