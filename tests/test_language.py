# -*- coding: utf-8 -*-
"""Hebrew agreement and input validation.

The gender tests exist because the most common defect in the corpus is a filing
for a female client that still says המבקש somewhere. One field drives every
inflection, so flipping it must flip all of them.
"""

import copy
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import courtreq  # noqa: E402
from courtreq import lexicon as lx  # noqa: E402
from courtreq.models import Spec, SpecError, validate  # noqa: E402

EXAMPLES = sorted((ROOT / "examples").glob("*.json"))
IDS = [p.stem for p in EXAMPLES]

def _whole_word(text, needle):
    return re.search(r"(?<![֐-׿])" + re.escape(needle) + r"(?![֐-׿])",
                     text) is not None


def compose_with(path, **client):
    data = copy.deepcopy(json.loads(path.read_text(encoding="utf-8")))
    data["case"]["client"].update(client)
    return courtreq.preview(courtreq.load(data), body_only=True)


def compose_generated_only(path, **client):
    """Compose with every caller-supplied sentence removed.

    Free text in ``background`` / ``extra_paragraphs`` / ``reason.details`` /
    ``relief`` is the caller's own prose — the engine must not rewrite it, so it is out of
    scope for an agreement check. What is left is exactly what courtreq writes.
    """
    data = copy.deepcopy(json.loads(path.read_text(encoding="utf-8")))
    data["case"]["client"].update(client)
    request = data["request"]
    request["background"] = [b for b in request.get("background", [])
                             if isinstance(b, dict) and b.get("ref")]
    request["extra_paragraphs"] = []
    request.setdefault("reason", {}).pop("details", None)
    request.pop("title_override", None)
    request.pop("opening_override", None)
    if request.get("relief"):
        # relief is caller prose too, but some types require it — swap in a
        # gender-neutral stand-in rather than dropping it and failing validation
        request["relief"] = "הסעד המבוקש"
    return courtreq.preview(courtreq.load(data), body_only=True)


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_female_client_never_leaves_a_male_form(path):
    body = compose_generated_only(path, gender="f", role="applicant")
    for form in ("המבקש", "בהעדרו", "שומר לעצמו"):
        assert not _whole_word(body, form), form


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_male_client_never_leaves_a_female_form(path):
    body = compose_generated_only(path, gender="m", role="applicant")
    # המשיבה is the state's own label, so only the applicant forms are checked
    for form in ("המבקשת", "בהעדרה", "שומרת לעצמה"):
        assert not _whole_word(body, form), form


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_plural_client_never_leaves_a_singular_form(path):
    body = compose_generated_only(path, gender="mp", role="applicant")
    for form in ("המבקש", "המבקשת"):
        assert not _whole_word(body, form), form


def test_flipping_gender_changes_the_text():
    path = ROOT / "examples" / "exempt_medical.json"
    assert compose_with(path, gender="f") != compose_with(path, gender="m")


def test_role_drives_the_signature_line():
    assert lx.signature_role("applicant", "f") == 'ב"כ המבקשת'
    assert lx.signature_role("applicant", "m") == 'ב"כ המבקש'
    assert lx.signature_role("respondent", "f") == 'ב"כ המשיבה'
    assert lx.signature_role("defendant", "mp") == 'ב"כ הנאשמים'


def test_plural_labels():
    assert lx.party_label("applicant", "mp") == "המבקשים"
    assert lx.party_label("applicant", "fp") == "המבקשות"


def test_undersigned_preposition_absorbs_the_article():
    # ל + הח"מ contracts; "להח"מ" is the classic typo this guards against
    assert lx.UNDERSIGNED_TO == 'לח"מ'
    body = compose_with(ROOT / "examples" / "postpone_counsel_abroad.json", gender="f")
    assert 'להח"מ' not in body
    assert 'בצר לח"מ' in body


# ---------------------------------------------------------------------------
# validation
# ---------------------------------------------------------------------------


def test_missing_required_fields_are_reported_in_hebrew():
    errors, _ = validate(Spec.from_dict({}))
    assert errors
    joined = " ".join(errors)
    for phrase in ("שם בית המשפט", "מספר התיק", "שם הלקוח"):
        assert phrase in joined
    # messages must be plain Hebrew, never internal field paths
    assert "request." not in joined and "case." not in joined
    assert re.search(r"[֐-׿]", joined), "errors should be in Hebrew"


def test_load_raises_on_errors():
    with pytest.raises(SpecError) as excinfo:
        courtreq.load({})
    assert excinfo.value.errors


def test_postponement_requires_the_hearing_date():
    data = json.loads((ROOT / "examples" / "postpone_agreed.json").read_text(encoding="utf-8"))
    data["request"]["hearing"].pop("date")
    errors, _ = validate(Spec.from_dict(data))
    assert any("מועד הדיון" in e for e in errors)


def test_time_change_requires_the_new_time():
    data = json.loads(
        (ROOT / "examples" / "change_hearing_time.json").read_text(encoding="utf-8")
    )
    data["request"]["hearing"].pop("new_time")
    errors, _ = validate(Spec.from_dict(data))
    assert any("שעה" in e for e in errors)


def test_unknown_request_type_is_rejected():
    data = json.loads((ROOT / "examples" / "postpone_agreed.json").read_text(encoding="utf-8"))
    data["request"]["type"] = "not_a_type"
    errors, _ = validate(Spec.from_dict(data))
    assert any("סוג הבקשה" in e for e in errors)


def test_postponement_without_dates_only_warns():
    data = json.loads((ROOT / "examples" / "postpone_agreed.json").read_text(encoding="utf-8"))
    data["request"]["proposed_dates"] = []
    errors, warnings = validate(Spec.from_dict(data))
    assert errors == []
    assert any("מועדים חלופיים" in w for w in warnings)
