# -*- coding: utf-8 -*-
"""What the app shows for each request type.

The form is described here, on the server, rather than hard-coded in the page.
Adding a request type or a reason category then changes one place and the UI
follows — the alternative is a dropdown that quietly disagrees with what the
engine accepts.

Each control names the path it writes into the request block, so the page never
needs to know how a spec is shaped:

    {"kind": "date", "path": "hearing.date", "label": "מועד הדיון הקבוע"}

``kind`` values the page renders:

``chips``       one choice from ``options``; ``other`` opens a free-text field
``flags``       independent yes/no chips, each writing its own boolean path
``date``        a date field (dd.mm.yyyy)
``time``        a time field (hh:mm)
``text``        one line
``textarea``    several lines
``date_list``   repeatable rows of date + optional time
``fact_list``   repeatable rows of date + text, plus the "[hearing]" marker row
``text_list``   repeatable paragraphs
"""

from __future__ import annotations

from typing import Any, Dict, List

from .lexicon import HEARING_KINDS
from .models import REQUEST_TYPES
from .textspec import TYPE_LABELS

# ---------------------------------------------------------------------------
# option lists, in the order they should appear
# ---------------------------------------------------------------------------

REASON_OPTIONS = [
    {"value": "medical", "label": "מצב רפואי"},
    {"value": "medical_family", "label": "מצב רפואי במשפחה"},
    {"value": "counsel_personal", "label": "נסיבות אישיות"},
    {"value": "counsel_clash", "label": "דיונים מקבילים"},
    {"value": "counsel_abroad", "label": 'שהות בחו"ל'},
    {"value": "probation_report", "label": "תסקיר שירות מבחן"},
    {"value": "community_court", "label": "בית משפט קהילתי"},
    {"value": "negotiation", "label": 'מו"מ בין הצדדים'},
    {"value": "summons", "label": "זימון למסגרת"},
    {"value": "family_event", "label": "אירוע משפחתי"},
    {"value": "administrative", "label": "מנהלי"},
    {"value": "custom", "label": "אחר"},
]

CONSENT_OPTIONS = [
    {"value": "none", "label": "לא צוין"},
    {"value": "agreed", "label": "בהסכמה"},
    {"value": "opposed", "label": "מתנגדת"},
    {"value": "discretion", "label": "לשיקול דעת בית המשפט"},
    {"value": "coordinated", "label": "המועדים תואמו"},
    {"value": "not_obtained", "label": "לא הושגה עמדה"},
]

GENDER_OPTIONS = [
    {"value": "m", "label": "זכר"},
    {"value": "f", "label": "נקבה"},
    {"value": "mp", "label": "רבים"},
    {"value": "fp", "label": "רבות"},
]

ROLE_OPTIONS = [
    {"value": "applicant", "label": "מבקש/ת"},
    {"value": "respondent", "label": "משיב/ה"},
    {"value": "defendant", "label": "נאשם/ת"},
]

HEARING_KIND_OPTIONS = [{"value": kind, "label": kind} for kind in HEARING_KINDS]


# ---------------------------------------------------------------------------
# reusable controls
# ---------------------------------------------------------------------------


def _hearing(label="מועד הדיון הקבוע") -> Dict[str, Any]:
    return {
        "title": label,
        "icon": "calendar",
        "controls": [
            {"kind": "date", "path": "hearing.date", "label": "תאריך", "required": True},
            {"kind": "time", "path": "hearing.time", "label": "שעה"},
            {"kind": "chips", "path": "hearing.kind", "label": "סוג הדיון",
             "options": HEARING_KIND_OPTIONS, "other": True, "clearable": True},
        ],
    }


def _modifiers() -> Dict[str, Any]:
    return {
        "title": "אופי הבקשה",
        "controls": [{
            "kind": "flags",
            "label": "",
            "options": [
                {"value": "modifiers.urgent", "label": "דחופה"},
                {"value": "modifiers.agreed", "label": "בהסכמה"},
                {"value": "modifiers.amended", "label": "מתוקנת"},
                {"value": "modifiers.plural", "label": "מספר דיונים"},
            ],
        }],
    }


def _reason(required=True) -> Dict[str, Any]:
    return {
        "title": "נימוק",
        "controls": [
            {"kind": "chips", "path": "reason.category", "label": "",
             "options": REASON_OPTIONS, "required": required},
            {"kind": "textarea", "path": "reason.details",
             "label": "נוסח משלך (גובר על נוסח ברירת המחדל)", "rows": 3},
            {"kind": "text", "path": "reason.attachment",
             "label": 'אסמכתא — תיכנס בסוגריים כ"מצ״ב"',
             "placeholder": "אישור מיום 6.7.2026"},
            {"kind": "clash_list", "path": "reason.clashing_cases",
             "label": "הדיונים המקבילים", "visible_when": {"reason.category": "counsel_clash"}},
        ],
    }


def _consent() -> Dict[str, Any]:
    return {
        "title": "עמדת הצד שכנגד",
        "controls": [
            {"kind": "chips", "path": "consent.status", "label": "",
             "options": CONSENT_OPTIONS},
            {"kind": "text", "path": "consent.counsel_name", "label": 'שם ב"כ',
             "placeholder": "אבי בר"},
            {"kind": "chips", "path": "consent.counsel_gender", "label": "מגדר",
             "options": GENDER_OPTIONS[:2]},
            {"kind": "textarea", "path": "consent.quote",
             "label": "תגובת המאשימה כלשונה — תצוטט במסמך", "rows": 2},
        ],
    }


def _background() -> Dict[str, Any]:
    return {
        "title": "רקע עובדתי",
        "controls": [{
            "kind": "fact_list", "path": "background", "label": "",
            "hint": 'שורת "קביעת הדיון" נכנסת אוטומטית אם הרשימה ריקה',
        }],
    }


def _dates(label="מועדים חלופיים מוצעים") -> Dict[str, Any]:
    return {
        "title": label,
        "icon": "calendar",
        "controls": [
            {"kind": "date_list", "path": "proposed_dates", "label": ""},
            {"kind": "text", "path": "postponement_length",
             "label": "אורך הדחייה המבוקשת", "placeholder": "כחודש ימים"},
            {"kind": "flags", "label": "", "options": [
                {"value": "coordinated_with_all_counsel",
                 "label": "המועדים תואמו עם כלל הסניגורים"},
            ]},
        ],
    }


def _extra() -> Dict[str, Any]:
    return {
        "title": "פסקאות נוספות",
        "collapsed": True,
        "controls": [
            {"kind": "text_list", "path": "extra_paragraphs", "label": "",
             "hint": "נכנסות לפני הפסקה המבצעת"},
            {"kind": "text_list", "path": "attachments", "label": 'נספחים (מצ"ב)'},
        ],
    }


def _overrides() -> Dict[str, Any]:
    return {
        "title": "דריסות",
        "collapsed": True,
        "controls": [
            {"kind": "text", "path": "title_override", "label": "כותרת מלאה"},
            {"kind": "textarea", "path": "opening_override",
             "label": "פסקת פתיחה מלאה", "rows": 3},
            {"kind": "date", "path": "filing_date",
             "label": "תאריך הגשה (לשם הקובץ)"},
        ],
    }


def _prior_decision() -> Dict[str, Any]:
    return {
        "title": "החלטה קודמת",
        "collapsed": True,
        "controls": [
            {"kind": "date", "path": "prior_decision.date", "label": "תאריך ההחלטה"},
            {"kind": "text", "path": "prior_decision.summary", "label": "תמצית",
             "placeholder": "דחיית הדיון ליום 30.4.2026"},
        ],
    }


# ---------------------------------------------------------------------------
# per-type forms
# ---------------------------------------------------------------------------


def _postpone() -> List[Dict[str, Any]]:
    return [_modifiers(), _hearing(), _prior_decision(), _background(),
            _reason(), _consent(), _dates(), _extra(), _overrides()]


def _cancel() -> List[Dict[str, Any]]:
    return [_modifiers(), _hearing(), _background(), _reason(), _consent(),
            _dates("מועדים לדיון חדש"), _extra(), _overrides()]


def _exempt() -> List[Dict[str, Any]]:
    return [_modifiers(), _hearing(), _background(), _reason(), _consent(),
            _extra(), _overrides()]


def _change_time() -> List[Dict[str, Any]]:
    sections = [_modifiers(), _hearing("מועד הדיון הקבוע")]
    sections[1]["controls"].append(
        {"kind": "time", "path": "hearing.new_time",
         "label": "השעה המבוקשת", "required": True}
    )
    return sections + [_prior_decision(), _background(), _reason(), _consent(),
                       _extra(), _overrides()]


def _obviate() -> List[Dict[str, Any]]:
    return [_modifiers(), _hearing(), _background(), _reason(), _consent(),
            _extra(), _overrides()]


def _propose() -> List[Dict[str, Any]]:
    return [
        {"title": "הדיון", "icon": "calendar", "controls": [
            {"kind": "chips", "path": "hearing.kind", "label": "סוג הדיון",
             "options": HEARING_KIND_OPTIONS, "other": True, "clearable": True},
        ]},
        _prior_decision(),
        _dates("המועד המוצע"),
        _consent(),
        _extra(), _overrides(),
    ]


def _extension() -> List[Dict[str, Any]]:
    return [
        _modifiers(),
        {"title": "הארכה", "controls": [
            {"kind": "date", "path": "deadline", "label": "עד לתאריך", "required": True},
            {"kind": "text", "path": "duration", "label": "אורך הארכה",
             "placeholder": "יום אחד בלבד"},
            {"kind": "text", "path": "subject", "label": "לאיזו מטרה",
             "placeholder": "לתגובה לבקשה לתיקון כתב אישום"},
            {"kind": "flags", "label": "", "options": [
                {"value": "retroactive", "label": "בדיעבד"},
            ]},
        ]},
        _background(), _reason(required=False), _extra(), _overrides(),
    ]


def _procedural() -> List[Dict[str, Any]]:
    return [
        _modifiers(),
        {"title": "הסעד המבוקש", "controls": [
            {"kind": "textarea", "path": "relief", "label": "", "rows": 2,
             "required": True,
             "placeholder": "חקירתו של המבקש ביום 4.2.2026 חלף יום 28.1.2026"},
        ]},
        _background(), _reason(required=False), _consent(), _extra(), _overrides(),
    ]


def _re_summon() -> List[Dict[str, Any]]:
    return [
        _modifiers(),
        {"title": "הגורם המזמן", "controls": [
            {"kind": "text", "path": "subject", "label": "",
             "placeholder": "ממונה על עבודות השירות"},
        ]},
        _background(), _reason(required=False), _extra(), _overrides(),
    ]


def _upload_protocol() -> List[Dict[str, Any]]:
    return [
        _modifiers(),
        {"title": "מה להעלות", "controls": [
            {"kind": "text", "path": "subject", "label": "",
             "placeholder": "המוצגים אשר ממתינים לסריקה מיום 7.11.2023"},
        ]},
        _background(), _extra(), _overrides(),
    ]


def _free_form() -> List[Dict[str, Any]]:
    return [
        _modifiers(),
        {"title": "הסעד המבוקש", "controls": [
            {"kind": "textarea", "path": "relief", "label": "", "rows": 2},
        ]},
        _background(), _reason(required=False), _consent(), _extra(), _overrides(),
    ]


FORMS = {
    "postpone_hearing": _postpone,
    "cancel_hearing": _cancel,
    "exempt_appearance": _exempt,
    "change_hearing_time": _change_time,
    "obviate_hearing": _obviate,
    "propose_date": _propose,
    "extension_of_time": _extension,
    "procedural_order": _procedural,
    "re_summon": _re_summon,
    "upload_protocol": _upload_protocol,
    "free_form": _free_form,
}


def form_for(request_type: str) -> List[Dict[str, Any]]:
    builder = FORMS.get(request_type, _free_form)
    return builder()


def all_forms() -> Dict[str, Any]:
    """Every form plus the shared option lists, in one fetch."""
    labels = dict(TYPE_LABELS)
    return {
        "types": [
            {"name": name, "label": labels.get(name, name), "sections": form_for(name)}
            for name in REQUEST_TYPES
        ],
        "options": {
            "gender": GENDER_OPTIONS,
            "role": ROLE_OPTIONS,
            "reason": REASON_OPTIONS,
            "consent": CONSENT_OPTIONS,
            "hearing_kind": HEARING_KIND_OPTIONS,
        },
    }


# ---------------------------------------------------------------------------
# the other two document families
#
# Same control vocabulary as the filings, so the page renders them with the
# same code. Blank fields are legal here — they print as a rule to fill in by
# hand — so almost nothing is marked required.
# ---------------------------------------------------------------------------

from . import agreements as _ag  # noqa: E402

POA_SCOPE_OPTIONS = [
    {"value": key, "label": value["label"]} for key, value in _ag.POA_SCOPES.items()
]

VAT_OPTIONS = [
    {"value": "plus", "label": 'בתוספת מע"מ'},
    {"value": "included", "label": 'כולל מע"מ'},
    {"value": "none", "label": 'בלי אזכור מע"מ'},
]

CURRENCY_OPTIONS = [
    {"value": "₪", "label": "₪"},
    {"value": 'ש"ח', "label": 'ש"ח'},
]


def _client_section() -> Dict[str, Any]:
    return {
        "title": "המיוצגים",
        "controls": [
            {"kind": "client_list", "path": "clients", "label": "",
             "hint": "מיוצג אחד או יותר. עם שניים ומעלה הנוסח עובר ללשון רבים. "
                     "שם ריק יודפס כשורה למילוי בכתב יד"},
        ],
    }


def _poa_form() -> List[Dict[str, Any]]:
    return [
        _client_section(),
        {"title": "העניין", "controls": [
            {"kind": "textarea", "path": "matter", "rows": 2,
             "label": "בעניין", "placeholder": 'ת"פ 11111-01-25'},
        ]},
        {"title": "היקף הייפוי", "controls": [
            {"kind": "chips", "path": "scope", "label": "", "options": POA_SCOPE_OPTIONS},
            {"kind": "flags", "label": "", "options": [
                {"value": "confirm_signature", "label": "כולל אישור חתימה של עורך הדין"},
            ]},
        ]},
        {"title": "חתימה", "controls": [
            {"kind": "date", "path": "date", "label": "תאריך"},
        ]},
    ]


def _fee_form() -> List[Dict[str, Any]]:
    return [
        _client_section(),
        {"title": "העניין", "controls": [
            {"kind": "textarea", "path": "matter", "rows": 2, "label": "בעניין",
             "placeholder": "בקשה לסגירת תיק בעילה של חוסר אשמה, פל\"א 100001/25"},
        ]},
        {"title": "שכר הטרחה", "controls": [
            {"kind": "text", "path": "amount", "label": "סכום", "placeholder": "30000"},
            {"kind": "chips", "path": "vat", "label": 'מע"מ', "options": VAT_OPTIONS},
            {"kind": "chips", "path": "currency", "label": "מטבע",
             "options": CURRENCY_OPTIONS},
            {"kind": "flags", "label": "", "options": [
                {"value": "show_gross", "label": 'להציג את הסכום כולל מע"מ בסוגריים'},
            ]},
        ]},
        {"title": "לוח תשלומים", "icon": "calendar", "controls": [
            {"kind": "payment_list", "path": "payments", "label": "",
             "hint": "בלי תשלומים ייכתב רק סכום כולל. תשלום אחד ייכנס לתוך המשפט",
             "timings": _ag.PAYMENT_TIMINGS},
        ]},
        {"title": "מה כולל שכר הטרחה", "controls": [
            {"kind": "textarea", "path": "services", "rows": 3, "label": "",
             "placeholder": "איסוף החומר הרלוונטי, ניסוח בקשה מתאימה ועמידה בקשר "
                            "עם הגורמים הרלוונטיים"},
            {"kind": "text", "path": "scope_context",
             "label": 'הביטוי אחרי "במסגרת" — ריק יחזור על שדה העניין',
             "placeholder": "בקשה לסגירת התיק"},
        ]},
        {"title": "סעיפים נוספים", "collapsed": True, "controls": [
            {"kind": "text_list", "path": "extra_clauses", "label": ""},
        ]},
        {"title": "חתימה", "controls": [
            {"kind": "date", "path": "date", "label": "תאריך"},
        ]},
    ]


AGREEMENT_FORMS = {
    "power_of_attorney": _poa_form,
    "fee_agreement": _fee_form,
}

AGREEMENT_LABELS = [
    ("power_of_attorney", "ייפוי כוח"),
    ("fee_agreement", "הסכם שכר טרחה"),
]


def agreement_form_for(document_type: str) -> List[Dict[str, Any]]:
    builder = AGREEMENT_FORMS.get(document_type)
    if builder is None:
        raise KeyError(document_type)
    return builder()


def all_agreement_forms() -> Dict[str, Any]:
    return {
        "types": [
            {"name": name, "label": label, "sections": agreement_form_for(name)}
            for name, label in AGREEMENT_LABELS
        ],
        "options": {
            "scope": POA_SCOPE_OPTIONS,
            "vat": VAT_OPTIONS,
            "currency": CURRENCY_OPTIONS,
            "timings": [{"value": t, "label": t} for t in _ag.PAYMENT_TIMINGS],
        },
    }
