# -*- coding: utf-8 -*-
"""Powers of attorney and fee agreements.

The second and third document families. They share the office's fonts and the
lawyer registry with the court filings, but not their layout: no court header,
no parties block, and a two-column signature row at the foot.

Wording comes from the office's own forms:

    H:\\My Drive\\טפסים\\ייפוי כח.docx                      POA, short scope
    I:\\Shared drives\\משרד\\מנהלה\\ייפוי כח.docx            POA, full scope
    I:\\Shared drives\\משרד\\מנהלה\\תבנית הסכם טרחה.docx     fee agreement
    plus five signed fee agreements from client folders

Any field left empty renders as a blank rule, so the same template prints an
empty form to sign by hand or a filled one to send.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

VAT_RATE = 0.18          # confirmed against the signed agreements: 10,000 -> 11,800

DOCUMENT_TYPES = ("power_of_attorney", "fee_agreement")

# ---------------------------------------------------------------------------
# blank rules — an empty field prints as a line to fill in by hand
# ---------------------------------------------------------------------------

RULE_SHORT = "_" * 14
RULE_MEDIUM = "_" * 22
RULE_LONG = "_" * 60


def _or_rule(value: Optional[str], rule: str = RULE_MEDIUM) -> str:
    text = (value or "").strip()
    return text if text else rule


# ---------------------------------------------------------------------------
# multiple clients, and plural inflection
#
# Both documents are written in the client's first person ("אני הח"מ... בשמי...
# בא כחי") or refer to "המזמין". With more than one client every one of those
# has to move to the plural. ``_normalize_clients`` accepts either the new
# ``clients`` list or the old single ``client_name`` / ``client_id`` pair, so
# old callers keep working.
# ---------------------------------------------------------------------------


def _normalize_clients(data: Dict[str, Any]) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    for entry in data.get("clients") or []:
        if not isinstance(entry, dict):
            continue
        name = (entry.get("name") or "").strip()
        cid = (entry.get("id") or entry.get("client_id") or "").strip()
        if name or cid:
            out.append({"name": name, "id": cid})
    if out:
        return out
    # fall back to the single-client fields; keep one (possibly blank) entry so
    # an empty form still prints its fill-in rules
    return [{
        "name": (data.get("client_name") or "").strip(),
        "id": (data.get("client_id") or "").strip(),
    }]


def _join_vav(parts: List[str]) -> str:
    """``[a, b, c]`` -> ``a, b וc`` — the vav attaches to the last name."""
    parts = [p for p in parts if p]
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " ו" + parts[-1]


# singular first-person -> plural, applied to the fixed POA clauses when there
# is more than one client. Ordered so compounds are replaced before their parts.
_FIRST_PERSON_PLURAL = [
    ("בשמי ובמקומי", "בשמנו ובמקומנו"),
    ("שאני רשאי לקבלו", "שאנו רשאים לקבלו"),
    ("שבדק אותי", "שבדק אותנו"),
    ("מאשר את מעשיו", "מאשרים את מעשיו"),   # the client ratifies the attorney's acts
    ("בא כחי", "בא כחנו"),
    ("באי כחי", "באי כחנו"),
    ("בשמי", "בשמנו"),
    ("במקומי", "במקומנו"),
    ("אותי", "אותנו"),
]


def _to_plural(text: str) -> str:
    for singular, plural in _FIRST_PERSON_PLURAL:
        text = text.replace(singular, plural)
    return text


# ---------------------------------------------------------------------------
# power of attorney
# ---------------------------------------------------------------------------

# The full list, as in the מנהלה form. The short form is the same list with the
# registrar, land-registry and patent powers left out — see SHORT_CLAUSES.
POA_CLAUSES = [
    "לחתום על ולהגיש כל תביעה או תביעה שכנגד, ו/או כל בקשה, הגנה, התנגדות, בקשה "
    "למתן רשות לערער, ערעור, הודעה, טענה, תובענה או כל הליך אחר הנוגע או הנובע "
    "מההליך הנ\"ל יוצא מן הכלל. ומבלי לפגוע באמור גם להודות ו/או לכפור בשמי "
    "במשפטים פליליים.",

    "לחתום על ו/או לשלוח התראות נוטריוניות או אחרות, לדרוש הכרזת פשיטת רגל, או "
    "פרוק גוף משפטי ולעשות את כל הפעולות הקשורות והנובעות מהעניין הנ\"ל.",

    "לבקש ולקבל חוות דעת רפואית מכל רופא או מוסד שבדק אותי או חוות דעת אחרת "
    "הנוגעת לעניין הנ\"ל.",

    "להופיע בקשר לכל אחת מהפעולות הנ\"ל בפני כל בתי המשפט, בתי דין למיניהם או "
    "מוסדות אחרים הן ממשלתיים והן אחרים עד לדרגה אחרונה.",

    "למסור כל עניין הנוגע מהעניין האמור לעיל לבוררות ולחתום על שטר בוררין כפי "
    "שבא כחי ימצא לנכון ולמועיל.",

    "להתפשר בכל עניין הנוגע או הנובע מהעניינים האמורים לעיל לפי שיקול דעתו של "
    "בא כחי ולחתום על פשרה כזו בבית המשפט או מחוצה לו.",

    "לגבות את סכום התביעה או כל סכום אחר בכל עניין מהעניינים הנ\"ל לרבות הוצאות "
    "בית משפט ושכר טרחת עו\"ד, לקבל בשמי כל מסמך וחפץ ולתת קבלות ושחרורים כפי "
    "שבא כחי ימצא לנכון ולמתאים.",

    "להוציא לפועל כל פסק דין או החלטה או צו, לדרוש צווי מכירה או פקודות מאסר, "
    "ולעשות כל הפעולות המותרות על פי חוק ההוצאה לפועל.",

    "לנקוט בכל הפעולות ולחתום על כל מסמך או כתב בלי יוצא מן הכלל אשר בא כחי "
    "ימצא לנכון בכל עניין הנובע מהעניין הנ\"ל.",

    "להופיע בשמי ולייצגני בפני רשם הקרקעות, בלשכת רישום מקרקעין, לחתום בשמי "
    "ובמקומי על כל בקשה, הצהרה ומסמכים אחרים למיניהם, ולבצע בשמי כל עסקה "
    "(דיספוזיציה) המוכרת על ידי החוק, ליתן הצהרות, קבלות ואישורים ולקבל כל "
    "מסמך שאני רשאי לקבלו על פי דין.",

    "לייצגני ולהופיע בשמי בפני רשם החברות, רשם השותפויות ורשם אגודות שיתופיות, "
    "לחתום בשמי ובמקומי על כל בקשה או מסמך אחר בקשר לרישום גוף משפטי, לטפל "
    "ברישומו או במחיקתו של כל גוף משפטי ולטפל בכל דבר הנוגע לו ולבצע כל פעולה "
    "בקשר לאותו גוף משפטי.",

    "לטפל בשמי בכל הקשור לרישום פטנט, סימני מסחר וכן בכל זכויות אחרות המוכרות "
    "על ידי החוק.",

    "להעביר ייפוי כוח זה על כל הסמכויות שבו או חלק מהן לעורך דין אחר עם זכות "
    "העברה לאחרים, לפטרם ולמנות אחרים במקומם ולנהל את ענייני הנ\"ל לפי ראות "
    "עיניו, ובכלל לעשות את כל הצעדים שימצא לנכון ומועיל בקשר עם המשפט או עם "
    "ענייני הנ\"ל. מאשר את מעשיו או מעשי ממלאי המקום בתוקף ייפוי כוח זה מראש.",
]

# indices of the clauses the short form drops: the land registry, the registrars
# and the patent powers. Everything else is common to both forms.
_SHORT_DROPS = {9, 10, 11}

POA_SCOPES = {
    "full": {
        "label": "מלא",
        "hint": "כולל לשכת רישום מקרקעין, רשמי החברות והשותפויות, ופטנטים",
    },
    "short": {
        "label": "מצומצם",
        "hint": "ייצוג בהליכים בלבד — בלי מקרקעין, רשמים ופטנטים",
    },
}


def poa_clauses(scope: str) -> List[str]:
    if scope == "short":
        return [text for index, text in enumerate(POA_CLAUSES)
                if index not in _SHORT_DROPS]
    return list(POA_CLAUSES)


POA_LEAD = (
    "מבלי לפגוע בזכויות המינוי הנ\"ל יהיו בא כחי רשאים לעשות ולפעול בשמי "
    "ובמקומי בכל הפעולות הבאות, כולן ומקצתן, הכל בקשר לעניין הנ\"ל או הנובע "
    "ממנו, כדלקמן:"
)


@dataclass
class PowerOfAttorney:
    clients: List[Dict[str, str]] = field(default_factory=list)
    matter: str = ""
    scope: str = "full"
    date: str = ""
    confirm_signature: bool = True     # the attorney's "I confirm this signature" block
    counsel: Dict[str, Any] = field(default_factory=dict)

    @property
    def plural(self) -> bool:
        return len(self.clients) > 1

    @classmethod
    def from_dict(cls, data):
        data = data or {}
        return cls(
            clients=_normalize_clients(data),
            matter=(data.get("matter") or "").strip(),
            scope=data.get("scope") or "full",
            date=(data.get("date") or "").strip(),
            confirm_signature=bool(data.get("confirm_signature", True)),
            counsel=data.get("counsel") or {},
        )


# ---------------------------------------------------------------------------
# fee agreement
# ---------------------------------------------------------------------------

FEE_EXCLUSIONS = [
    "שכר הטרחה אינו כולל ייצוג או הגשת הליך משפטי, מעבר למפורט מעלה. ככל ויעלה "
    "צורך ביזום הליך או פרוצדורה משפטית נוספת על המפורט מעלה, ידרוש הדבר הסכמה "
    "מפורשת ובכתב.",

    "עוד יצוין כי שכר הטרחה אינו כולל הוצאות כגון: צילומים, חוות דעת מומחים "
    "וכיוצא בזה, ככל ויהיה בכך צורך.",
]

NO_GUARANTEE = "יצוין כי הובהר למזמין כי אין בהסכם זה להבטיח את תוצאת השירות המוזמן."

# the "when" phrasings that recur across the signed agreements
PAYMENT_TIMINGS = [
    "במועד החתימה על הסכם זה",
    "בתוך 30 ימים ממועד חתימת ההסכם",
    "במועד קבלת תשובה לבקשה",
    "בתוך 60 ימים ממועד חתימת ההסכם",
]

VAT_MODES = {
    "plus": "בתוספת מע\"מ כדין",
    "included": "כולל מע\"מ כדין",
    "none": "",
}


@dataclass
class Payment:
    amount: Optional[float] = None
    when: str = ""
    note: str = ""              # e.g. the card the instalments come off
    installments: Optional[int] = None
    first_date: str = ""

    @classmethod
    def from_dict(cls, data):
        if isinstance(data, str):
            return cls(when=data)
        data = data or {}
        amount = data.get("amount")
        try:
            amount = float(amount) if amount not in (None, "") else None
        except (TypeError, ValueError):
            amount = None
        installments = data.get("installments")
        try:
            installments = int(installments) if installments not in (None, "") else None
        except (TypeError, ValueError):
            installments = None
        return cls(
            amount=amount,
            when=(data.get("when") or "").strip(),
            note=(data.get("note") or "").strip(),
            installments=installments,
            first_date=(data.get("first_date") or "").strip(),
        )


@dataclass
class FeeAgreement:
    clients: List[Dict[str, str]] = field(default_factory=list)
    matter: str = ""
    amount: Optional[float] = None
    vat: str = "plus"
    currency: str = "₪"
    show_gross: bool = True     # איתן שמש's agreement omits the gross; most show it
    payments: List[Payment] = field(default_factory=list)
    services: str = ""
    scope_context: str = ""     # the "as part of ..." phrase; defaults to the matter
    date: str = ""
    extra_clauses: List[str] = field(default_factory=list)
    counsel: Dict[str, Any] = field(default_factory=dict)

    @property
    def plural(self) -> bool:
        return len(self.clients) > 1

    @classmethod
    def from_dict(cls, data):
        data = data or {}
        amount = data.get("amount")
        try:
            amount = float(amount) if amount not in (None, "") else None
        except (TypeError, ValueError):
            amount = None
        return cls(
            clients=_normalize_clients(data),
            matter=(data.get("matter") or "").strip(),
            amount=amount,
            vat=data.get("vat") or "plus",
            currency=data.get("currency") or "₪",
            show_gross=bool(data.get("show_gross", True)),
            payments=[Payment.from_dict(p) for p in data.get("payments") or []],
            services=(data.get("services") or "").strip(),
            scope_context=(data.get("scope_context") or "").strip(),
            date=(data.get("date") or "").strip(),
            extra_clauses=[c for c in (data.get("extra_clauses") or []) if str(c).strip()],
            counsel=data.get("counsel") or {},
        )


def money(amount: Optional[float], currency: str = "₪") -> str:
    """``30000`` -> ``30,000 ₪``. Whole shekels unless the agreement uses agorot."""
    if amount is None:
        return RULE_SHORT
    if abs(amount - round(amount)) < 0.005:
        return "{:,.0f} {}".format(round(amount), currency)
    return "{:,.2f} {}".format(amount, currency)


def with_vat(amount: Optional[float]) -> Optional[float]:
    return None if amount is None else round(amount * (1 + VAT_RATE), 2)


def _amount_phrase(amount: Optional[float], vat: str, currency: str,
                   show_gross: bool = True) -> str:
    """``30,000 ₪ בתוספת מע"מ כדין (סה"כ 35,400 ₪)``"""
    text = money(amount, currency)
    suffix = VAT_MODES.get(vat, VAT_MODES["plus"])
    if suffix:
        text += " " + suffix
    if show_gross and vat == "plus" and amount is not None:
        text += " (סה\"כ {})".format(money(with_vat(amount), currency))
    return text


# ---------------------------------------------------------------------------
# composition
# ---------------------------------------------------------------------------


@dataclass
class Line:
    """One rendered line. ``kind`` tells the renderer how to set it.

    ``segments`` carries a line whose emphasis changes part-way through, as a
    list of ``(text, bold)`` pairs; ``text`` then holds the plain reading of it
    for the preview and the tests.
    """

    text: str
    kind: str = "para"   # title | para | bold | rich | numbered | sub | spacer
    segments: Optional[List] = None


def _counsel_bits(counsel: Dict[str, Any]):
    name = (counsel.get("name") or "").strip()
    gender = counsel.get("gender") or "f"
    license_ = (counsel.get("license") or "").strip()
    return name, gender, license_


def _client_id_phrase(client: Dict[str, str]) -> str:
    return _or_rule(client["name"]) + " ת\"ז " + _or_rule(client["id"], RULE_SHORT)


def compose_poa(spec: PowerOfAttorney) -> Dict[str, Any]:
    name, gender, _ = _counsel_bits(spec.counsel)
    female = gender in ("f", "fp")
    plural = spec.plural

    lines: List[Line] = [Line("ייפוי כוח", "title")]

    who = _join_vav([_client_id_phrase(c) for c in spec.clients])
    opening = (
        ("אנו הח\"מ " if plural else "אני הח\"מ ") + who
        + (" ממנים בזה את עו\"ד " if plural else " ממנה בזה את עו\"ד ")
        + _or_rule(name, RULE_MEDIUM)
        + " ו/או מי מטעמ" + ("ה" if female else "ו")
        + " (כולם יחד וכל אחד מהם לחוד) להיות "
        + ("באי כחנו שלנו" if plural else "באי כחי שלי")
        + " בעניין: " + _or_rule(spec.matter, RULE_LONG)
    )
    lines.append(Line(opening, "bold"))
    lines.append(Line("", "spacer"))
    lines.append(Line(_to_plural(POA_LEAD) if plural else POA_LEAD, "para"))

    for clause in poa_clauses(spec.scope):
        lines.append(Line(_to_plural(clause) if plural else clause, "numbered"))

    lines.append(Line("", "spacer"))
    lines.append(Line(
        "ולראיה " + ("באנו" if plural else "באתי") + " על החתום, היום "
        + _or_rule(spec.date, RULE_MEDIUM) + ",", "bold"))
    lines.append(Line("", "spacer"))
    # a signature rule for each client
    for _ in spec.clients:
        lines.append(Line(RULE_MEDIUM, "para"))

    if spec.confirm_signature:
        lines.append(Line("", "spacer"))
        subject = "חתימות מרשיי" if plural else "חתימת מרשי"
        lines.append(Line(
            "הנני מאשר" + ("ת" if female else "") + " את " + subject + " הנ\"ל", "bold"))
        lines.append(Line(RULE_MEDIUM, "para"))
        lines.append(Line(
            (name or RULE_MEDIUM) + ", עו\"ד", "bold"))

    return {
        "title": "ייפוי כוח",
        "lines": lines,
        "signature_row": None,
        "filename": _filename("ייפוי כוח", _filename_client(spec), spec.date),
    }


def _payment_sentence(payment: Payment, is_last: bool, spec: FeeAgreement) -> str:
    amount = _amount_phrase(payment.amount, spec.vat, spec.currency, spec.show_gross)
    when = payment.when.strip()

    if payment.installments:
        when = "ב-{} תשלומים שווים ורצופים".format(payment.installments)
        if payment.first_date:
            when += " החל מיום " + payment.first_date + " ובכל אותו יום בחודש העוקב"

    if is_last:
        text = "היתרה, בסך של " + amount + " תשולם"
        text += (" " + when) if when else ""
    else:
        text = "העברת סך של " + amount
        text += (" " + when) if when else ""

    if payment.note:
        text += ", " + payment.note
    return text.rstrip(".") + "."


def compose_fee(spec: FeeAgreement) -> Dict[str, Any]:
    name, gender, license_ = _counsel_bits(spec.counsel)
    female = gender in ("f", "fp")
    services_word = "שירותיה" if female else "שירותיו"
    plural = spec.plural
    orderer = "המזמינים" if plural else "המזמין"

    lines: List[Line] = [Line("הסכם שכר טרחה", "title"), Line("", "spacer")]

    if plural:
        # each client on its own line, ids inline, then a plural "(להלן: המזמינים)"
        for index, client in enumerate(spec.clients):
            prefix = "בין : " if index == 0 else "        "
            lines.append(Line(
                prefix + _or_rule(client["name"])
                + ", ת.ז " + _or_rule(client["id"], RULE_SHORT), "para"))
    else:
        client = spec.clients[0]
        lines.append(Line("בין : " + _or_rule(client["name"]), "para"))
        lines.append(Line("ת.ז: " + _or_rule(client["id"], RULE_SHORT), "para"))
    lines.append(Line("(להלן: " + orderer + ")", "rich",
                      segments=[("(להלן: ", False), (orderer, True), (")", False)]))
    lines.append(Line("לבין : " + _or_rule(name) + ", עו\"ד", "para"))
    lines.append(Line("מ.ר " + _or_rule(license_, RULE_SHORT), "para"))
    lines.append(Line("", "spacer"))

    recital = (
        "הואיל ו" + orderer + (" מבקשים" if plural else " מבקש")
        + " לשכור את " + services_word + " של עו\"ד "
        + _or_rule(name) + " בעניין: " + _or_rule(spec.matter, RULE_LONG)
        + ", סכמו הצדדים ביניהם כך:"
    )
    lines.append(Line(recital, "para"))
    lines.append(Line("", "spacer"))

    # --- the fee clause, and the schedule under it when there is one --------
    headline = "שכר הטרחה יעמוד על " + _amount_phrase(
        spec.amount, spec.vat, spec.currency, spec.show_gross)

    payments = spec.payments
    if not payments:
        lines.append(Line(headline + ".", "numbered"))
    elif len(payments) == 1 and not payments[0].installments:
        when = payments[0].when.strip() or PAYMENT_TIMINGS[0]
        lines.append(Line(headline + " וישולם " + when + ".", "numbered"))
    else:
        lines.append(Line(headline + " וישולם באופן הבא:", "numbered"))
        for index, payment in enumerate(payments):
            lines.append(Line(
                _payment_sentence(payment, index == len(payments) - 1, spec), "sub"))

    # --- what the fee covers ------------------------------------------------
    scope = "שכר הטרחה כולל " + _or_rule(spec.services, RULE_LONG)
    context = spec.scope_context or spec.matter
    if context:
        scope += " במסגרת " + context
    no_guarantee = NO_GUARANTEE.replace("למזמין", "למזמינים") if plural else NO_GUARANTEE
    lines.append(Line(scope.rstrip(".") + ". " + no_guarantee, "numbered"))

    for clause in FEE_EXCLUSIONS:
        lines.append(Line(clause, "numbered"))
    for clause in spec.extra_clauses:
        lines.append(Line(str(clause).strip(), "numbered"))

    lines.append(Line("", "spacer"))
    lines.append(Line(
        "ולראיה באנו על החתום היום " + _or_rule(spec.date, RULE_MEDIUM) + ",", "bold"))

    return {
        "title": "הסכם שכר טרחה",
        "lines": lines,
        "signature_row": ["עו\"ד " + (name or RULE_MEDIUM),
                          "הלקוחות" if plural else "הלקוח"],
        "filename": _filename("הסכם שכר טרחה", _filename_client(spec), spec.date),
    }


# ---------------------------------------------------------------------------


def _filename_client(spec) -> str:
    """The client label for the filename: the first name, plus ואח' for more."""
    named = [c["name"] for c in spec.clients if c["name"]]
    if not named:
        return ""
    return named[0] + (" ואח'" if len(named) > 1 else "")


def _filename(kind: str, client: str, date: str) -> str:
    import re
    from datetime import date as _date

    stamp = ""
    digits = re.findall(r"\d+", date or "")
    if len(digits) == 3:
        d, m, y = digits
        stamp = d.zfill(2) + m.zfill(2) + y.zfill(4)
    if not stamp:
        today = _date.today()
        stamp = "%02d%02d%04d" % (today.day, today.month, today.year)

    parts = [kind, (client or "").strip(), stamp]
    name = " ".join(p for p in parts if p)
    name = re.sub(r'[\\/:*?"<>|\n\r\t]+', "", name)
    return re.sub(r"\s+", " ", name).strip() + ".docx"


def compose(document_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    if document_type == "power_of_attorney":
        return compose_poa(PowerOfAttorney.from_dict(payload))
    if document_type == "fee_agreement":
        return compose_fee(FeeAgreement.from_dict(payload))
    raise ValueError("סוג מסמך לא מוכר: %s" % document_type)


def validate(document_type: str, payload: Dict[str, Any]):
    """Return ``(errors, warnings)``. Blank fields are legal — they print as rules."""
    errors: List[str] = []
    warnings: List[str] = []
    payload = payload or {}
    counsel = payload.get("counsel") or {}

    if document_type not in DOCUMENT_TYPES:
        return ["סוג מסמך לא מוכר: %s" % document_type], []

    if not (counsel.get("name") or "").strip():
        errors.append("לא נבחר עורך דין חותם.")

    clients = _normalize_clients(payload)
    named = [c for c in clients if c["name"]]
    if not named:
        warnings.append("שם המיוצג ריק — במקומו תודפס שורה למילוי בכתב יד.")
    if named and any(not c["name"] for c in clients):
        warnings.append("אחד המיוצגים בלי שם — שורתו תודפס ריקה.")
    if not (payload.get("matter") or "").strip():
        warnings.append("שדה העניין ריק — במקומו תודפס שורה למילוי בכתב יד.")

    if document_type == "power_of_attorney":
        if (payload.get("scope") or "full") not in POA_SCOPES:
            errors.append("היקף ייפוי הכוח חייב להיות %s."
                          % " או ".join(sorted(POA_SCOPES)))

    if document_type == "fee_agreement":
        spec = FeeAgreement.from_dict(payload)
        if spec.vat not in VAT_MODES:
            errors.append("אופן חישוב המע\"מ אינו מוכר: %s" % spec.vat)
        if spec.amount is None:
            warnings.append("סכום שכר הטרחה ריק — במקומו תודפס שורה למילוי.")
        if not spec.services:
            warnings.append("לא פורט מה כולל שכר הטרחה.")

        scheduled = sum(p.amount or 0 for p in spec.payments)
        if spec.amount is not None and spec.payments and scheduled:
            if abs(scheduled - spec.amount) > 0.5:
                warnings.append(
                    "סכום התשלומים (%s) אינו שווה לשכר הטרחה (%s)."
                    % (money(scheduled, spec.currency), money(spec.amount, spec.currency))
                )
        for index, payment in enumerate(spec.payments, start=1):
            if payment.installments and not payment.first_date:
                warnings.append("תשלום %d: נקבעו תשלומים אך חסר מועד התשלום הראשון."
                                % index)

    return errors, warnings


def preview_text(composed: Dict[str, Any]) -> str:
    """Plain text of a composed agreement — the preview and the golden tests."""
    out: List[str] = []
    number = 0
    sub = 0
    for line in composed["lines"]:
        if line.kind == "spacer":
            out.append("")
        elif line.kind == "title":
            out.append(line.text)
        elif line.kind == "numbered":
            number += 1
            sub = 0
            out.append("%d. %s" % (number, line.text))
        elif line.kind == "sub":
            sub += 1
            out.append("   %d.%d %s" % (number, sub, line.text))
        else:
            out.append(line.text)
    if composed.get("signature_row"):
        out.append("")
        out.append("    ".join(composed["signature_row"]))
    return "\n".join(out).rstrip() + "\n"
