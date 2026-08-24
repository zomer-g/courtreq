# -*- coding: utf-8 -*-
"""The flat Hebrew text format.

The round-trip test is the important one: every example must survive
JSON -> text -> JSON -> composed filing unchanged. That is what lets the app
offer "load an example" and lets a case-management system generate text instead
of JSON without losing anything.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import courtreq  # noqa: E402
from courtreq import textspec  # noqa: E402
from courtreq.models import Spec, validate  # noqa: E402

EXAMPLES = sorted((ROOT / "examples").glob("*.json"))
IDS = [p.stem for p in EXAMPLES]


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_round_trip_preserves_the_filing(path):
    original = json.loads(path.read_text(encoding="utf-8"))
    reparsed, problems = textspec.parse(textspec.to_text(original))
    assert problems == []
    assert courtreq.preview(courtreq.load(reparsed), body_only=True) == (
        courtreq.preview(courtreq.load(original), body_only=True)
    )


def test_the_published_template_parses_and_composes():
    """The template on the integration page must be valid input."""
    spec_dict, problems = textspec.parse(textspec.TEXT_TEMPLATE)
    assert problems == []
    errors, _ = validate(Spec.from_dict(spec_dict))
    assert errors == []
    assert courtreq.preview(courtreq.load(spec_dict), body_only=True)


def test_minimal_input():
    text = "\n".join([
        "בית משפט: בבית המשפט השלום, ברמלה",
        'תיק: ת"פ 1234-01-25',
        "לקוח: ישראל ישראלי (זכר)",
        'עו"ד: טליה גרידיש',
        "סוג: פטור מהתייצבות",
        "דיון: 1.2.2026",
        "נימוק: רפואי",
    ])
    spec_dict, problems = textspec.parse(text)
    assert problems == []
    errors, _ = validate(Spec.from_dict(spec_dict))
    assert errors == []
    body = courtreq.preview(courtreq.load(spec_dict), body_only=True)
    assert "בקשה לפטור מהתייצבות" in body
    assert "המבקש" in body


def test_gender_and_role_come_from_the_key_and_the_parenthesis():
    spec, _ = textspec.parse("נאשמת: פלונית (נקבה)")
    assert spec["case"]["client"] == {
        "name": "פלונית", "gender": "f", "role": "defendant"
    }


def test_docket_splits_type_from_number():
    spec, _ = textspec.parse('תיק: ת"פ 11111-01-25')
    assert spec["case"]["docket"] == {"type": 'ת"פ', "number": "11111-01-25"}


def test_counsel_licence_is_pulled_out_of_the_name():
    spec, _ = textspec.parse('עו"ד: טליה גרידיש, מ.ר. 27517')
    assert spec["case"]["counsel"]["name"] == "טליה גרידיש"
    assert spec["case"]["counsel"]["license"] == "27517"


def test_hearing_line_carries_date_time_and_kind():
    spec, _ = textspec.parse("דיון: 20.10.2025 בשעה 12:00, טיעונים לעונש")
    assert spec["request"]["hearing"] == {
        "date": "20.10.2025", "time": "12:00", "kind": "טיעונים לעונש"
    }


def test_hearing_line_with_only_a_kind():
    spec, _ = textspec.parse("דיון: גישור")
    assert spec["request"]["hearing"] == {"kind": "גישור"}


def test_background_marker_expands_to_the_hearing_sentence():
    spec, _ = textspec.parse("רקע:\n- [דיון]\n- 1.1.2026 קרה משהו")
    assert spec["request"]["background"] == [
        {"ref": "hearing"},
        {"date": "1.1.2026", "text": "קרה משהו"},
    ]


def test_reason_splits_category_from_free_text():
    spec, _ = textspec.parse("נימוק: רפואי — המבקשת מאושפזת")
    assert spec["request"]["reason"] == {
        "category": "medical", "details": "המבקשת מאושפזת"
    }


def test_dates_accept_a_list_or_a_pipe_separated_line():
    listed, _ = textspec.parse("מועדים:\n- 1.12.2025 מ-11:30\n- 8.12.2025")
    inline, _ = textspec.parse("מועדים: 1.12.2025 מ-11:30 | 8.12.2025")
    assert listed["request"]["proposed_dates"] == inline["request"]["proposed_dates"]
    assert listed["request"]["proposed_dates"][0] == {
        "date": "1.12.2025", "from_time": "11:30"
    }


def test_consent_resolves_the_position_and_the_name():
    spec, _ = textspec.parse("הסכמה: מסכים — אבי בר")
    assert spec["request"]["consent"] == {
        "status": "agreed", "counsel_name": "אבי בר"
    }


def test_yes_flags():
    spec, _ = textspec.parse("דחוף: כן\nבהסכמה: לא")
    assert spec["request"]["modifiers"] == {"urgent": True, "agreed": False}


def test_comments_and_blank_lines_are_ignored():
    spec, problems = textspec.parse("# הערה\n\nלקוח: פלוני (זכר)\n\n# עוד הערה")
    assert problems == []
    assert spec["case"]["client"]["name"] == "פלוני"


# ---------------------------------------------------------------------------
# a typo must be reported, never silently dropped
# ---------------------------------------------------------------------------


def test_unknown_key_is_reported():
    _, problems = textspec.parse("בית משפתט: משהו")
    assert problems and "בית משפתט" in problems[0]


def test_line_without_a_colon_is_reported():
    _, problems = textspec.parse("שורה בלי נקודתיים")
    assert problems and "נקודתיים" in problems[0]


def test_orphan_list_item_is_reported():
    _, problems = textspec.parse("- פריט בלי כותרת")
    assert problems and "כותרת" in problems[0]


def test_unknown_vocabulary_word_is_reported():
    _, problems = textspec.parse("סוג: בקשה שלא קיימת")
    assert problems and "סוג בקשה" in problems[0]


def test_problems_carry_the_line_number():
    _, problems = textspec.parse("לקוח: פלוני\nשדה דמיוני: x")
    assert problems and problems[0].startswith("שורה 2")


def test_contract_matches_the_live_vocabularies():
    contract = textspec.contract()
    assert set(contract["vocabularies"]["נימוק"]) == set(textspec.REASON_WORDS)
    assert set(contract["vocabularies"]["הסכמה"]) == set(textspec.CONSENT_WORDS)
    assert len(contract["fields"]) == len(textspec.FIELD_HELP)
    assert {e["path"] for e in contract["endpoints"]} >= {"/app/compose", "/app/docx"}
