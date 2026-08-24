#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Compare each composed example against the filing it reproduces.

Each ``examples/*.json`` names its source under ``_source``; the extracted text
of that source lives in ``golden/_raw/``. This prints a similarity ratio per
example plus the sentences that differ, so a wording change can be judged
against what the office actually sent to court.

    python tools/corpus_fidelity.py           # summary
    python tools/corpus_fidelity.py -v        # with the differing sentences
"""

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import courtreq  # noqa: E402

RAW = ROOT / "golden" / "_raw"

# lines that belong to the header/parties/signature rather than the body
_CHROME = re.compile(
    r"^(בבית המשפט|בית המשפט השלום|ב ת ל|ברמלה|בפתח|בתל אביב|בבאר|כב'|המבקש|המשיב|"
    r"ע\"י ב\"כ|מרח'|טל'|פקס'|נגד|_+|.{0,3}עו\"ד |ב\"כ המבקש|ב\"כ המשיב|סאמי|יניב|"
    r"אור ליכט|מרים|מדינת ישראל|מבקש$|משיבה$)"
)


def normalise(text):
    """Reduce to comparable sentences: strip numbering, quotes and spacing."""
    out = []
    for line in text.split("\n"):
        line = line.strip()
        if not line or _CHROME.match(line):
            continue
        line = re.sub(r"^\d+\.\s*", "", line)
        line = line.replace("“", '"').replace("”", '"')
        line = line.replace("״", '"').replace("׳", "'")
        line = re.sub(r"\s+", " ", line)
        out.append(line)
    return out


def raw_for(source):
    """Find the extracted text of the source filing named in ``_source``."""
    stem = Path(source.split("/")[-1].strip()).stem
    path = RAW / (stem + ".txt")
    return path.read_text(encoding="utf-8") if path.exists() else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    total, scored = 0.0, 0
    for src in sorted((ROOT / "examples").glob("*.json")):
        data = json.loads(src.read_text(encoding="utf-8"))
        raw = raw_for(data.get("_source", ""))
        if raw is None:
            print("%-32s  (no extracted source)" % src.stem)
            continue

        spec = courtreq.load(data)
        mine = normalise(courtreq.preview(spec, body_only=True))
        theirs = normalise(raw)
        ratio = difflib.SequenceMatcher(None, " ".join(theirs), " ".join(mine)).ratio()
        total += ratio
        scored += 1
        print("%-32s  %.0f%%   (%d sentences vs %d)"
              % (src.stem, ratio * 100, len(theirs), len(mine)))

        if args.verbose:
            for line in difflib.unified_diff(theirs, mine, "filed", "generated",
                                             lineterm="", n=0):
                print("    " + line)

    if scored:
        print("\nmean similarity: %.0f%% over %d examples" % (total / scored * 100, scored))


if __name__ == "__main__":
    main()
