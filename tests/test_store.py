# -*- coding: utf-8 -*-
"""Case library, lawyer registry, form definitions and filing import.

Every test runs against a temp directory, never the real ``~/.courtreq`` — a
test run must not touch the actual case list.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from courtreq import caseimport, formspec, store  # noqa: E402
from courtreq.models import REQUEST_TYPES  # noqa: E402


@pytest.fixture(autouse=True)
def temp_store(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(store, "CASES_FILE", tmp_path / "cases.json")
    monkeypatch.setattr(store, "LAWYERS_FILE", tmp_path / "lawyers.json")
    return tmp_path


CASE = {
    "court": {"name": "בבית המשפט השלום", "city_line": "ברמלה/ראשון לציון"},
    "docket": {"type": 'ת"פ', "number": "11111-01-25"},
    "client": {"name": "מרים לוי", "gender": "f", "role": "applicant"},
    "opponent": {"label": "המשיבה", "name": "מדינת ישראל"},
}


# ---------------------------------------------------------------- lawyers


def test_lawyers_are_seeded_once():
    first = store.list_lawyers()
    assert [entry["name"] for entry in first] == ["גיא זומר", "טליה גרידיש"]
    assert [entry["gender"] for entry in first] == ["m", "f"]
    # a second read must not re-seed or duplicate
    assert [entry["id"] for entry in store.list_lawyers()] == [e["id"] for e in first]


def test_add_edit_and_delete_a_lawyer():
    added = store.save_lawyer({"name": "עו״ד חדש", "gender": "f", "license": "12345"})
    assert added["id"] and added["license"] == "12345"

    edited = store.save_lawyer({"name": "עו״ד חדש", "gender": "m"}, lawyer_id=added["id"])
    assert edited["gender"] == "m" and edited["license"] == ""

    store.delete_lawyer(added["id"])
    assert added["id"] not in [entry["id"] for entry in store.list_lawyers()]


def test_lawyer_needs_a_name():
    with pytest.raises(ValueError):
        store.save_lawyer({"name": "  ", "gender": "m"})


def test_deleting_a_missing_lawyer_raises():
    with pytest.raises(store.NotFound):
        store.delete_lawyer("nope")


# ------------------------------------------------------------------ cases


def test_save_and_list_cases():
    saved = store.save_case(CASE)
    assert saved["label"] == 'מרים לוי — ת"פ 11111-01-25'
    assert [entry["id"] for entry in store.list_cases()] == [saved["id"]]


def test_update_keeps_the_id_and_refreshes_the_label():
    saved = store.save_case(CASE)
    changed = json.loads(json.dumps(CASE))
    changed["client"]["name"] = "שם אחר"
    updated = store.save_case(changed, case_id=saved["id"])
    assert updated["id"] == saved["id"]
    assert updated["label"].startswith("שם אחר")


def test_cases_are_listed_most_recent_first():
    first = store.save_case(CASE)
    second = store.save_case(dict(CASE, docket={"type": 'ת"פ', "number": "1-1-25"}))
    assert store.list_cases()[0]["id"] == second["id"]
    store.save_case(CASE, case_id=first["id"])
    assert store.list_cases()[0]["id"] == first["id"]


def test_resolve_case_merges_the_chosen_lawyer():
    lawyer = [x for x in store.list_lawyers() if x["name"] == "טליה גרידיש"][0]
    store.save_lawyer({"name": "טליה גרידיש", "gender": "f", "license": "27517",
                       "phone": "052-3307111"}, lawyer_id=lawyer["id"])
    saved = store.save_case(CASE, lawyer_id=lawyer["id"])

    resolved = store.resolve_case(saved["id"])
    assert resolved["counsel"]["name"] == "טליה גרידיש"
    assert resolved["counsel"]["gender"] == "f"
    assert resolved["counsel"]["license"] == "27517"


def test_resolve_survives_a_deleted_lawyer():
    lawyer = store.save_lawyer({"name": "זמני", "gender": "m"})
    saved = store.save_case(CASE, lawyer_id=lawyer["id"])
    store.delete_lawyer(lawyer["id"])
    assert store.resolve_case(saved["id"])["docket"]["number"] == "11111-01-25"


def test_resolve_returns_a_copy():
    saved = store.save_case(CASE)
    resolved = store.resolve_case(saved["id"])
    resolved["docket"]["number"] = "changed"
    assert store.get_case(saved["id"])["case"]["docket"]["number"] == "11111-01-25"


def test_delete_case():
    saved = store.save_case(CASE)
    store.delete_case(saved["id"])
    assert store.list_cases() == []
    with pytest.raises(store.NotFound):
        store.delete_case(saved["id"])


def test_a_corrupt_file_is_set_aside_rather_than_crashing(temp_store):
    store.save_case(CASE)
    store.CASES_FILE.write_text("{ this is not json", encoding="utf-8")
    assert store.list_cases() == []
    assert (temp_store / "cases.json.broken").exists()


def test_writes_are_atomic(temp_store):
    store.save_case(CASE)
    assert not list(temp_store.glob("*.tmp"))


# ------------------------------------------------------------- form specs


@pytest.mark.parametrize("request_type", REQUEST_TYPES)
def test_every_request_type_has_a_form(request_type):
    sections = formspec.form_for(request_type)
    assert sections
    for section in sections:
        assert section["title"]
        assert section["controls"]


def test_form_paths_are_real_request_fields():
    """A typo in a path would write into a field the engine ignores."""
    from courtreq.models import Request

    known = set(Request().__dict__)
    for request_type in REQUEST_TYPES:
        for section in formspec.form_for(request_type):
            for control in section["controls"]:
                paths = [control["path"]] if control.get("path") else []
                paths += [option["value"] for option in control.get("options", [])
                          if control["kind"] == "flags"]
                for path in paths:
                    assert path.split(".")[0] in known, (request_type, path)


def test_required_fields_match_the_validator():
    """Whatever validate() insists on must be marked required in the form."""
    required = {
        "postpone_hearing": "hearing.date",
        "change_hearing_time": "hearing.new_time",
        "extension_of_time": "deadline",
    }
    for request_type, path in required.items():
        controls = [control
                    for section in formspec.form_for(request_type)
                    for control in section["controls"]]
        match = [control for control in controls if control.get("path") == path]
        assert match and match[0].get("required"), (request_type, path)


def test_all_forms_bundles_the_option_lists():
    payload = formspec.all_forms()
    assert len(payload["types"]) == len(REQUEST_TYPES)
    assert {"gender", "role", "reason", "consent", "hearing_kind"} <= set(payload["options"])


# ------------------------------------------------------------ case import


def test_import_from_pasted_text():
    text = "\n".join([
        'בבית המשפט השלום\tת"פ 11111-01-25',
        "ברמלה/ראשון לציון",
        "המבקשת:\tמרים לוי",
        'ע"י ב"כ עו"ד טליה גרידיש, מ.ר. 27517',
        "מרח' דרך מאיר וייסגל 2, פארק המדע רחובות",
        "טל': 052-3307111",
        "פקס': 0773179346",
        "נגד",
        "המשיבה:\tמדינת ישראל",
    ])
    case, notes = caseimport.parse_filing(text)
    assert case["court"]["name"] == "בבית המשפט השלום"
    assert case["court"]["city_line"] == "ברמלה/ראשון לציון"
    assert case["docket"] == {"type": 'ת"פ', "number": "11111-01-25"}
    assert case["client"]["name"] == "מרים לוי"
    assert case["client"]["gender"] == "f"
    assert case["counsel"]["name"] == "טליה גרידיש"
    assert case["counsel"]["license"] == "27517"
    assert any("מגדר" in note for note in notes)


def test_import_reads_the_trailing_role_layout():
    text = "\n".join([
        'בית המשפט השלום באר שבע\tת"פ 22222-02-20',
        "כב' השו' נ. אלמן",
        "סאמי חורי מבקש",
        'ע"י ב"כ עוה"ד טליה גרידיש (נאשם 2)',
        "נגד -",
        "מדינת ישראל משיבה",
        'ע"י ב"כ עוה"ד משה סגל',
    ])
    case, _ = caseimport.parse_filing(text)
    assert case["client"]["name"] == "סאמי חורי"
    assert case["client"]["defendant_index"] == "נאשם 2"
    assert case["court"]["judge"] == "נ. אלמן"
    assert case["opponent"]["counsel"] == "משה סגל"


def test_import_reports_what_it_could_not_find():
    _, notes = caseimport.parse_filing("שורה אחת בלי שום פרט")
    assert any("בית המשפט" in note for note in notes)
    assert any("מספר התיק" in note for note in notes)


def test_import_never_carries_the_request_over():
    """Only the case block travels — a stale hearing date must not follow."""
    text = "\n".join([
        'בבית המשפט השלום\tת"פ 1-1-25',
        "המבקש:\tפלוני",
        'ע"י ב"כ עו"ד טליה גרידיש',
        "בית המשפט הנכבד קבע דיון ליום 1.1.2020.",
    ])
    case, _ = caseimport.parse_filing(text)
    assert "request" not in case
    assert "1.1.2020" not in json.dumps(case, ensure_ascii=False)


def test_import_rejects_a_non_docx(tmp_path):
    other = tmp_path / "x.txt"
    other.write_text("hello", encoding="utf-8")
    with pytest.raises(ValueError):
        caseimport.parse_docx(other)


def test_import_missing_file():
    with pytest.raises(FileNotFoundError):
        caseimport.parse_docx("no-such-file.docx")


def test_import_round_trips_a_generated_filing(tmp_path):
    """A filing this project produced must import back into the same case."""
    import courtreq

    spec = courtreq.load(json.loads(
        (ROOT / "examples" / "exempt_medical.json").read_text(encoding="utf-8")))
    target = tmp_path / "filing.docx"
    target.write_bytes(courtreq.build_docx(spec))

    case, _ = caseimport.parse_docx(target)
    assert case["docket"]["number"] == "11111-01-25"
    assert case["client"]["name"] == "מרים לוי"
    assert case["client"]["gender"] == "f"
    assert case["counsel"]["name"] == "טליה גרידיש"
    assert case["counsel"]["license"] == "27517"
