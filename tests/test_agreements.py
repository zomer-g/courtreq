# -*- coding: utf-8 -*-
"""Powers of attorney and fee agreements.

The reproduction tests are the important ones: each rebuilds an agreement the
office actually signed, so a wording change shows up as a diff rather than
going out to a client unnoticed.
"""

import re
import sys
import zipfile
from io import BytesIO
from pathlib import Path
from xml.dom.minidom import parseString

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from courtreq import agreements as ag  # noqa: E402
from courtreq import formspec  # noqa: E402
from courtreq.ooxml import write_agreement_docx  # noqa: E402

TALIA = {"name": "טליה גרידיש", "gender": "f", "license": "27517"}
GUY = {"name": "גיא זומר", "gender": "m", "license": "12345"}


def body(document_type, data):
    return ag.preview_text(ag.compose(document_type, data))


# ---------------------------------------------------------------------------
# power of attorney
# ---------------------------------------------------------------------------


def test_full_scope_has_every_clause():
    assert len(ag.poa_clauses("full")) == len(ag.POA_CLAUSES)


def test_short_scope_drops_the_registrar_powers():
    short = ag.poa_clauses("short")
    assert len(short) == len(ag.POA_CLAUSES) - 3
    joined = " ".join(short)
    for dropped in ("לשכת רישום מקרקעין", "רשם החברות", "פטנט"):
        assert dropped not in joined
    # and keeps the ones that matter for litigation
    assert any("בתי המשפט" in clause for clause in short)
    assert any("להעביר ייפוי כוח זה" in clause for clause in short)


def test_scope_choice_is_independent_of_the_lawyer():
    """Either lawyer can issue either scope — the two are unrelated."""
    for counsel in (TALIA, GUY):
        for scope in ("full", "short"):
            text = body("power_of_attorney", {"scope": scope, "counsel": counsel})
            assert "ייפוי כוח" in text


def test_gender_inflects_the_appointment_and_the_confirmation():
    female = body("power_of_attorney", {"counsel": TALIA})
    male = body("power_of_attorney", {"counsel": GUY})
    assert "מי מטעמה" in female and "הנני מאשרת" in female
    assert "מי מטעמו" in male and "הנני מאשר " in male
    assert "מטעמו" not in female and "מטעמה" not in male


def test_confirmation_block_can_be_dropped():
    with_block = body("power_of_attorney", {"counsel": GUY, "confirm_signature": True})
    without = body("power_of_attorney", {"counsel": GUY, "confirm_signature": False})
    assert "חתימת מרשי" in with_block
    assert "חתימת מרשי" not in without


def test_empty_fields_print_as_rules():
    text = body("power_of_attorney", {"counsel": TALIA})
    assert ag.RULE_MEDIUM in text or ag.RULE_LONG in text
    assert "אני הח\"מ " + ag.RULE_MEDIUM in text


def test_filled_fields_replace_the_rules():
    text = body("power_of_attorney", {
        "counsel": TALIA, "client_name": "פלונית", "client_id": "012345678",
        "matter": 'ת"פ 1-1-25', "date": "1.1.2026",
    })
    assert "אני הח\"מ פלונית ת\"ז 012345678" in text
    assert 'בעניין: ת"פ 1-1-25' in text
    assert "היום 1.1.2026" in text
    assert ag.RULE_LONG not in text


# ---------------------------------------------------------------------------
# fee agreement
# ---------------------------------------------------------------------------

# I:\Shared drives\משרד\ניסים ביטון\הסכם שכט.docx
COHEN = {
    "client_name": "ניסים ביטון", "client_id": "111111111",
    "matter": "בקשה לסגירת תיק חקירה וליווי, מול היחידה החוקרת ומול הפרקליטות, "
              "פל\"א 100002/26",
    "amount": 30000, "vat": "plus",
    "payments": [
        {"amount": 20000, "when": "במועד החתימה על הסכם זה"},
        {"amount": 10000, "installments": 7, "first_date": "22.8.2026"},
    ],
    "services": "איסוף החומר הרלוונטי, ניסוח בקשה מתאימה ועמידה בקשר עם הגורמים "
                "הרלוונטיים",
    "scope_context": "בקשה לסגירת התיק",
    "counsel": TALIA,
}

# I:\Shared drives\משרד\רונית פרץ\שכט פרץ.docx — one payment, no schedule
ATZMON = {
    "client_name": "רונית פרץ", "client_id": "222222222",
    "matter": "בקשה לסגירת תיק ובעילה של חוסר אשמה מול תחנת חיפה",
    "amount": 10000, "vat": "plus",
    "payments": [{"amount": 10000, "when": "במועד החתימה על הסכם זה"}],
    "services": "איסוף החומר הרלוונטי, ניסוח בקשה מתאימה ועמידה בקשר עם הגורם "
                "הרלוונטי",
    "counsel": TALIA,
}

# I:\Shared drives\משרד\איתן שמש\הסכם טרחה.docx — a flat fee, no schedule at all
HAREL = {
    "client_name": "איתן שמש", "client_id": "333333333",
    "matter": "ליווי בחקירה מול תחנת שדות, לרבות הגשת בקשה לסגירת תיק",
    "amount": 18500, "vat": "plus", "payments": [],
    "services": "ליווי בחקירה מול תחנת שדות, ככל ויידרש",
    "counsel": TALIA,
}


def test_reproduces_the_cohen_agreement():
    text = body("fee_agreement", COHEN)
    assert "בין : ניסים ביטון" in text
    assert "ת.ז: 111111111" in text
    assert "לשכור את שירותיה של עו\"ד טליה גרידיש" in text
    assert "שכר הטרחה יעמוד על 30,000 ₪ בתוספת מע\"מ כדין (סה\"כ 35,400 ₪)" in text
    assert "העברת סך של 20,000 ₪ בתוספת מע\"מ כדין (סה\"כ 23,600 ₪) " \
           "במועד החתימה על הסכם זה." in text
    assert "היתרה, בסך של 10,000 ₪" in text
    assert "ב-7 תשלומים שווים ורצופים החל מיום 22.8.2026 ובכל אותו יום בחודש העוקב" in text
    assert "במסגרת בקשה לסגירת התיק" in text
    assert ag.NO_GUARANTEE in text
    for clause in ag.FEE_EXCLUSIONS:
        assert clause in text


def test_single_payment_folds_into_the_sentence():
    text = body("fee_agreement", ATZMON)
    assert "וישולם במועד החתימה על הסכם זה." in text
    assert "וישולם באופן הבא" not in text
    assert "היתרה" not in text


def test_no_schedule_states_only_the_total():
    text = body("fee_agreement", HAREL)
    assert "וישולם באופן הבא" not in text
    assert "היתרה" not in text


def test_gross_total_can_be_hidden():
    """איתן שמש's agreement states the net only; the others show both."""
    shown = body("fee_agreement", HAREL)
    hidden = body("fee_agreement", dict(HAREL, show_gross=False))
    assert "21,830" in shown
    assert "שכר הטרחה יעמוד על 18,500 ₪ בתוספת מע\"מ כדין." in hidden
    assert "סה\"כ" not in hidden


def test_vat_included_omits_the_gross():
    text = body("fee_agreement", dict(HAREL, vat="included"))
    assert "11,000" not in text
    assert "כולל מע\"מ כדין" in text
    assert "סה\"כ" not in text


def test_vat_arithmetic():
    assert ag.with_vat(10000) == 11800
    assert ag.with_vat(30000) == 35400
    assert ag.with_vat(None) is None


def test_money_formatting():
    assert ag.money(30000) == "30,000 ₪"
    assert ag.money(18500, 'ש"ח') == '18,500 ש"ח'
    assert ag.money(None) == ag.RULE_SHORT


def test_recital_follows_the_signing_lawyer_gender():
    assert "שירותיה של" in body("fee_agreement", dict(HAREL, counsel=TALIA))
    assert "שירותיו של" in body("fee_agreement", dict(HAREL, counsel=GUY))


def test_scope_context_defaults_to_the_matter():
    text = body("fee_agreement", dict(HAREL))
    assert "במסגרת " + HAREL["matter"] in text


def test_extra_clauses_are_appended():
    text = body("fee_agreement", dict(HAREL, extra_clauses=["סעיף נוסף לבדיקה."]))
    assert "סעיף נוסף לבדיקה." in text


# ---------------------------------------------------------------------------
# validation
# ---------------------------------------------------------------------------


def test_a_signing_lawyer_is_required():
    errors, _ = ag.validate("power_of_attorney", {"counsel": {}})
    assert any("עורך דין" in e for e in errors)


def test_blank_client_only_warns():
    errors, warnings = ag.validate("power_of_attorney", {"counsel": TALIA})
    assert errors == []
    assert any("שם המיוצג" in w for w in warnings)


# ---------------------------------------------------------------------------
# more than one client
# ---------------------------------------------------------------------------

TWO = [{"name": "ראובן כהן", "id": "111111111"},
       {"name": "שמעון לוי", "id": "222222222"}]


def test_poa_moves_to_plural_first_person():
    text = body("power_of_attorney", {"clients": TWO, "counsel": TALIA, "matter": 'ת"פ 1'})
    # the appointment
    assert "אנו הח\"מ ראובן כהן ת\"ז 111111111 ושמעון לוי ת\"ז 222222222 ממנים בזה" in text
    assert "להיות באי כחנו שלנו בעניין" in text
    # inside the clauses
    assert "בשמנו ובמקומנו" in text
    assert "שבדק אותנו" in text
    assert "בא כחנו" in text
    assert "מאשרים את מעשיו" in text
    # the closing and confirmation
    assert "ולראיה באנו על החתום" in text
    assert "את חתימות מרשיי הנ\"ל" in text
    # no singular leftovers from the first person
    for singular in ("אני הח\"מ", "בשמי ", "בא כחי ", "אותי ", "חתימת מרשי"):
        assert singular not in text, singular


def test_poa_singular_is_unchanged_by_the_plural_path():
    text = body("power_of_attorney", {
        "clients": [{"name": "פלוני", "id": "1"}], "counsel": TALIA})
    assert "אני הח\"מ פלוני" in text
    assert "באי כחי שלי" in text
    assert "בשמי ובמקומי" in text
    assert "חתימת מרשי" in text
    assert "אנו הח\"מ" not in text


def test_poa_has_a_signature_rule_per_client():
    text = body("power_of_attorney", {"clients": TWO, "counsel": TALIA,
                                      "confirm_signature": False})
    # a standalone rule line for each client's signature
    standalone = [ln for ln in text.splitlines() if ln.strip() == ag.RULE_MEDIUM]
    assert len(standalone) == 2


def test_fee_moves_to_plural():
    text = body("fee_agreement", {"clients": TWO, "counsel": TALIA,
                                  "matter": "בקשה לסגירת תיק", "amount": 20000})
    assert "בין : ראובן כהן, ת.ז 111111111" in text
    assert "שמעון לוי, ת.ז 222222222" in text
    assert "(להלן: המזמינים)" in text
    assert "הואיל והמזמינים מבקשים לשכור" in text
    assert "הובהר למזמינים" in text
    assert text.rstrip().endswith("הלקוחות")
    assert "המזמין מבקש" not in text


def test_fee_single_client_keeps_the_original_layout():
    text = body("fee_agreement", dict(ATZMON))
    assert "(להלן: המזמין)" in text
    assert "ת.ז: 222222222" in text          # own line, as in the signed form
    assert "המזמינים" not in text
    assert text.rstrip().endswith("הלקוח")


def test_filename_marks_multiple_clients():
    poa = ag.compose("power_of_attorney", {"clients": TWO, "counsel": TALIA})
    assert poa["filename"].startswith("ייפוי כוח ראובן כהן ואח'")


def test_a_client_missing_a_name_warns():
    _, warnings = ag.validate("fee_agreement", {
        "counsel": TALIA, "clients": [{"name": "פלוני", "id": "1"}, {"name": "", "id": "2"}]})
    assert any("אחד המיוצגים בלי שם" in w for w in warnings)


def test_unknown_document_type():
    errors, _ = ag.validate("nope", {})
    assert errors


def test_unknown_poa_scope_is_an_error():
    errors, _ = ag.validate("power_of_attorney", {"counsel": TALIA, "scope": "wat"})
    assert any("היקף" in e for e in errors)


def test_payments_that_do_not_add_up_warn():
    _, warnings = ag.validate("fee_agreement", dict(
        COHEN, payments=[{"amount": 20000, "when": "x"}, {"amount": 5000, "when": "y"}]))
    assert any("אינו שווה" in w for w in warnings)


def test_installments_without_a_first_date_warn():
    _, warnings = ag.validate("fee_agreement", dict(
        COHEN, payments=[{"amount": 30000, "installments": 6}]))
    assert any("מועד התשלום הראשון" in w for w in warnings)


def test_compose_rejects_an_unknown_type():
    with pytest.raises(ValueError):
        ag.compose("nope", {})


# ---------------------------------------------------------------------------
# the .docx
# ---------------------------------------------------------------------------

CASES = [("power_of_attorney", {"counsel": TALIA, "scope": "full"}),
         ("power_of_attorney", {"counsel": GUY, "scope": "short"}),
         ("fee_agreement", COHEN),
         ("fee_agreement", HAREL)]
IDS = ["poa-full", "poa-short", "fee-schedule", "fee-flat"]


@pytest.fixture(params=CASES, ids=IDS)
def packaged(request):
    document_type, data = request.param
    composed = ag.compose(document_type, data)
    return composed, write_agreement_docx(composed)


def parts(data):
    with zipfile.ZipFile(BytesIO(data)) as archive:
        return {name: archive.read(name).decode("utf-8") for name in archive.namelist()}


def test_every_part_is_well_formed(packaged):
    for xml in parts(packaged[1]).values():
        parseString(xml.encode("utf-8"))


def test_opens_with_a_real_ooxml_consumer(packaged):
    docx = pytest.importorskip("docx")
    document = docx.Document(BytesIO(packaged[1]))
    assert len(document.paragraphs) > 5


def test_font_and_rtl(packaged):
    doc = parts(packaged[1])["word/document.xml"]
    assert set(re.findall(r'<w:rFonts[^>]*w:cs="([^"]+)"', doc)) == {"David"}
    runs = re.findall(r"<w:r><w:rPr>.*?</w:rPr>", doc)
    assert runs and all("<w:rtl/>" in run for run in runs)
    assert "<w:bidi/>" in doc


def test_page_uses_the_agreement_margins(packaged):
    doc = parts(packaged[1])["word/document.xml"]
    sect = re.search(r"<w:sectPr>.*?</w:sectPr>", doc, re.S).group(0)
    assert 'w:right="1800"' in sect and 'w:left="1800"' in sect
    assert 'w:w="11906"' in sect


def test_title_size_matches_the_source_form(packaged):
    composed, data = packaged
    doc = parts(data)["word/document.xml"]
    expected = "40" if composed["title"] == "ייפוי כוח" else "32"
    assert '<w:sz w:val="%s"/>' % expected in doc


def test_clauses_are_numbered(packaged):
    composed, data = packaged
    doc = parts(data)["word/document.xml"]
    numbered = sum(1 for line in composed["lines"] if line.kind == "numbered")
    assert doc.count('<w:numId w:val="2"/>') == numbered


def test_only_the_fee_agreement_has_a_signature_row():
    poa = ag.compose("power_of_attorney", {"counsel": TALIA})
    fee = ag.compose("fee_agreement", HAREL)
    assert poa["signature_row"] is None
    assert fee["signature_row"] == ['עו"ד טליה גרידיש', "הלקוח"]


def test_filenames_follow_the_office_convention():
    poa = ag.compose("power_of_attorney", {"counsel": TALIA, "client_name": "פלוני",
                                           "date": "1.2.2026"})
    assert poa["filename"] == "ייפוי כוח פלוני 01022026.docx"
    fee = ag.compose("fee_agreement", dict(HAREL, date="3.4.2026"))
    assert fee["filename"] == "הסכם שכר טרחה איתן שמש 03042026.docx"


# ---------------------------------------------------------------------------
# form definitions
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("document_type", ag.DOCUMENT_TYPES)
def test_each_family_has_a_form(document_type):
    sections = formspec.agreement_form_for(document_type)
    assert sections and all(section["controls"] for section in sections)


def test_form_paths_are_real_fields():
    known = {
        "power_of_attorney": set(ag.PowerOfAttorney().__dict__),
        "fee_agreement": set(ag.FeeAgreement().__dict__),
    }
    for document_type, fields in known.items():
        for section in formspec.agreement_form_for(document_type):
            for control in section["controls"]:
                paths = [control["path"]] if control.get("path") else []
                paths += [option["value"] for option in control.get("options", [])
                          if control["kind"] == "flags"]
                for path in paths:
                    assert path.split(".")[0] in fields, (document_type, path)


def test_all_agreement_forms_bundles_the_options():
    payload = formspec.all_agreement_forms()
    assert [entry["name"] for entry in payload["types"]] == list(ag.DOCUMENT_TYPES)
    assert {"scope", "vat", "currency", "timings"} <= set(payload["options"])
