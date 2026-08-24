# -*- coding: utf-8 -*-
"""HTTP API tests."""

import json
import sys
from pathlib import Path
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

fastapi_testclient = pytest.importorskip("fastapi.testclient")

import courtreq  # noqa: E402
from courtreq.api import app  # noqa: E402

# base_url is loopback so the local-only guard (Host / Origin check) admits it,
# exactly as a browser on 127.0.0.1 would.
client = fastapi_testclient.TestClient(app, base_url="http://127.0.0.1:8931")

EXAMPLE = json.loads(
    (ROOT / "examples" / "postpone_agreed.json").read_text(encoding="utf-8")
)


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_request_types_lists_the_taxonomy():
    data = client.get("/request-types").json()
    names = [t["name"] for t in data["request_types"]]
    assert "postpone_hearing" in names and "exempt_appearance" in names
    assert data["consent_statuses"] and data["reason_categories"]


def test_render_text_matches_the_library():
    response = client.post("/render/text?body_only=true", json=EXAMPLE)
    assert response.status_code == 200
    expected = courtreq.preview(courtreq.load(EXAMPLE), body_only=True)
    assert response.text == expected


def test_render_docx_returns_a_named_document():
    response = client.post("/render/docx", json=EXAMPLE)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument"
    )
    filename = unquote(response.headers["content-disposition"].split("''", 1)[1])
    assert filename == courtreq.compose(courtreq.load(EXAMPLE)).filename
    assert response.content[:2] == b"PK"


def test_render_docx_is_identical_to_the_cli_output():
    response = client.post("/render/docx", json=EXAMPLE)
    assert response.content == courtreq.build_docx(courtreq.load(EXAMPLE))


def test_render_gdocs_payload_shape():
    payload = client.post("/render/gdocs", json=EXAMPLE).json()
    assert payload["title"]
    requests = payload["requests"]
    assert requests[0]["insertText"]["location"]["index"] == 1
    assert any("createParagraphBullets" in r for r in requests)
    assert all(
        r["updateParagraphStyle"]["paragraphStyle"]["direction"] == "RIGHT_TO_LEFT"
        for r in requests
        if "updateParagraphStyle" in r
    )


def test_invalid_input_returns_422_with_hebrew_errors():
    response = client.post("/render/docx", json={})
    assert response.status_code == 422
    errors = response.json()["detail"]["errors"]
    assert errors and any("מספר התיק" in e for e in errors)


def test_validate_endpoint_never_fails_the_request():
    response = client.post("/validate", json={})
    assert response.status_code == 200
    assert response.json()["valid"] is False

    response = client.post("/validate", json=EXAMPLE)
    assert response.json() == {"valid": True, "errors": [], "warnings": []}


def test_examples_are_listed_and_fetchable():
    names = client.get("/examples").json()
    assert "postpone_agreed" in names
    assert client.get("/examples/postpone_agreed").json()["case"]["docket"]["number"]


def test_example_lookup_rejects_traversal():
    assert client.get("/examples/..%2F..%2Fsetup").status_code in (404, 400)


# ---------------------------------------------------------------------------
# the local app
# ---------------------------------------------------------------------------

from courtreq import textspec  # noqa: E402

SAMPLE_TEXT = "\n".join([
    "בית משפט: בבית המשפט השלום, ברמלה/ראשון לציון",
    'תיק: ת"פ 11111-01-25',
    "לקוח: מרים לוי (נקבה)",
    'עו"ד: טליה גרידיש, מ.ר. 27517',
    "סוג: פטור מהתייצבות",
    "תאריך הגשה: 17.9.2025",
    "דיון: 18.9.2025, הקראה",
    "נימוק: רפואי — נכון לרגעים אלה מצויה המבקשת באשפוז",
])


def test_root_redirects_to_the_app():
    response = client.get("/", follow_redirects=False)
    assert response.status_code in (302, 307)
    assert response.headers["location"] == "/app/"


def test_app_page_is_served():
    body = client.get("/app/").text
    assert "מסמכי משרד" in body and "/app/app.js" in body


def test_static_assets_are_served():
    assert client.get("/app/app.js").status_code == 200
    assert client.get("/app/style.css").status_code == 200
    assert client.get("/app/theme.js").status_code == 200


def test_theme_toggle_is_present():
    body = client.get("/app/").text
    assert "btn-theme" in body            # the cycle button
    assert "courtreq-theme" in body       # the pre-paint script reads the store


def test_meta_drives_the_controls():
    data = client.get("/app/meta").json()
    assert len(data["request_types"]) == len(textspec.TYPE_LABELS)
    assert data["examples"] and data["fields"]
    assert set(data["google"]) >= {"libraries", "configured", "connected"}


def test_compose_from_text():
    data = client.post("/app/compose", json={"text": SAMPLE_TEXT}).json()
    assert data["errors"] == [] and data["problems"] == []
    assert data["document"]["title"] == "בקשה לפטור מהתייצבות"
    assert data["filename"] == "בקשה לפטור מהתייצבות 11111-01-25 17092025.docx"
    assert data["document"]["items"]


def test_compose_reports_problems_without_failing():
    response = client.post("/app/compose", json={"text": "שדה דמיוני: x"})
    assert response.status_code == 200
    data = response.json()
    assert data["document"] is None
    assert data["problems"] and data["errors"]


def test_compose_type_override_wins_over_the_text():
    data = client.post(
        "/app/compose", json={"text": SAMPLE_TEXT, "type": "obviate_hearing"}
    ).json()
    assert data["spec"]["request"]["type"] == "obviate_hearing"
    assert "ייתור" in data["document"]["title"]


def test_app_docx_matches_the_library_output():
    composed = client.post("/app/compose", json={"text": SAMPLE_TEXT}).json()
    response = client.post("/app/docx", json=composed["spec"])
    assert response.status_code == 200
    assert response.content == courtreq.build_docx(courtreq.load(composed["spec"]))


def test_example_is_served_as_text_and_parses_back():
    text = client.get("/app/example/exempt_medical").text
    spec, problems = textspec.parse(text)
    assert problems == []
    assert spec["case"]["docket"]["number"] == "11111-01-25"


def test_contract_is_self_consistent():
    contract = client.get("/app/contract").json()
    spec, problems = textspec.parse(contract["text"]["template"])
    assert problems == []
    assert client.post(
        "/app/compose", json={"text": contract["text"]["template"]}
    ).json()["errors"] == []


def test_gdoc_without_credentials_explains_itself():
    from courtreq import gdocs_upload

    if gdocs_upload.is_configured():
        pytest.skip("Google credentials are present on this machine")
    composed = client.post("/app/compose", json={"text": SAMPLE_TEXT}).json()
    response = client.post("/app/gdoc", json=composed["spec"])
    assert response.status_code == 503
    assert "credentials" in response.json()["detail"].lower() or \
           "הרשאות" in response.json()["detail"]


# ---------------------------------------------------------------------------
# case library, lawyers, and composing from a stored case
# ---------------------------------------------------------------------------

from courtreq import store  # noqa: E402

CASE_BLOCK = {
    "court": {"name": "בבית המשפט השלום", "city_line": "ברמלה/ראשון לציון"},
    "docket": {"type": 'ת"פ', "number": "11111-01-25"},
    "client": {"name": "מרים לוי", "gender": "f", "role": "applicant"},
    "opponent": {"label": "המשיבה", "name": "מדינת ישראל"},
}


@pytest.fixture
def temp_store(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(store, "CASES_FILE", tmp_path / "cases.json")
    monkeypatch.setattr(store, "LAWYERS_FILE", tmp_path / "lawyers.json")
    return tmp_path


def test_forms_endpoint_covers_every_type():
    data = client.get("/app/forms").json()
    from courtreq.models import REQUEST_TYPES
    assert [entry["name"] for entry in data["types"]] == list(REQUEST_TYPES)
    assert all(entry["label"] and entry["sections"] for entry in data["types"])


def test_case_crud(temp_store):
    created = client.post("/app/cases", json={"case": CASE_BLOCK}).json()
    assert created["id"]
    assert client.get("/app/cases").json()[0]["id"] == created["id"]
    assert client.get("/app/cases/" + created["id"]).json()["label"].startswith("מרים")

    changed = json.loads(json.dumps(CASE_BLOCK))
    changed["court"]["judge"] = "א. לביא"
    updated = client.put("/app/cases/" + created["id"], json={"case": changed}).json()
    assert updated["case"]["court"]["judge"] == "א. לביא"

    assert client.delete("/app/cases/" + created["id"]).json() == {"deleted": True}
    assert client.get("/app/cases").json() == []


def test_missing_case_is_404(temp_store):
    assert client.get("/app/cases/nope").status_code == 404
    assert client.delete("/app/cases/nope").status_code == 404


def test_import_route_is_not_shadowed_by_the_id_route(temp_store):
    """/app/cases/import must not be read as a case id."""
    response = client.post("/app/cases/import", json={"text": 'תיק: ת"פ 1-1-25'})
    assert response.status_code == 200
    assert "case" in response.json()


def test_import_reports_a_missing_file(temp_store):
    response = client.post("/app/cases/import", json={"path": "no-such.docx"})
    assert response.status_code == 404


def test_import_needs_something_to_read(temp_store):
    assert client.post("/app/cases/import", json={}).status_code == 422


def test_lawyer_crud(temp_store):
    seeded = client.get("/app/lawyers").json()
    assert [entry["name"] for entry in seeded] == ["גיא זומר", "טליה גרידיש"]

    added = client.post("/app/lawyers", json={"name": "עו״ד נוסף", "gender": "f"}).json()
    assert added["gender"] == "f"

    updated = client.put("/app/lawyers/" + added["id"],
                         json={"name": "עו״ד נוסף", "gender": "m",
                               "license": "999"}).json()
    assert updated["license"] == "999"
    assert client.delete("/app/lawyers/" + added["id"]).json() == {"deleted": True}


def test_lawyer_without_a_name_is_422(temp_store):
    assert client.post("/app/lawyers", json={"name": ""}).status_code == 422


def test_compose_from_a_stored_case(temp_store):
    talia = [x for x in client.get("/app/lawyers").json() if x["name"] == "טליה גרידיש"][0]
    client.put("/app/lawyers/" + talia["id"],
               json={"name": "טליה גרידיש", "gender": "f", "license": "27517"})
    created = client.post("/app/cases",
                          json={"case": CASE_BLOCK, "lawyer_id": talia["id"]}).json()

    result = client.post("/app/compose", json={
        "case_id": created["id"],
        "request": {
            "type": "postpone_hearing",
            "modifiers": {"urgent": True, "agreed": True},
            "hearing": {"date": "20.10.2025", "kind": "טיעונים לעונש"},
            "reason": {"category": "community_court"},
            "consent": {"status": "agreed", "counsel_name": "אבי בר"},
            "proposed_dates": [{"date": "1.12.2025", "from_time": "11:30"}],
        },
    }).json()

    assert result["errors"] == []
    assert result["document"]["title"] == "בקשה דחופה בהסכמה לדחיית דיון"
    # the lawyer chosen for the case drives the signature and the inflections
    assert result["document"]["signature_name"] == 'טליה גרידיש, עו"ד'
    assert result["document"]["signature_role"] == 'ב"כ המבקשת'
    assert result["spec"]["case"]["counsel"]["license"] == "27517"
    # the same input is offered back in the flat text format
    assert "בית משפט:" in result["text"]


def test_compose_without_a_case_says_so(temp_store):
    result = client.post("/app/compose", json={"request": {"type": "postpone_hearing"}}).json()
    assert result["document"] is None
    assert "לא נבחר תיק" in result["errors"][0]


def test_compose_with_a_deleted_case(temp_store):
    created = client.post("/app/cases", json={"case": CASE_BLOCK}).json()
    client.delete("/app/cases/" + created["id"])
    result = client.post("/app/compose", json={"case_id": created["id"], "request": {}}).json()
    assert result["document"] is None and result["errors"]


# ---------------------------------------------------------------------------
# powers of attorney and fee agreements
# ---------------------------------------------------------------------------


def test_agreement_forms_endpoint():
    from courtreq import agreements as ag
    data = client.get("/app/agreement/forms").json()
    assert [entry["name"] for entry in data["types"]] == list(ag.DOCUMENT_TYPES)


def test_agreement_compose_uses_the_chosen_lawyer(temp_store):
    talia = [x for x in client.get("/app/lawyers").json() if x["name"] == "טליה גרידיש"][0]
    client.put("/app/lawyers/" + talia["id"],
               json={"name": "טליה גרידיש", "gender": "f", "license": "27517"})

    result = client.post("/app/agreement/compose", json={
        "type": "power_of_attorney", "lawyer_id": talia["id"],
        "data": {"client_name": "פלונית", "scope": "full"},
    }).json()

    assert result["errors"] == []
    assert result["document"]["title"] == "ייפוי כוח"
    assert "מי מטעמה" in result["text"]
    assert result["filename"].startswith("ייפוי כוח פלונית")


def test_agreement_compose_without_a_lawyer_reports_it(temp_store):
    result = client.post("/app/agreement/compose", json={
        "type": "fee_agreement", "data": {},
    }).json()
    assert result["document"] is None
    assert any("עורך דין" in e for e in result["errors"])


def test_agreement_takes_the_client_from_a_picked_case(temp_store):
    guy = [x for x in client.get("/app/lawyers").json() if x["name"] == "גיא זומר"][0]
    created = client.post("/app/cases", json={"case": CASE_BLOCK}).json()

    result = client.post("/app/agreement/compose", json={
        "type": "power_of_attorney", "lawyer_id": guy["id"],
        "case_id": created["id"], "data": {"scope": "short"},
    }).json()
    assert result["errors"] == []
    assert "מרים לוי" in result["text"]
    assert "מי מטעמו" in result["text"]


def test_agreement_docx_downloads(temp_store):
    guy = [x for x in client.get("/app/lawyers").json() if x["name"] == "גיא זומר"][0]
    response = client.post("/app/agreement/docx", json={
        "type": "fee_agreement", "lawyer_id": guy["id"],
        "data": {"client_name": "פלוני", "amount": 10000},
    })
    assert response.status_code == 200
    assert response.content[:2] == b"PK"
    filename = unquote(response.headers["content-disposition"].split("''", 1)[1])
    assert filename.startswith("הסכם שכר טרחה פלוני")


def test_agreement_docx_rejects_an_invalid_payload(temp_store):
    response = client.post("/app/agreement/docx",
                           json={"type": "fee_agreement", "data": {}})
    assert response.status_code == 422
    assert response.json()["detail"]["errors"]


# ---------------------------------------------------------------------------
# PDF export (Word is mocked so the suite never launches it)
# ---------------------------------------------------------------------------

from courtreq import topdf  # noqa: E402


def test_agreement_pdf(temp_store, monkeypatch):
    captured = {}
    def fake(docx_bytes, **kw):
        captured["docx"] = docx_bytes
        return b"%PDF-1.7 fake"
    monkeypatch.setattr(topdf, "to_pdf", fake)

    guy = [x for x in client.get("/app/lawyers").json() if x["name"] == "גיא זומר"][0]
    response = client.post("/app/agreement/pdf", json={
        "type": "power_of_attorney", "lawyer_id": guy["id"],
        "data": {"client_name": "פלוני", "scope": "short"},
    })
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content == b"%PDF-1.7 fake"
    assert captured["docx"][:2] == b"PK"          # a real .docx went to the converter
    filename = unquote(response.headers["content-disposition"].split("''", 1)[1])
    assert filename.endswith(".pdf") and filename.startswith("ייפוי כוח פלוני")


def test_filing_pdf(temp_store, monkeypatch):
    monkeypatch.setattr(topdf, "to_pdf", lambda b, **k: b"%PDF-1.7 fake")
    composed = client.post("/app/compose", json={"text": SAMPLE_TEXT}).json()
    response = client.post("/app/pdf", json=composed["spec"])
    assert response.status_code == 200
    assert response.content[:4] == b"%PDF"
    filename = unquote(response.headers["content-disposition"].split("''", 1)[1])
    assert filename.endswith(".pdf")


def test_pdf_reports_a_missing_word(temp_store, monkeypatch):
    def boom(docx_bytes, **kw):
        raise topdf.PdfError("להמרת PDF נדרש Windows עם Word מותקן.")
    monkeypatch.setattr(topdf, "to_pdf", boom)

    guy = [x for x in client.get("/app/lawyers").json() if x["name"] == "גיא זומר"][0]
    response = client.post("/app/agreement/pdf", json={
        "type": "fee_agreement", "lawyer_id": guy["id"],
        "data": {"client_name": "פלוני", "amount": 10000},
    })
    assert response.status_code == 502
    assert "Word" in response.json()["detail"]


# --------------------------------------------------------------- local-only guard


def test_guard_allows_loopback_origin():
    r = client.get("/request-types", headers={"Origin": "http://127.0.0.1:8931"})
    assert r.status_code == 200


def test_guard_allows_localhost_origin():
    r = client.get("/request-types", headers={"Origin": "http://localhost:8931"})
    assert r.status_code == 200


def test_guard_rejects_cross_origin():
    r = client.post(
        "/render/text", json=EXAMPLE, headers={"Origin": "https://evil.example"}
    )
    assert r.status_code == 403


def test_guard_rejects_cross_origin_referer():
    r = client.post(
        "/render/text", json=EXAMPLE, headers={"Referer": "https://evil.example/x"}
    )
    assert r.status_code == 403


def test_guard_rejects_non_local_host():
    r = client.get("/request-types", headers={"Host": "evil.example"})
    assert r.status_code == 403


def test_guard_allows_no_origin():
    # curl / CLI / API clients send no Origin — must pass.
    r = client.post("/render/text", json=EXAMPLE)
    assert r.status_code == 200
