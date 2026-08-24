#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Regenerate golden/*.txt from examples/*.json.

The golden files are the composed body text that the tests assert on. Run this
only after reviewing a wording change on purpose — a silent regeneration would
defeat the point of the tests.

    python tools/make_golden.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import courtreq  # noqa: E402


def main():
    out = ROOT / "golden"
    out.mkdir(exist_ok=True)
    for src in sorted((ROOT / "examples").glob("*.json")):
        spec = courtreq.load(json.loads(src.read_text(encoding="utf-8")))
        body = courtreq.preview(spec, body_only=True)
        (out / (src.stem + ".txt")).write_text(body, encoding="utf-8")
        print("wrote golden/" + src.stem + ".txt")


if __name__ == "__main__":
    main()
