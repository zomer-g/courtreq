# -*- coding: utf-8 -*-
"""Uniform input structure for a court filing.

Two blocks:
  ``case``    — constant for the file; store it once per client and reuse.
  ``request`` — unique to this filing.

Everything is plain dataclasses so the same objects serve the CLI, the HTTP API
and the tests. ``load()`` is the only entry point callers need.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# vocabularies
# ---------------------------------------------------------------------------

REQUEST_TYPES = (
    "postpone_hearing",
    "cancel_hearing",
    "exempt_appearance",
    "change_hearing_time",
    "obviate_hearing",
    "propose_date",
    "extension_of_time",
    "procedural_order",
    "re_summon",
    "upload_protocol",
    "free_form",
)

REASON_CATEGORIES = (
    "medical",
    "medical_family",
    "counsel_personal",
    "counsel_clash",
    "counsel_abroad",
    "probation_report",
    "community_court",
    "negotiation",
    "summons",
    "administrative",
    "family_event",
    "custom",
)

CONSENT_STATUSES = (
    "none",          # no position stated in the filing
    "agreed",
    "opposed",
    "discretion",    # leaves it to the court
    "not_obtained",  # could not be reached in time
    "coordinated",   # dates were cleared with them
)

CLIENT_ROLES = ("applicant", "respondent", "defendant")

GENDERS = ("m", "f", "mp", "fp")  # singular male/female, plural male/female


class SpecError(ValueError):
    """Raised when the input structure cannot be turned into a filing."""

    def __init__(self, errors: List[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def _get(d: Any, key: str, default=None):
    if not isinstance(d, dict):
        return default
    value = d.get(key, default)
    return default if value is None else value


# ---------------------------------------------------------------------------
# case block
# ---------------------------------------------------------------------------


@dataclass
class Court:
    name: str = ""            # "בבית המשפט השלום"
    city_line: str = ""       # "ברמלה/ראשון לציון"
    judge: Optional[str] = None

    @classmethod
    def from_dict(cls, d):
        return cls(
            name=_get(d, "name", ""),
            city_line=_get(d, "city_line", ""),
            judge=_get(d, "judge"),
        )


@dataclass
class Docket:
    type: str = ""            # 'ת"פ'
    number: str = ""          # "11111-01-25"

    @property
    def full(self) -> str:
        return f"{self.type} {self.number}".strip()

    @classmethod
    def from_dict(cls, d):
        return cls(type=_get(d, "type", ""), number=_get(d, "number", ""))


@dataclass
class Client:
    name: str = ""
    gender: str = "m"
    role: str = "applicant"
    id_number: Optional[str] = None
    defendant_index: Optional[str] = None   # "נאשם 2"

    @classmethod
    def from_dict(cls, d):
        return cls(
            name=_get(d, "name", ""),
            gender=_get(d, "gender", "m"),
            role=_get(d, "role", "applicant"),
            id_number=_get(d, "id_number"),
            defendant_index=_get(d, "defendant_index"),
        )


@dataclass
class Counsel:
    name: str = ""
    gender: str = "f"          # inflects the "undersigned" self-references
    license: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    fax: Optional[str] = None
    email: Optional[str] = None

    @classmethod
    def from_dict(cls, d):
        return cls(
            name=_get(d, "name", ""),
            gender=_get(d, "gender", "f"),
            license=_get(d, "license"),
            address=_get(d, "address"),
            phone=_get(d, "phone"),
            fax=_get(d, "fax"),
            email=_get(d, "email"),
        )


@dataclass
class Opponent:
    label: str = "המשיבה"
    name: str = "מדינת ישראל"
    counsel: Optional[str] = None
    counsel_gender: str = "m"

    @classmethod
    def from_dict(cls, d):
        return cls(
            label=_get(d, "label", "המשיבה"),
            name=_get(d, "name", "מדינת ישראל"),
            counsel=_get(d, "counsel"),
            counsel_gender=_get(d, "counsel_gender", "m"),
        )


@dataclass
class CoParty:
    label: str = ""            # "נאשמת 2"
    name: Optional[str] = None
    counsel: Optional[str] = None
    counsel_gender: str = "m"

    @classmethod
    def from_dict(cls, d):
        return cls(
            label=_get(d, "label", ""),
            name=_get(d, "name"),
            counsel=_get(d, "counsel"),
            counsel_gender=_get(d, "counsel_gender", "m"),
        )


@dataclass
class Case:
    court: Court = field(default_factory=Court)
    docket: Docket = field(default_factory=Docket)
    client: Client = field(default_factory=Client)
    counsel: Counsel = field(default_factory=Counsel)
    opponent: Opponent = field(default_factory=Opponent)
    co_parties: List[CoParty] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        return cls(
            court=Court.from_dict(_get(d, "court", {})),
            docket=Docket.from_dict(_get(d, "docket", {})),
            client=Client.from_dict(_get(d, "client", {})),
            counsel=Counsel.from_dict(_get(d, "counsel", {})),
            opponent=Opponent.from_dict(_get(d, "opponent", {})),
            co_parties=[CoParty.from_dict(x) for x in _get(d, "co_parties", [])],
        )


# ---------------------------------------------------------------------------
# request block
# ---------------------------------------------------------------------------


@dataclass
class Modifiers:
    urgent: bool = False
    agreed: bool = False
    amended: bool = False
    plural: bool = False       # plural "hearings" in the title

    @classmethod
    def from_dict(cls, d):
        return cls(
            urgent=bool(_get(d, "urgent", False)),
            agreed=bool(_get(d, "agreed", False)),
            amended=bool(_get(d, "amended", False)),
            plural=bool(_get(d, "plural", False)),
        )


@dataclass
class Hearing:
    date: Optional[str] = None
    time: Optional[str] = None
    kind: Optional[str] = None      # "הוכחות" / "הקראה" / "טיעונים לעונש" / "גישור"
    new_time: Optional[str] = None  # change_hearing_time target

    @classmethod
    def from_dict(cls, d):
        return cls(
            date=_get(d, "date"),
            time=_get(d, "time"),
            kind=_get(d, "kind"),
            new_time=_get(d, "new_time"),
        )


@dataclass
class PriorDecision:
    date: Optional[str] = None
    summary: Optional[str] = None

    @classmethod
    def from_dict(cls, d):
        return cls(date=_get(d, "date"), summary=_get(d, "summary"))


@dataclass
class BackgroundItem:
    """One chronological fact.

    Either free text (with an optional date prefix), or ``ref="hearing"`` which
    expands, in place, to the standard "the court set a <kind> hearing for
    <date>" sentence built from ``request.hearing``. The ref form exists so a
    caller can place that sentence anywhere in the chronology without writing
    Hebrew themselves.
    """

    date: Optional[str] = None
    text: str = ""
    ref: Optional[str] = None

    @classmethod
    def from_dict(cls, d):
        if isinstance(d, str):
            return cls(text=d)
        return cls(date=_get(d, "date"), text=_get(d, "text", ""), ref=_get(d, "ref"))


@dataclass
class ClashingCase:
    court: Optional[str] = None
    docket: Optional[str] = None
    parties: Optional[str] = None
    kind: Optional[str] = None
    time: Optional[str] = None

    @classmethod
    def from_dict(cls, d):
        return cls(
            court=_get(d, "court"),
            docket=_get(d, "docket"),
            parties=_get(d, "parties"),
            kind=_get(d, "kind"),
            time=_get(d, "time"),
        )


@dataclass
class Reason:
    category: str = "custom"
    details: Optional[str] = None
    attachment: Optional[str] = None       # "אישור מיום 6.7.2026"
    clashing_cases: List[ClashingCase] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d):
        return cls(
            category=_get(d, "category", "custom"),
            details=_get(d, "details"),
            attachment=_get(d, "attachment"),
            clashing_cases=[ClashingCase.from_dict(x) for x in _get(d, "clashing_cases", [])],
        )


@dataclass
class Consent:
    status: str = "none"
    counsel_name: Optional[str] = None
    counsel_gender: str = "m"
    party_label: Optional[str] = None
    quote: Optional[str] = None

    @classmethod
    def from_dict(cls, d):
        return cls(
            status=_get(d, "status", "none"),
            counsel_name=_get(d, "counsel_name"),
            counsel_gender=_get(d, "counsel_gender", "m"),
            party_label=_get(d, "party_label"),
            quote=_get(d, "quote"),
        )


@dataclass
class CoCounselConsent:
    name: str = ""
    gender: str = "m"
    role: Optional[str] = None       # counsel for co-defendant 2, etc.
    status: str = "agreed"

    @classmethod
    def from_dict(cls, d):
        return cls(
            name=_get(d, "name", ""),
            gender=_get(d, "gender", "m"),
            role=_get(d, "role"),
            status=_get(d, "status", "agreed"),
        )


@dataclass
class ProposedDate:
    date: str = ""
    from_time: Optional[str] = None   # "from 11:30 onwards"
    at_time: Optional[str] = None     # "at 11:30"
    note: Optional[str] = None

    @classmethod
    def from_dict(cls, d):
        if isinstance(d, str):
            return cls(date=d)
        return cls(
            date=_get(d, "date", ""),
            from_time=_get(d, "from_time"),
            at_time=_get(d, "at_time"),
            note=_get(d, "note"),
        )

    def render(self) -> str:
        parts = [self.date]
        if self.from_time:
            parts.append("החל משעה " + self.from_time)
        elif self.at_time:
            parts.append("בשעה " + self.at_time)
        if self.note:
            parts.append("(" + self.note + ")")
        return " ".join(p for p in parts if p)


@dataclass
class Request:
    type: str = "postpone_hearing"
    modifiers: Modifiers = field(default_factory=Modifiers)
    title_override: Optional[str] = None
    opening_override: Optional[str] = None
    hearing: Hearing = field(default_factory=Hearing)
    prior_decision: PriorDecision = field(default_factory=PriorDecision)
    background: List[BackgroundItem] = field(default_factory=list)
    reason: Reason = field(default_factory=Reason)
    consent: Consent = field(default_factory=Consent)
    co_counsel_consents: List[CoCounselConsent] = field(default_factory=list)
    proposed_dates: List[ProposedDate] = field(default_factory=list)
    postponement_length: Optional[str] = None
    coordinated_with_all_counsel: bool = False
    relief: Optional[str] = None          # procedural_order / free_form
    subject: Optional[str] = None         # extension purpose, re_summon authority, ...
    deadline: Optional[str] = None        # extension_of_time target date
    duration: Optional[str] = None        # length of the requested extension
    retroactive: bool = False             # retroactive extension
    extra_paragraphs: List[str] = field(default_factory=list)
    attachments: List[str] = field(default_factory=list)
    filing_date: Optional[str] = None     # used for the output filename

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        return cls(
            type=_get(d, "type", "postpone_hearing"),
            modifiers=Modifiers.from_dict(_get(d, "modifiers", {})),
            title_override=_get(d, "title_override"),
            opening_override=_get(d, "opening_override"),
            hearing=Hearing.from_dict(_get(d, "hearing", {})),
            prior_decision=PriorDecision.from_dict(_get(d, "prior_decision", {})),
            background=[BackgroundItem.from_dict(x) for x in _get(d, "background", [])],
            reason=Reason.from_dict(_get(d, "reason", {})),
            consent=Consent.from_dict(_get(d, "consent", {})),
            co_counsel_consents=[
                CoCounselConsent.from_dict(x) for x in _get(d, "co_counsel_consents", [])
            ],
            proposed_dates=[ProposedDate.from_dict(x) for x in _get(d, "proposed_dates", [])],
            postponement_length=_get(d, "postponement_length"),
            coordinated_with_all_counsel=bool(_get(d, "coordinated_with_all_counsel", False)),
            relief=_get(d, "relief"),
            subject=_get(d, "subject"),
            deadline=_get(d, "deadline"),
            duration=_get(d, "duration"),
            retroactive=bool(_get(d, "retroactive", False)),
            extra_paragraphs=list(_get(d, "extra_paragraphs", [])),
            attachments=list(_get(d, "attachments", [])),
            filing_date=_get(d, "filing_date"),
        )


@dataclass
class RenderOptions:
    layout: str = "A"
    numbered_dates: bool = True
    bold_opening: bool = True

    @classmethod
    def from_dict(cls, d):
        return cls(
            layout=_get(d, "layout", "A"),
            numbered_dates=bool(_get(d, "numbered_dates", True)),
            bold_opening=bool(_get(d, "bold_opening", True)),
        )


@dataclass
class Spec:
    case: Case = field(default_factory=Case)
    request: Request = field(default_factory=Request)
    render: RenderOptions = field(default_factory=RenderOptions)

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        return cls(
            case=Case.from_dict(_get(d, "case", {})),
            request=Request.from_dict(_get(d, "request", {})),
            render=RenderOptions.from_dict(_get(d, "render", {})),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# validation
# ---------------------------------------------------------------------------

# request types whose recipe renders a reason clause
_USES_REASON = {
    "postpone_hearing",
    "cancel_hearing",
    "exempt_appearance",
    "change_hearing_time",
    "obviate_hearing",
}

# request types that describe a scheduled hearing and therefore need its date
_NEEDS_HEARING_DATE = {
    "postpone_hearing",
    "cancel_hearing",
    "exempt_appearance",
    "change_hearing_time",
    "obviate_hearing",
}

# Hebrew labels for the request types, so a message can name the request the way
# the user picked it in the tab bar — never "postpone_hearing".
_REQUEST_LABELS = {
    "postpone_hearing": "בקשה לדחיית דיון",
    "cancel_hearing": "בקשה לביטול דיון",
    "exempt_appearance": "בקשה לפטור מהתייצבות",
    "change_hearing_time": "בקשה לשינוי שעת דיון",
    "obviate_hearing": "בקשה לייתור הדיון",
    "propose_date": "מועד מוצע",
    "extension_of_time": "בקשה לארכה",
    "procedural_order": "בקשה לקביעת הסדר דיוני",
    "re_summon": "בקשה לזימון מחדש",
    "upload_protocol": "בקשה להעלאת פרוטוקול",
    "free_form": "בקשה חופשית",
}


def validate(spec: Spec):
    """Return ``(errors, warnings)``. Errors block rendering, warnings do not.

    Messages are written for the person filling the form: they name fields the
    way the form labels them, never the internal JSON path.
    """
    errors: List[str] = []
    warnings: List[str] = []
    c, r = spec.case, spec.request
    kind = _REQUEST_LABELS.get(r.type, "הבקשה")

    if not c.court.name:
        errors.append("חסר שם בית המשפט — פתח את פרטי התיק והשלם אותו.")
    if not c.docket.number:
        errors.append("חסר מספר התיק.")
    if not c.docket.type:
        errors.append("חסר סוג התיק (למשל ת\"פ).")
    if not c.client.name:
        errors.append("חסר שם הלקוח.")
    if c.client.gender not in GENDERS:
        errors.append("מגדר הלקוח אינו תקין.")
    if c.client.role not in CLIENT_ROLES:
        errors.append("תפקיד הלקוח בתיק אינו תקין.")
    if not c.counsel.name:
        errors.append("לא נבחר עורך דין חותם.")

    if r.type not in REQUEST_TYPES:
        errors.append("סוג הבקשה אינו מוכר.")
    if r.reason.category not in REASON_CATEGORIES:
        errors.append("קטגוריית הנימוק אינה מוכרת.")
    if r.consent.status not in CONSENT_STATUSES:
        errors.append("עמדת הצד שכנגד אינה מוכרת.")

    if r.type in _NEEDS_HEARING_DATE and not r.hearing.date:
        errors.append("חסר מועד הדיון הקבוע — " + kind + " חייבת לציין אותו.")
    if r.type == "change_hearing_time" and not r.hearing.new_time:
        errors.append("חסרה השעה המבוקשת — לאיזו שעה לשנות את הדיון.")
    if r.type == "extension_of_time" and not r.deadline:
        errors.append("חסר התאריך שעד אליו מבוקשת הארכה.")
    if r.type in ("procedural_order", "free_form") and not (r.relief or r.extra_paragraphs):
        errors.append(kind + " דורשת מילוי של הסעד המבוקש או של פסקאות נוספות.")

    if r.type == "postpone_hearing" and not r.proposed_dates:
        warnings.append(
            "לא הוזנו מועדים חלופיים — בקשת דחייה בלי מועדים מוצעים מקשה על בית המשפט."
        )
    if r.modifiers.agreed and r.consent.status != "agreed":
        warnings.append(
            "הכותרת תיכתב “בהסכמה” אך עמדת הצד שכנגד אינה “בהסכמה” — "
            "ודא שזה מכוון."
        )
    if r.reason.category == "counsel_clash" and not r.reason.clashing_cases:
        warnings.append(
            "נבחר נימוק “דיונים מקבילים” בלי לפרט את הדיונים — הנימוק יישאר כללי."
        )
    # only meaningful for the types whose recipe actually renders a reason
    if (r.reason.category == "custom" and not r.reason.details
            and r.type in _USES_REASON):
        warnings.append(
            "בחרת נימוק “אחר” בלי לפרט — לא ייכתב נימוק בגוף הבקשה."
        )

    return errors, warnings


def load(data: Dict[str, Any], strict: bool = True) -> Spec:
    """Build a :class:`Spec` from a plain dict, raising :class:`SpecError` on errors."""
    spec = Spec.from_dict(data)
    errors, _ = validate(spec)
    if strict and errors:
        raise SpecError(errors)
    return spec
