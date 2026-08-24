#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Extract plain text from corpus .docx files.

Used to build the golden/ fixtures from the real filings the office already sent
to court. Reads word/document.xml directly so it works on the shared drive
without a Word install.

    python tools/extract_corpus.py <in.docx> [<in.docx> ...] -o golden/
"""
import argparse
import re
import sys
import zipfile
from pathlib import Path

_TAG = re.compile(r"<[^>]+>")


def docx_text(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab[^>]*/>", "\t", xml)
    xml = re.sub(r"<w:br[^>]*/>", "\n", xml)
    text = _TAG.sub("", xml)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("-o", "--out-dir")
    args = ap.parse_args()

    for src in args.inputs:
        text = docx_text(src)
        if args.out_dir:
            dest = Path(args.out_dir) / (Path(src).stem + ".txt")
            dest.write_text(text, encoding="utf-8")
            print(f"{dest}  ({len(text)} chars)")
        else:
            print(text)


if __name__ == "__main__":
    main()
