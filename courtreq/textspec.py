# -*- coding: utf-8 -*-
"""Parse the flat Hebrew text format into the uniform JSON structure.

The JSON is precise but tedious to type. This format is the same data written
as ``key: value`` lines, so a whole filing can be pasted into one box:

    בית משפט: בבית המשפט השלום, ברמלה/ראשון לציון
    תיק: ת"פ 11111-01-25
    לקוח: מרים לוי (נקבה)
    עו"ד: טליה גרידיש, מ.ר. 27517
    סוג: פטור מהתייצבות
    דיון: 18.9.2025, הקראה
    רקע:
    - 23.3.2025 הוגש כתב האישום בתיק שבנדון
    - [דיון]
    נימוק: רפואי — נכון לרגעים אלה מצויה המבקשת באשפוז
    אסמכתא: אישור מתאים

Rules: one ``key: value`` per line; a key with nothing after the colon starts a
``- item`` list; ``#`` starts a comment; blank lines are ignored. Unknown keys
are reported rather than silently dropped, because a typo in a key would
otherwise lose a whole paragraph without a trace.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

# ---------------------------------------------------------------------------
# vocabularies — every alias a lawyer might reasonably type
# ---------------------------------------------------------------------------

REQUEST_TYPE_WORDS = {
    "דחיית דיון": "postpone_hearing",
    "דחיה": "postpone_hearing",
    "דחייה": "postpone_hearing",
    "דחיית דיונים": "postpone_hearing",
    "ביטול דיון": "cancel_hearing",
    "ביטול": "cancel_hearing",
    "פטור מהתייצבות": "exempt_appearance",
    "פטור": "exempt_appearance",
    "שינוי שעת דיון": "change_hearing_time",
    "שינוי שעה": "change_hearing_time",
    "ייתור הדיון": "obviate_hearing",
    "ייתור": "obviate_hearing",
    "מועד מוצע": "propose_date",
    "ארכה": "extension_of_time",
    "הסדר דיוני": "procedural_order",
    "זימון מחדש": "re_summon",
    "העלאת פרוטוקול": "upload_protocol",
    "חופשי": "free_form",
}

REASON_WORDS = {
    "רפואי": "medical",
    "מצב רפואי": "medical",
    "רפואי משפחה": "medical_family",
    "מצב רפואי של בן משפחה": "medical_family",
    "נסיבות אישיות": "counsel_personal",
    "אישי": "counsel_personal",
    "דיונים מקבילים": "counsel_clash",
    "התנגשות": "counsel_clash",
    "חופפים": "counsel_clash",
    'חו"ל': "counsel_abroad",
    "חול": "counsel_abroad",
    "תסקיר": "probation_report",
    "שירות מבחן": "probation_report",
    "קהילתי": "community_court",
    "בית משפט קהילתי": "community_court",
    'מו"מ': "negotiation",
    "משא ומתן": "negotiation",
    "מגעים": "negotiation",
    "זימון": "summons",
    "מנהלי": "administrative",
    "אירוע משפחתי": "family_event",
    "אחר": "custom",
}

CONSENT_WORDS = {
    "מסכים": "agreed",
    "מסכימה": "agreed",
    "הסכמה": "agreed",
    "בהסכמה": "agreed",
    "מתנגד": "opposed",
    "מתנגדת": "opposed",
    "התנגדות": "opposed",
    "שיקול דעת": "discretion",
    "מותיר": "discretion",
    "מותירה": "discretion",
    "לא הושג": "not_obtained",
    "לא תואם": "not_obtained",
    "לא הושגה": "not_obtained",
    "תואם": "coordinated",
    "תואמו": "coordinated",
    "אין": "none",
}

GENDER_WORDS = {
    "זכר": "m", "ז": "m", "גבר": "m",
    "נקבה": "f", "נ": "f", "אישה": "f", "אשה": "f",
    "רבים": "mp", "ר": "mp",
    "רבות": "fp",
}

YES_WORDS = {"כן", "yes", "true", "1", "v", "✓"}

# key aliases -> canonical field name
KEYS = {
    # case
    "בית משפט": "court", 'בימ"ש': "court", "בימש": "court",
    "שופט": "judge", "כב' השופט": "judge", "השופט": "judge",
    "תיק": "docket", "מספר תיק": "docket",
    "לקוח": "client", "מבקש": "client_applicant", "מבקשת": "client_applicant",
    "משיב": "client_respondent", "משיבה_לקוח": "client_respondent",
    "נאשם": "client_defendant", "נאשמת": "client_defendant",
    'עו"ד': "counsel", "עוד": "counsel", "בא כוח": "counsel", 'ב"כ': "counsel",
    "כתובת": "address",
    "טלפון": "phone", 'טל': "phone",
    "פקס": "fax",
    'דוא"ל': "email", "מייל": "email",
    "משיבה": "opponent", "המשיבה": "opponent", "צד שכנגד": "opponent",
    'ב"כ משיבה': "opponent_counsel", "בכ משיבה": "opponent_counsel",
    "נאשמים נוספים": "co_parties", "צדדים נוספים": "co_parties",
    # request
    "סוג": "type", "סוג בקשה": "type",
    "דחוף": "urgent", "בהסכמה": "agreed_flag", "מתוקנת": "amended",
    "רבים_דיונים": "plural", "דיונים": "plural",
    "כותרת": "title", "פתיחה": "opening",
    "דיון": "hearing",
    "שעה חדשה": "new_time", "שעה מבוקשת": "new_time",
    "החלטה קודמת": "prior_decision", "החלטה": "prior_decision",
    "רקע": "background", "עובדות": "background",
    "נימוק": "reason", "סיבה": "reason",
    "אסמכתא": "attachment", "אסמכתה": "attachment",
    "דיונים מקבילים": "clashes",
    "הסכמה": "consent", "עמדת המשיבה": "consent", "עמדה": "consent",
    "ציטוט": "consent_quote",
    "הסכמות נוספות": "co_consents",
    "מועדים": "dates", "מועדים מוצעים": "dates",
    "אורך דחייה": "length", "משך": "length",
    "תואם עם כולם": "coordinated",
    "סעד": "relief", "מבוקש": "relief",
    "נושא": "subject",
    "עד תאריך": "deadline", "מועד אחרון": "deadline",
    "אורך ארכה": "duration",
    "בדיעבד": "retroactive",
    "פסקאות": "paragraphs", "פסקאות נוספות": "paragraphs",
    'מצ"ב': "attachments", "נספחים": "attachments",
    "תאריך הגשה": "filing_date", "תאריך": "filing_date",
}

_DASH = re.compile(r"\s+[—–-]{1,2}\s+")
_TIME = re.compile(r"\b(\d{1,2}:\d{2})\b")
_DATE = re.compile(r"\b(\d{1,2}[./]\d{1,2}[./]\d{2,4})\b")


class TextSpecError(ValueError):
    def __init__(self, problems: List[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


# ---------------------------------------------------------------------------
# tokenising
# ---------------------------------------------------------------------------


def _tokenise(text: str) -> Tuple[List[Tuple[str, Any, int]], List[str]]:
    """Split into ``(key, value, line_number)``; value is str or list of str."""
    entries: List[Tuple[str, Any, int]] = []
    problems: List[str] = []
    pending = None

    for lineno, raw in enumerate(text.replace("\r\n", "\n").split("\n"), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        if line.startswith(("-", "•", "*")):
            item = line[1:].strip()
            if pending is None:
                problems.append("שורה %d: פריט רשימה בלי כותרת מעליו — %s" % (lineno, item))
            elif item:
                pending[1].append(item)
            continue

        if ":" not in line:
            problems.append("שורה %d: אין נקודתיים — %s" % (lineno, line))
            continue

        key, value = line.split(":", 1)
        key, value = key.strip(), value.strip()

        field = KEYS.get(key)
        if field is None:
            problems.append("שורה %d: שדה לא מוכר — %s" % (lineno, key))
            pending = None
            continue

        if value:
            entries.append((field, value, lineno))
            pending = None
        else:
            pending = (field, [], lineno)
            entries.append(pending)

    return entries, problems


def _match(value: str, table: Dict[str, str], label: str,
           problems: List[str], lineno: int):
    """Resolve a Hebrew word to a canonical code, longest alias first."""
    cleaned = value.strip().strip(".,")
    if cleaned in table:
        return table[cleaned]
    for alias in sorted(table, key=len, reverse=True):
        if cleaned.startswith(alias):
            return table[alias]
    problems.append(
        "שורה %d: %s לא מוכר — %s. אפשרויות: %s"
        % (lineno, label, cleaned, ", ".join(sorted(table)[:8]) + "...")
    )
    return None


def _split_dash(value: str) -> Tuple[str, str]:
    """Split ``head — tail`` on a dash surrounded by spaces."""
    parts = _DASH.split(value, maxsplit=1)
    return (parts[0].strip(), parts[1].strip()) if len(parts) == 2 else (value.strip(), "")


def _person(value: str) -> Tuple[str, str]:
    """``מרים לוי (נקבה)`` -> name, gender code."""
    gender = ""
    match = re.search(r"\(([^)]+)\)\s*$", value)
    if match:
        gender = GENDER_WORDS.get(match.group(1).strip(), "")
        value = value[: match.start()].strip()
    return value.strip().rstrip(","), gender


# ---------------------------------------------------------------------------
# parsing
# ---------------------------------------------------------------------------


def parse(text: str) -> Tuple[Dict[str, Any], List[str]]:
    """Return ``(spec_dict, problems)``.

    Problems are reported but never fatal here — the caller runs the normal
    validation afterwards, which produces the authoritative errors.
    """
    entries, problems = _tokenise(text)

    case: Dict[str, Any] = {
        "court": {}, "docket": {}, "client": {}, "counsel": {},
        "opponent": {"label": "המשיבה", "name": "מדינת ישראל"},
    }
    request: Dict[str, Any] = {"type": "postpone_hearing", "modifiers": {}}
    hearing: Dict[str, Any] = {}
    reason: Dict[str, Any] = {}
    consent: Dict[str, Any] = {}

    for field, value, lineno in entries:
        # ------------------------------------------------------------- case
        if field == "court":
            name, city = (value.split(",", 1) + [""])[:2]
            case["court"]["name"] = name.strip()
            if city.strip():
                case["court"]["city_line"] = city.strip()

        elif field == "judge":
            case["court"]["judge"] = value

        elif field == "docket":
            bits = value.split()
            if len(bits) >= 2:
                case["docket"]["type"] = " ".join(bits[:-1])
                case["docket"]["number"] = bits[-1]
            else:
                case["docket"]["number"] = value

        elif field in ("client", "client_applicant", "client_respondent",
                       "client_defendant"):
            name, gender = _person(value)
            case["client"]["name"] = name
            if gender:
                case["client"]["gender"] = gender
            case["client"]["role"] = {
                "client_respondent": "respondent",
                "client_defendant": "defendant",
            }.get(field, "applicant")

        elif field == "counsel":
            name, gender = _person(value)
            match = re.search(r"מ\.?\s*ר\.?\s*(\d+)", name)
            if match:
                case["counsel"]["license"] = match.group(1)
                name = name[: match.start()].strip().rstrip(",")
            case["counsel"]["name"] = name
            if gender:
                case["counsel"]["gender"] = gender

        elif field in ("address", "phone", "fax", "email"):
            case["counsel"][field] = value

        elif field == "opponent":
            case["opponent"]["name"] = value

        elif field == "opponent_counsel":
            case["opponent"]["counsel"] = value

        elif field == "co_parties":
            parties = []
            for item in (value if isinstance(value, list) else [value]):
                label, counsel = _split_dash(item)
                entry = {"label": label}
                if counsel:
                    entry["counsel"] = counsel
                parties.append(entry)
            if parties:
                case["co_parties"] = parties

        # ---------------------------------------------------------- request
        elif field == "type":
            resolved = _match(value, REQUEST_TYPE_WORDS, "סוג בקשה", problems, lineno)
            if resolved:
                request["type"] = resolved
                if value.strip().endswith("דיונים"):
                    request["modifiers"]["plural"] = True

        elif field in ("urgent", "amended", "plural"):
            request["modifiers"][field] = value.strip().lower() in YES_WORDS

        elif field == "agreed_flag":
            request["modifiers"]["agreed"] = value.strip().lower() in YES_WORDS

        elif field == "title":
            request["title_override"] = value

        elif field == "opening":
            request["opening_override"] = value

        elif field == "hearing":
            head, kind = (value.split(",", 1) + [""])[:2]
            date = _DATE.search(head)
            time = _TIME.search(head)
            if date:
                hearing["date"] = date.group(1)
            if time:
                hearing["time"] = time.group(1)
            if kind.strip():
                hearing["kind"] = kind.strip()
            elif not date and not time:
                # no date and no time — the whole value names the hearing kind
                hearing["kind"] = head.strip()

        elif field == "new_time":
            match = _TIME.search(value)
            hearing["new_time"] = match.group(1) if match else value

        elif field == "prior_decision":
            head, summary = _split_dash(value)
            date = _DATE.search(head)
            request["prior_decision"] = {
                "date": date.group(1) if date else None,
                "summary": (summary or (None if date else head)) or None,
            }

        elif field == "background":
            items = []
            for item in (value if isinstance(value, list) else [value]):
                if item.strip() in ("[דיון]", "[hearing]", "[הדיון]"):
                    items.append({"ref": "hearing"})
                    continue
                match = _DATE.match(item.strip())
                if match:
                    items.append({"date": match.group(1),
                                  "text": item.strip()[match.end():].strip()})
                else:
                    items.append({"text": item.strip()})
            request["background"] = items

        elif field == "reason":
            head, details = _split_dash(value)
            resolved = _match(head, REASON_WORDS, "נימוק", problems, lineno)
            reason["category"] = resolved or "custom"
            if details:
                reason["details"] = details
            elif resolved is None:
                reason["details"] = value

        elif field == "attachment":
            reason["attachment"] = value

        elif field == "clashes":
            clashes = []
            for item in (value if isinstance(value, list) else [value]):
                entry: Dict[str, Any] = {}
                time = _TIME.search(item)
                if time:
                    entry["time"] = time.group(1)
                    item = item.replace(time.group(1), "").strip().rstrip(",")
                court, rest = _split_dash(item)
                if court:
                    entry["court"] = court
                # rest is "docket, kind"
                bits = [b.strip() for b in rest.split(",") if b.strip()]
                if bits:
                    entry["docket"] = bits[0]
                if len(bits) > 1:
                    entry["kind"] = bits[1]
                clashes.append(entry)
            reason["clashing_cases"] = clashes

        elif field == "consent":
            head, name = _split_dash(value)
            resolved = _match(head, CONSENT_WORDS, "עמדת הצד שכנגד", problems, lineno)
            consent["status"] = resolved or "none"
            if name:
                consent["counsel_name"] = name

        elif field == "consent_quote":
            consent["quote"] = value

        elif field == "co_consents":
            entries_out = []
            for item in (value if isinstance(value, list) else [value]):
                who, position = _split_dash(item)
                role, name = (who.split(",", 1) + [""])[:2]
                status = _match(position, CONSENT_WORDS, "עמדה", problems, lineno) \
                    if position else "agreed"
                entries_out.append({
                    "name": (name or role).strip(),
                    "role": role.strip() if name else None,
                    "status": status or "agreed",
                })
            request["co_counsel_consents"] = entries_out

        elif field == "dates":
            items = value if isinstance(value, list) else [
                d.strip() for d in value.split("|")
            ]
            dates = []
            for item in items:
                if not item.strip():
                    continue
                entry: Dict[str, Any] = {}
                date = _DATE.search(item)
                entry["date"] = date.group(1) if date else item.strip()
                time = _TIME.search(item)
                if time:
                    key = "at_time" if "בשעה" in item else "from_time"
                    entry[key] = time.group(1)
                dates.append(entry)
            request["proposed_dates"] = dates

        elif field == "length":
            request["postponement_length"] = value

        elif field == "coordinated":
            request["coordinated_with_all_counsel"] = value.strip().lower() in YES_WORDS

        elif field in ("relief", "subject", "deadline", "duration"):
            request[field] = value

        elif field == "retroactive":
            request["retroactive"] = value.strip().lower() in YES_WORDS

        elif field == "paragraphs":
            request["extra_paragraphs"] = (
                value if isinstance(value, list) else [value]
            )

        elif field == "attachments":
            request["attachments"] = value if isinstance(value, list) else [value]

        elif field == "filing_date":
            request["filing_date"] = value

    if hearing:
        request["hearing"] = hearing
    if reason:
        request["reason"] = reason
    if consent:
        request["consent"] = consent

    return {"case": case, "request": request, "render": {"layout": "A"}}, problems


# ---------------------------------------------------------------------------
# the reverse direction, for the "load an existing case" button
# ---------------------------------------------------------------------------

_TYPE_LABELS = {v: k for k, v in reversed(list(REQUEST_TYPE_WORDS.items()))}
_REASON_LABELS = {v: k for k, v in reversed(list(REASON_WORDS.items()))}
_CONSENT_LABELS = {v: k for k, v in reversed(list(CONSENT_WORDS.items()))}
_GENDER_LABELS = {"m": "זכר", "f": "נקבה", "mp": "רבים", "fp": "רבות"}


def to_text(spec: Dict[str, Any]) -> str:
    """Render a spec dict back into the text format."""
    case = spec.get("case") or {}
    request = spec.get("request") or {}
    court = case.get("court") or {}
    docket = case.get("docket") or {}
    client = case.get("client") or {}
    counsel = case.get("counsel") or {}
    opponent = case.get("opponent") or {}
    lines: List[str] = ["# פרטי התיק"]

    court_line = court.get("name", "")
    if court.get("city_line"):
        court_line += ", " + court["city_line"]
    lines.append("בית משפט: " + court_line)
    if court.get("judge"):
        lines.append("שופט: " + court["judge"])
    lines.append("תיק: %s %s" % (docket.get("type", ""), docket.get("number", "")))

    name = client.get("name", "")
    gender = _GENDER_LABELS.get(client.get("gender", "m"))
    key = {"respondent": "משיב", "defendant": "נאשם"}.get(client.get("role"), "לקוח")
    lines.append("%s: %s (%s)" % (key, name, gender))

    who = counsel.get("name", "")
    if counsel.get("license"):
        who += ", מ.ר. " + counsel["license"]
    lines.append('עו"ד: ' + who)
    for field, label in (("address", "כתובת"), ("phone", "טלפון"),
                         ("fax", "פקס"), ("email", 'דוא"ל')):
        if counsel.get(field):
            lines.append("%s: %s" % (label, counsel[field]))
    if opponent.get("name"):
        lines.append("משיבה: " + opponent["name"])
    if opponent.get("counsel"):
        lines.append('ב"כ משיבה: ' + opponent["counsel"])
    for party in case.get("co_parties") or []:
        lines.append("נאשמים נוספים:")
        break
    for party in case.get("co_parties") or []:
        lines.append("- %s — %s" % (party.get("label", ""), party.get("counsel", "")))

    lines += ["", "# הבקשה"]
    lines.append("סוג: " + _TYPE_LABELS.get(request.get("type"), "דחיית דיון"))

    mods = request.get("modifiers") or {}
    for field, label in (("urgent", "דחוף"), ("agreed", "בהסכמה"),
                         ("amended", "מתוקנת"), ("plural", "דיונים")):
        if mods.get(field):
            lines.append(label + ": כן")

    if request.get("title_override"):
        lines.append("כותרת: " + request["title_override"])

    hearing = request.get("hearing") or {}
    if hearing.get("date") or hearing.get("kind"):
        text = hearing.get("date", "")
        if hearing.get("time"):
            text += " בשעה " + hearing["time"]
        if hearing.get("kind"):
            text += (", " if text else "") + hearing["kind"]
        lines.append("דיון: " + text)
    if hearing.get("new_time"):
        lines.append("שעה חדשה: " + hearing["new_time"])

    prior = request.get("prior_decision") or {}
    if prior.get("date") or prior.get("summary"):
        if prior.get("date") and prior.get("summary"):
            lines.append("החלטה קודמת: %s — %s" % (prior["date"], prior["summary"]))
        else:
            lines.append("החלטה קודמת: " + (prior.get("date") or prior["summary"]))

    background = request.get("background") or []
    if background:
        lines.append("רקע:")
        for item in background:
            if isinstance(item, dict) and item.get("ref") == "hearing":
                lines.append("- [דיון]")
            elif isinstance(item, dict):
                prefix = (item.get("date") + " ") if item.get("date") else ""
                lines.append("- " + prefix + item.get("text", ""))
            else:
                lines.append("- " + str(item))

    reason = request.get("reason") or {}
    if reason.get("category") or reason.get("details"):
        label = _REASON_LABELS.get(reason.get("category"), "אחר")
        text = label + (" — " + reason["details"] if reason.get("details") else "")
        lines.append("נימוק: " + text)
    if reason.get("attachment"):
        lines.append("אסמכתא: " + reason["attachment"])
    if reason.get("clashing_cases"):
        lines.append("דיונים מקבילים:")
        for clash in reason["clashing_cases"]:
            tail = ", ".join(x for x in (clash.get("docket"), clash.get("kind"),
                                         clash.get("time")) if x)
            lines.append("- " + clash.get("court", "")
                         + ((" — " + tail) if tail else ""))

    consent = request.get("consent") or {}
    if consent.get("status") and consent["status"] != "none":
        label = _CONSENT_LABELS.get(consent["status"], "אין")
        if consent.get("counsel_name"):
            label += " — " + consent["counsel_name"]
        lines.append("הסכמה: " + label)
    if consent.get("quote"):
        lines.append("ציטוט: " + consent["quote"])

    co_consents = request.get("co_counsel_consents") or []
    if co_consents:
        lines.append("הסכמות נוספות:")
        for entry in co_consents:
            who = entry.get("role") or ""
            if who and entry.get("name"):
                who += ", " + entry["name"]
            elif not who:
                who = entry.get("name", "")
            position = _CONSENT_LABELS.get(entry.get("status"), "מסכים")
            lines.append("- %s — %s" % (who, position))

    dates = request.get("proposed_dates") or []
    if dates:
        lines.append("מועדים:")
        for entry in dates:
            if isinstance(entry, str):
                lines.append("- " + entry)
                continue
            text = entry.get("date", "")
            if entry.get("from_time"):
                text += " מ-" + entry["from_time"]
            elif entry.get("at_time"):
                text += " בשעה " + entry["at_time"]
            lines.append("- " + text)

    for field, label in (("postponement_length", "אורך דחייה"), ("relief", "סעד"),
                         ("subject", "נושא"), ("deadline", "עד תאריך"),
                         ("duration", "אורך ארכה"), ("filing_date", "תאריך הגשה")):
        if request.get(field):
            lines.append("%s: %s" % (label, request[field]))
    if request.get("retroactive"):
        lines.append("בדיעבד: כן")
    if request.get("coordinated_with_all_counsel"):
        lines.append("תואם עם כולם: כן")

    if request.get("extra_paragraphs"):
        lines.append("פסקאות:")
        for para in request["extra_paragraphs"]:
            lines.append("- " + para)
    if request.get("attachments"):
        lines.append('מצ"ב:')
        for item in request["attachments"]:
            lines.append("- " + item)

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# field reference, for the in-app help panel
# ---------------------------------------------------------------------------

FIELD_HELP = [
    ("court", ["בית משפט"], "שם בית המשפט, פסיק, ואז העיר"),
    ("judge", ["שופט"], "שם השופט/ת — לא חובה"),
    ("docket", ["תיק"], 'סוג ומספר, למשל ת"פ 11111-01-25'),
    ("client", ["לקוח", "מבקש", "משיב", "נאשם"],
     "שם הלקוח ובסוגריים המגדר: (זכר) (נקבה) (רבים) (רבות). המילה שבחרת קובעת את תפקידו"),
    ("counsel", ['עו"ד'], "שם עורך הדין, ואם יש — מ.ר. ומספר"),
    ("address", ["כתובת", "טלפון", "פקס", 'דוא"ל'], "פרטי המשרד, כל אחד בשורה"),
    ("opponent", ["משיבה", 'ב"כ משיבה'], "הצד שכנגד ובא כוחו"),
    ("co_parties", ["נאשמים נוספים"], 'רשימה: - נאשמת 2 — חיים גל'),
    ("type", ["סוג"],
     "דחיית דיון · ביטול דיון · פטור מהתייצבות · שינוי שעה · ייתור · "
     "מועד מוצע · ארכה · הסדר דיוני · זימון מחדש · העלאת פרוטוקול"),
    ("modifiers", ["דחוף", "בהסכמה", "מתוקנת", "דיונים"], "כן / לא — משנים רק את הכותרת"),
    ("hearing", ["דיון"], "תאריך, שעה, ואחרי פסיק סוג הדיון: 20.10.2025 בשעה 12:00, הוכחות"),
    ("new_time", ["שעה חדשה"], "לבקשת שינוי שעה"),
    ("prior_decision", ["החלטה קודמת"], "תאריך — תמצית ההחלטה"),
    ("background", ["רקע"],
     "רשימה כרונולוגית. שורה שמתחילה בתאריך מקבלת ״ביום״. [דיון] מרחיב "
     "למשפט התקן על קביעת הדיון"),
    ("reason", ["נימוק"],
     "קטגוריה, ואחרי מקף נוסח משלך: רפואי · נסיבות אישיות · דיונים מקבילים · "
     'חו"ל · תסקיר · קהילתי · מו"מ · זימון · אירוע משפחתי · אחר'),
    ("attachment", ["אסמכתא"], 'נכנס בסוגריים בסוף הנימוק כ״מצ"ב״'),
    ("clashes", ["דיונים מקבילים"], "רשימה: - בית המשפט המחוזי — ת\"פ 90909-09-21, הוכחות, 13:00"),
    ("consent", ["הסכמה"],
     "מסכים · מתנגד · שיקול דעת · לא הושג · תואם · אין — ואחרי מקף שם ב״כ"),
    ("consent_quote", ["ציטוט"], "ציטוט מדויק של עמדת הצד שכנגד"),
    ("co_consents", ["הסכמות נוספות"], 'רשימה: - ב"כ נאשמת 2, חיים גל — מסכים'),
    ("dates", ["מועדים"], "רשימה או מופרד ב-| : 1.12.2025 מ-11:30"),
    ("length", ["אורך דחייה"], 'למשל "כחודש ימים"'),
    ("coordinated", ["תואם עם כולם"], "כן — מוסיף משפט שהמועדים תואמו עם כלל הסניגורים"),
    ("relief", ["סעד"], "הסעד המבוקש — להסדר דיוני ולבקשה חופשית"),
    ("subject", ["נושא"], "מטרת הארכה / הגורם המזמן / מה להעלות לנט המשפט"),
    ("deadline", ["עד תאריך", "אורך ארכה", "בדיעבד"], "לבקשת ארכה"),
    ("paragraphs", ["פסקאות"], "רשימת פסקאות חופשיות — נכנסות לפני הפסקה המבצעת"),
    ("attachments", ['מצ"ב'], 'רשימת נספחים — שורת "מצ"ב" נפרדת בסוף'),
    ("title", ["כותרת", "פתיחה"], "דריסה מלאה של הכותרת או של פסקת הפתיחה"),
    ("filing_date", ["תאריך הגשה"], "קובע את חותמת התאריך בשם הקובץ"),
]

# Hebrew labels for the request-type picker, in the order they appear in the UI
TYPE_LABELS = [
    ("postpone_hearing", "דחיית דיון"),
    ("cancel_hearing", "ביטול דיון"),
    ("exempt_appearance", "פטור מהתייצבות"),
    ("change_hearing_time", "שינוי שעת דיון"),
    ("obviate_hearing", "ייתור הדיון"),
    ("propose_date", "מועד מוצע"),
    ("extension_of_time", "ארכה"),
    ("procedural_order", "הסדר דיוני"),
    ("re_summon", "זימון מחדש"),
    ("upload_protocol", "העלאת פרוטוקול"),
    ("free_form", "בקשה חופשית"),
]


# ---------------------------------------------------------------------------
# the integration contract
#
# What another system needs in order to feed courtreq: a fully-populated
# example of each input format, plus the closed value lists. Built from the
# live vocabularies so it cannot drift from what the parser actually accepts.
# ---------------------------------------------------------------------------

TEXT_TEMPLATE = """\
# ---- פרטי התיק — קבועים, נשלחים בכל בקשה בתיק ----
בית משפט: בבית המשפט השלום, ברמלה/ראשון לציון
שופט: א. לביא
תיק: ת"פ 11111-01-25
לקוח: מרים לוי (נקבה)
עו"ד: טליה גרידיש, מ.ר. 27517
כתובת: מרח' דרך מאיר וייסגל 2, פארק המדע רחובות
טלפון: 052-3307111
פקס: 0773179346
משיבה: מדינת ישראל
ב"כ משיבה: רבקה אבן
נאשמים נוספים:
- נאשמת 2 — חיים גל

# ---- הבקשה ----
סוג: דחיית דיון
תאריך הגשה: 19.10.2025
דחוף: כן
בהסכמה: כן
דיון: 20.10.2025 בשעה 12:00, טיעונים לעונש
החלטה קודמת: 24.3.2026 — דחיית הדיון ליום 30.4.2026
רקע:
- 23.3.2025 הוגש כתב האישום בתיק שבנדון
- [דיון]
נימוק: קהילתי — נוסח חופשי שגובר על ברירת המחדל של הקטגוריה
אסמכתא: אישור מיום 6.7.2026
דיונים מקבילים:
- בית המשפט המחוזי מרכז — ת"פ 90909-09-21, הוכחות, 13:00
הסכמה: מסכים — אבי בר
ציטוט: הסכמה לדחייה של שבוע
הסכמות נוספות:
- ב"כ נאשמת 2, חיים גל — מסכים
מועדים:
- 1.12.2025 מ-11:30
- 8.12.2025 מ-11:30
אורך דחייה: כחודש ימים
תואם עם כולם: כן
פסקאות:
- פסקה חופשית שתיכנס לפני הפסקה המבצעת
מצ"ב:
- תסקיר שירות מבחן
"""

# fields that only apply to particular request types
TEXT_TEMPLATE_EXTRA = """\
# ---- שדות לפי סוג בקשה ----
שעה חדשה: 10:00          # שינוי שעת דיון
סעד: חקירתו של המבקש     # הסדר דיוני / בקשה חופשית
נושא: ממונה על עבודות השירות   # ארכה / זימון מחדש / העלאת פרוטוקול
עד תאריך: 10.9.2024      # ארכה
אורך ארכה: יום אחד בלבד  # ארכה
בדיעבד: כן               # ארכה
כותרת: כותרת מלאה במקום זו הנגזרת אוטומטית
פתיחה: פסקת פתיחה מלאה במקום זו הנגזרת אוטומטית
"""


def contract() -> Dict[str, Any]:
    """Everything an integrating system needs, in one object."""
    return {
        "text": {
            "template": TEXT_TEMPLATE,
            "extra": TEXT_TEMPLATE_EXTRA,
            "rules": [
                "שורה אחת לכל שדה, בצורה  שדה: ערך",
                "שדה עם נקודתיים ובלי ערך פותח רשימה של שורות שמתחילות ב־ -",
                "# בתחילת שורה = הערה. שורות ריקות מתעלמים מהן",
                "סדר השדות אינו משנה",
                "שדה לא מוכר מדווח כאזהרה ולא נבלע בשקט",
            ],
        },
        "vocabularies": {
            "סוג": dict(TYPE_LABELS),
            "נימוק": {label: code for label, code in REASON_WORDS.items()},
            "הסכמה": {label: code for label, code in CONSENT_WORDS.items()},
            "מגדר": {label: code for label, code in GENDER_WORDS.items()},
        },
        "fields": [
            {"keys": keys, "hint": hint} for _, keys, hint in FIELD_HELP
        ],
        "endpoints": [
            {"method": "POST", "path": "/app/compose",
             "body": '{"text": "<הטקסט>", "type": null}',
             "returns": "spec, document, filename, problems, errors, warnings"},
            {"method": "POST", "path": "/app/docx",
             "body": "<ה-spec שחזר מ-/app/compose>",
             "returns": "קובץ .docx, שם הקובץ ב-Content-Disposition"},
            {"method": "POST", "path": "/app/gdoc",
             "body": "<ה-spec שחזר מ-/app/compose>",
             "returns": '{"id", "name", "url"} — מסמך Google Docs חדש'},
            {"method": "POST", "path": "/validate",
             "body": "<spec>", "returns": '{"valid", "errors", "warnings"}'},
            {"method": "GET", "path": "/schema",
             "body": "", "returns": "ה-JSON Schema המלא"},
        ],
    }
