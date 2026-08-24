# -*- coding: utf-8 -*-
"""The published JSON Schema must accept every example and stay in sync
with the vocabularies in courtreq.models."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from courtreq.models import (  # noqa: E402
    CLIENT_ROLES,
    CONSENT_STATUSES,
    GENDERS,
    REASON_CATEGORIES,
    REQUEST_TYPES,
)

SCHEMA_PATH = ROOT / "schema" / "request.schema.json"
EXAMPLES = sorted((ROOT / "examples").glob("*.json"))
IDS = [p.stem for p in EXAMPLES]


@pytest.fixture(scope="module")
def schema():
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def test_schema_itself_is_valid(schema):
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_examples_conform(schema, path):
    jsonschema = pytest.importorskip("jsonschema")
    validator = jsonschema.Draft202012Validator(schema)
    errors = list(validator.iter_errors(json.loads(path.read_text(encoding="utf-8"))))
    assert errors == [], [(list(e.path), e.message) for e in errors]


def test_enums_match_the_models(schema):
    """Regenerate with tools/make_schema.py if this fails."""
    request = schema["properties"]["request"]["properties"]
    case = schema["properties"]["case"]["properties"]
    assert request["type"]["enum"] == list(REQUEST_TYPES)
    assert request["reason"]["properties"]["category"]["enum"] == list(REASON_CATEGORIES)
    assert request["consent"]["properties"]["status"]["enum"] == list(CONSENT_STATUSES)
    assert case["client"]["properties"]["role"]["enum"] == list(CLIENT_ROLES)
    assert case["client"]["properties"]["gender"]["enum"] == list(GENDERS)
