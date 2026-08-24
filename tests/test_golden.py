# -*- coding: utf-8 -*-
"""Composition regression tests.

``golden/*.txt`` holds the composed body of every example. A wording change in
:mod:`courtreq.phrases` shows up here as a diff, which is the point: the phrasing
is the product, so it should never move by accident.

Regenerate deliberately with ``python tools/make_golden.py``.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import courtreq  # noqa: E402
from courtreq.models import Spec, validate  # noqa: E402

EXAMPLES = sorted((ROOT / "examples").glob("*.json"))
IDS = [p.stem for p in EXAMPLES]


def load_example(path):
    return courtreq.load(json.loads(path.read_text(encoding="utf-8")))


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_body_matches_golden(path):
    golden = ROOT / "golden" / (path.stem + ".txt")
    assert golden.exists(), "missing golden file — run tools/make_golden.py"
    assert courtreq.preview(load_example(path), body_only=True) == golden.read_text(
        encoding="utf-8"
    )


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_example_is_valid(path):
    errors, _ = validate(Spec.from_dict(json.loads(path.read_text(encoding="utf-8"))))
    assert errors == []


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_no_unresolved_placeholders(path):
    """A composition bug usually surfaces as a stray brace or a doubled space."""
    body = courtreq.preview(load_example(path), body_only=True)
    assert "{" not in body and "}" not in body
    assert "  " not in body
    assert " ," not in body and " ." not in body
    assert ",," not in body and ".." not in body


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_closes_with_the_standard_formula(path):
    body = courtreq.preview(load_example(path), body_only=True).rstrip()
    assert body.endswith("מן הדין ומן הצדק להיעתר לבקשה.")


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_numbering_is_contiguous(path):
    """Every numbered line runs 1..n with no gaps and no repeats."""
    body = courtreq.preview(load_example(path), body_only=True)
    numbers = []
    for line in body.split("\n"):
        head = line.split(".", 1)[0]
        if head.isdigit():
            numbers.append(int(head))
    assert numbers == list(range(1, len(numbers) + 1))
