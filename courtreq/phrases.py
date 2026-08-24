# -*- coding: utf-8 -*-
"""Phrase bank.

Every sentence here was lifted from a filing the office actually sent to court.
The comment above each block names the source file under
``I:\\Shared drives\\משרד``. When you change wording, change it here — the
recipes only decide which phrase goes where, never how it reads.
"""

from __future__ import annotations

from typing import List, Optional

from . import lexicon as lx
from .models import Spec

# ---------------------------------------------------------------------------
# context helper
# ---------------------------------------------------------------------------


class Ctx:
    """Bundles the spec with the inflections the phrase builders keep needing."""

    def __init__(self, spec: Spec):
        self.spec = spec
        self.case = spec.case
        self.req = spec.request
        self.client = spec.case.client
        self.counsel = spec.case.counsel

        self.party = lx.party_label(self.client.role, self.client.gender)
        self.party_bare = self.party[1:] if self.party.startswith("ה") else self.party
        self.plural = self.req.modifiers.plural
        self.hearing_noun = lx.hearing_noun(self.req.hearing.kind, self.plural)

    def cw(self, key: str) -> str:
        """Inflected word agreeing with the client."""
        return lx.word(key, self.client.gender)

    def lw(self, key: str) -> str:
        """Inflected word agreeing with the undersigned counsel."""
        return lx.word(key, self.counsel.gender)


# ---------------------------------------------------------------------------
# titles
# source: "33333-03-22 בקשה בהסכמה לדחיית דיון 19102025.docx" (בקשה דחופה בהסכמה
#         לדחיית דיון), "בקשה מתוקנת לדחיית דיון" from
#         "בקשה לדחות דיון גישור 66666-06-26 06072026.docx"
# ---------------------------------------------------------------------------

_TITLE_CORE = {
    "postpone_hearing": ("לדחיית דיון", "לדחיית דיונים"),
    "cancel_hearing": ("לביטול דיון", "לביטול דיונים"),
    "exempt_appearance": ("לפטור מהתייצבות", "לפטור מהתייצבות"),
    "change_hearing_time": ("לשינוי שעת דיון", "לשינוי שעות הדיונים"),
    "obviate_hearing": ("לייתור הדיון", "לייתור הדיונים"),
    "extension_of_time": ("לארכה", "לארכה"),
    "procedural_order": ("לקביעת הסדר דיוני", "לקביעת הסדר דיוני"),
    "re_summon": ("לזימון מחדש", "לזימון מחדש"),
    "upload_protocol": ("להעלאת פרוטוקול ומוצגים לנט המשפט", "להעלאת פרוטוקול ומוצגים לנט המשפט"),
}


def title(ctx: Ctx) -> str:
    r = ctx.req
    if r.title_override:
        return r.title_override

    if r.type == "propose_date":
        # source: "מועד מוצע 66666-06-26 07072026.docx"
        return "מועד מוצע לדיון נדחה"
    if r.type == "free_form":
        return "בקשה"

    core = _TITLE_CORE.get(r.type, ("", ""))[1 if r.modifiers.plural else 0]

    parts = ["בקשה"]
    if r.modifiers.amended:
        parts.append("מתוקנת")
    if r.modifiers.urgent:
        parts.append("דחופה")
    if r.modifiers.agreed:
        parts.append("בהסכמה")
    parts.append(core)

    text = " ".join(p for p in parts if p)
    if r.type == "obviate_hearing" and r.hearing.date:
        # source: "בקשה לייתור הדיון הקבוע ליום 30.3.2025"
        text += " הקבוע ליום " + r.hearing.date
    return text


# ---------------------------------------------------------------------------
# opening paragraph
# One sentence that states the whole request and hands off to the numbered list.
# source: every filing in the corpus opens this way.
# ---------------------------------------------------------------------------

_HANDOFF_REASONS = "והכל מהטעמים שיפורטו להלן:"
_HANDOFF_DETAIL = "והכל כפי שיפורט להלן;"
_HANDOFF_AS_DETAILED = "והכל כמפורט להלן;"


def _reason_tail(ctx: Ctx, party_named: bool = False) -> str:
    """Short reason clause folded into the opening sentence.

    ``party_named`` says the opening already named the client, so the clause
    does not repeat it.
    """
    r = ctx.req
    cat = r.reason.category
    if cat == "medical":
        return "בשל מצב רפואי" if party_named else "בשל מצב רפואי של " + ctx.party
    if cat == "medical_family":
        return "בשל מצב רפואי של בן משפחה"
    if cat in ("counsel_personal", "counsel_abroad"):
        return "בשל נסיבות אישיות של " + lx.UNDERSIGNED
    if cat == "counsel_clash":
        return "בשל דיונים קודמים שנקבעו " + lx.UNDERSIGNED_TO
    if cat == "probation_report":
        return "בהתאם לתסקיר שירות המבחן"
    if cat == "community_court":
        return "בשל בחינת העברת התיק לבית המשפט הקהילתי"
    if cat == "negotiation":
        return "בשל מגעים בין הצדדים"
    if cat == "summons":
        return "בשל זימון שנקבע " + ctx.cw("to_him")
    return ""


def _prefix_prior_decision(ctx: Ctx) -> Optional[str]:
    """Filings that answer a court decision open by pointing at it.

    source: "בקשה לדחות דיון 11111-01-25 29032026.docx",
            "בקשה לשינוי שעת דיון 11111-01-25 26062026.docx"
    """
    pd = ctx.req.prior_decision
    if not pd.date and not pd.summary:
        return None
    text = "בהמשך להחלטת " + lx.COURT
    if pd.date:
        text += " מיום " + pd.date
    if pd.summary:
        text += " בדבר " + pd.summary
    return text


def opening(ctx: Ctx) -> str:
    r = ctx.req
    if r.opening_override:
        return r.opening_override

    builder = _OPENINGS.get(r.type)
    if builder is None:
        builder = _opening_free_form
    return builder(ctx)


def _opening_postpone(ctx: Ctx) -> str:
    # source: "33333-03-22 בקשה בהסכמה לדחיית דיון 19102025.docx"
    r = ctx.req
    prefix = _prefix_prior_decision(ctx)
    verb = "לדחות את מועד " + ctx.hearing_noun if prefix else "לדחות את " + ctx.hearing_noun

    if prefix:
        head = prefix + ", מבוקש בזאת " + verb
    else:
        head = lx.COURT + " מתבקש בזאת " + verb
        if r.hearing.date:
            head += " הקבוע ליום " + r.hearing.date

    tail = _reason_tail(ctx)
    if tail:
        head += ", " + tail
    if r.modifiers.agreed and not tail:
        head += " בהסכמה"
    return head + ", " + _HANDOFF_REASONS


def _opening_cancel(ctx: Ctx) -> str:
    # source: "בקשה לביטול דיון 55555-05-21 08102024.docx"
    r = ctx.req
    head = lx.COURT + " מתבקש בזאת להורות על ביטול " + ctx.hearing_noun
    if r.hearing.date:
        head += " הקבוע ליום " + r.hearing.date
    tail = _reason_tail(ctx)
    if tail:
        head += " " + tail
    return head + ", " + _HANDOFF_REASONS


def _opening_exempt(ctx: Ctx) -> str:
    # source: "בקשה לפטור מהתייצבות 11111-01-25 17092025.docx"
    r = ctx.req
    head = lx.COURT + " מתבקש בזאת לפטור את " + ctx.party + " מהתייצבות"
    if r.hearing.date:
        head += " לדיון הקבוע ליום " + r.hearing.date
    tail = _reason_tail(ctx, party_named=True)
    if tail:
        head += " " + tail
    return head + ", " + _HANDOFF_REASONS


def _opening_change_time(ctx: Ctx) -> str:
    # source: "בקשה לשינוי שעת דיון 11111-01-25 26062026.docx"
    r = ctx.req
    prefix = _prefix_prior_decision(ctx)
    if prefix:
        head = prefix
    else:
        head = "בהמשך להחלטת בית המשפט על קביעת מועד דיון"
        if r.hearing.date:
            head += " ליום " + r.hearing.date
        if r.hearing.time:
            head += " בשעה " + r.hearing.time
    head += ", מבוקש בזאת לשנות את שעת הדיון לשעה " + (r.hearing.new_time or "")
    if r.modifiers.agreed:
        head += ", על דעת " + _consent_party(ctx)
    return head + ", " + _HANDOFF_DETAIL


def _opening_obviate(ctx: Ctx) -> str:
    # source: "בקשה לייתור הדיון 11111-01-25 27032025.docx"
    r = ctx.req
    head = lx.COURT + " מתבקש בזאת להורות על ייתור הדיון"
    if r.hearing.date:
        head += " הקבוע ליום " + r.hearing.date
    return head + ", " + _HANDOFF_REASONS


def _opening_propose_date(ctx: Ctx) -> str:
    # source: "מועד מוצע 66666-06-26 07072026.docx"
    r = ctx.req
    prefix = _prefix_prior_decision(ctx) or ("בהמשך להחלטת " + lx.COURT)
    head = prefix + ", מבוקש בזאת"
    if r.coordinated_with_all_counsel:
        head += ", ולאחר תיאום עם יומני יתר הצדדים"
        names = _co_counsel_names(ctx)
        if names:
            head += ", ובהם " + names
    head += ", לקבוע, אם אפשר, " + lx.hearing_noun_indefinite(r.hearing.kind)
    if r.proposed_dates:
        first = r.proposed_dates[0]
        head += " ליום " + first.date
        if first.from_time:
            head += " החל משעה " + first.from_time
        elif first.at_time:
            head += " בשעה " + first.at_time
    return head + "."


def _opening_extension(ctx: Ctx) -> str:
    # source: "בקשה לארכה לתגובה להתנגדות לתיקון כתב האישום 22222-02-20 10092024.docx"
    r = ctx.req
    head = lx.COURT + " מתבקש בזאת לאשר"
    if r.retroactive:
        head += " בדיעבד"
    head += " ארכה"
    if r.duration:
        head += " בת " + r.duration
    if r.deadline:
        head += ", עד ליום " + r.deadline
    if r.subject:
        head += ", " + r.subject
    return head + ", " + _HANDOFF_AS_DETAILED


def _opening_procedural(ctx: Ctx) -> str:
    # source: "22222-02-20 בקשה בקשה לקביעת הסדר דיוני 24012026 2.docx"
    r = ctx.req
    head = lx.COURT + " מתבקש להורות על " + (r.relief or "")
    return head.rstrip() + ", " + _HANDOFF_DETAIL


def _opening_re_summon(ctx: Ctx) -> str:
    # source: "33333-03-22 בקשה לזימון מחדש 06052026.docx"
    r = ctx.req
    authority = r.subject or "הגורם המזמן"
    return (
        lx.COURT + " מתבקש בזאת להורות ל" + authority + " לזמן מחדש את " + ctx.party
        + ", והכל מן הטעמים המפורטים להלן;"
    )


def _opening_upload_protocol(ctx: Ctx) -> str:
    # source: "בקשה להעלאת פרוטוקול ומוצגים לנט המשפט 22222-02-20 07122023.docx"
    r = ctx.req
    what = r.subject or "הפרוטוקול והמוצגים"
    return (
        lx.COURT + " מתבקש להורות למזכירות בית המשפט להעלות את " + what
        + " לנט המשפט, " + _HANDOFF_AS_DETAILED
    )


def _opening_free_form(ctx: Ctx) -> str:
    r = ctx.req
    if r.relief:
        return lx.COURT + " מתבקש בזאת " + r.relief + ", " + _HANDOFF_DETAIL
    return lx.COURT + " מתבקש בזאת כמפורט להלן;"


_OPENINGS = {
    "postpone_hearing": _opening_postpone,
    "cancel_hearing": _opening_cancel,
    "exempt_appearance": _opening_exempt,
    "change_hearing_time": _opening_change_time,
    "obviate_hearing": _opening_obviate,
    "propose_date": _opening_propose_date,
    "extension_of_time": _opening_extension,
    "procedural_order": _opening_procedural,
    "re_summon": _opening_re_summon,
    "upload_protocol": _opening_upload_protocol,
    "free_form": _opening_free_form,
}


# ---------------------------------------------------------------------------
# background items
# source: every filing opens its list with "ביום X ..." / "בית המשפט הנכבד קבע..."
# ---------------------------------------------------------------------------


def background_items(ctx: Ctx) -> List[str]:
    out = []
    for b in ctx.req.background:
        if b.ref == "hearing":
            standard = hearing_set_item(ctx)
            if standard:
                out.append(standard)
            continue
        text = b.text.strip()
        if not text:
            continue
        if b.date:
            text = "ביום " + b.date + " " + text
        if not text.endswith((".", ";", ":", "!", "?")):
            text += "."
        out.append(text)
    return out


def hearing_set_item(ctx: Ctx) -> Optional[str]:
    """"The court set a hearing for ..." — the standard first list item.

    source: "בית המשפט הנכבד קבע דיון הקראה ליום 18.9.2025."
            ("בקשה לפטור מהתייצבות 11111-01-25 17092025.docx")
    """
    h = ctx.req.hearing
    if not h.date:
        return None
    text = lx.COURT + " קבע "
    text += "דיון " + h.kind if h.kind else "דיון"
    text += " ליום " + h.date
    if h.time:
        text += " בשעה " + h.time
    return text + "."


# ---------------------------------------------------------------------------
# reason item
# source: reference/reasons.md in the hearing-postponement skill, cross-checked
#         against the wording actually used in each corpus filing.
# ---------------------------------------------------------------------------


def reason_item(ctx: Ctx) -> Optional[str]:
    """The reason sentence.

    ``reason.details``, when supplied, is used verbatim — the categories below
    are the fallback wording for when the caller has nothing case-specific to
    say. ``counsel_clash`` is the exception: it always builds from the
    structured ``clashing_cases`` list.
    """
    r = ctx.req
    cat = r.reason.category
    details = (r.reason.details or "").strip()

    if cat == "counsel_clash":
        text = _clash_text(ctx)
        if details:
            text += ". " + details
    elif details:
        text = details
    elif cat == "medical":
        # source: "בקשה לדחות דיון גישור 66666-06-26 06072026.docx"
        text = "בשל מצב רפואי נבצר מ" + ctx.party + " להתייצב לדיון במועד שנקבע"
    elif cat == "medical_family":
        fem = ctx.client.gender in ("f", "fp")
        text = (ctx.party + " סועד" + ("ת" if fem else "") + " בימים אלה בן משפחה, "
                "ונדרש" + ("ת" if fem else "") + " להתלוות אליו לטיפול רפואי")
    elif cat == "counsel_personal":
        # source: "בקשה לדחיית דיון תפ 19191-09-20 08052023.docx"
        text = ("בשל נסיבות אישיות של " + lx.UNDERSIGNED + ", לא " + ctx.lw("will_be_able")
                + " להתייצב לדיון במועד שנקבע")
    elif cat == "counsel_abroad":
        # source: "בקשה לדחות דיון 11111-01-25 29032026.docx"
        text = ("בצר " + lx.UNDERSIGNED_TO + " הרי שבמועד זה " + ctx.lw("expects_to")
                + " לשהות בחו\"ל, ועל כן " + ctx.lw("unable_to_attend") + " לדיון")
    elif cat == "probation_report":
        # source: "44444-04-24 בקשה לדחיית דיון 06032025.docx"
        text = "הוגש תסקיר שירות מבחן, ובו המלצה על דחיית הדיון לצורך השלמת הבדיקה"
    elif cat == "community_court":
        # source: "33333-03-22 בקשה בהסכמה לדחיית דיון 19102025.docx"
        text = ("בין הצדדים מתקיים שיח ובדיקות באשר לאפשרות הסכמה להעברת התיק "
                "לבית המשפט הקהילתי, והדבר דורש זמן נוסף")
    elif cat == "negotiation":
        # source: reference/reasons.md
        text = "הצדדים באו בדין ודברים ונדרשים לזמן נוסף כדי לבחון את הדברים"
    elif cat == "summons":
        text = "ל" + ctx.party_bare + " נקבע זימון לבדיקת התאמה למסגרת"
    elif cat == "family_event":
        text = "במועד שנקבע חל אירוע משפחתי אשר אינו ניתן לדחייה"
    elif cat == "administrative":
        text = "טרם בשלו התנאים לקיום הדיון במועד שנקבע"
    else:  # custom without details
        text = ""

    text = (text or "").strip()
    if not text:
        return None
    if r.reason.attachment:
        text += " (מצ\"ב " + r.reason.attachment + ")"
    if not text.endswith((".", ";", ":")):
        text += "."
    return text


def _clash_text(ctx: Ctx) -> str:
    """Counsel already has hearings booked at that slot.

    source: "בקשה בהסכמה לדחיית דיון גישור 24242-12-24 28072024.docx",
            "22222-02-20 בקשה לדחיית דיונים 02112025.docx"
    """
    cases = ctx.req.reason.clashing_cases
    lead = "בצר " + lx.UNDERSIGNED_TO + ", במועד זה "
    if not cases:
        return lead + "נקבעו זה מכבר דיונים אחרים אשר אין אפשרות לשנות את מועדם"

    rendered = []
    for c in cases:
        part = "דיון"
        if c.kind:
            part = "דיון " + c.kind
        if c.court:
            part += " ב" + c.court
        if c.docket:
            part += " בעניין " + c.docket
        if c.parties:
            part += " " + c.parties
        if c.time:
            part += " בשעה " + c.time
        rendered.append(part)

    verb = "נקבע זה מכבר " if len(rendered) == 1 else "נקבעו זה מכבר "
    return lead + verb + lx.join_list(rendered)


# ---------------------------------------------------------------------------
# consent items
# source: "ב"כ המשיבה, אבי בר, הסכים לארכה המבוקשת."
#         ("33333-03-22 בקשה בהסכמה לדחיית דיון 19102025.docx")
#         "ב״כ המשיבה, עו״ד סמי נסים: משאיר לשיקול דעת בית המשפט."
#         ("בקשה לדחות דיון גישור 66666-06-26 06072026.docx")
# ---------------------------------------------------------------------------


def _consent_party(ctx: Ctx) -> str:
    c = ctx.req.consent
    label = c.party_label or ctx.case.opponent.label
    return 'ב"כ ' + label


def _named(who: str, counsel_name: Optional[str]) -> str:
    """Set the counsel name off in commas, so the verb never trails a bare comma.

    with a name:    ב"כ המשיבה, עו"ד אבי בר, נתן הסכמתו
    without one:    ב"כ המשיבה נתן הסכמתו
    """
    if not counsel_name:
        return who
    return who + ', עו"ד ' + counsel_name + ","


def consent_item(ctx: Ctx) -> Optional[str]:
    c = ctx.req.consent
    if c.status == "none" and not c.quote:
        return None
    who = _named(_consent_party(ctx), c.counsel_name)
    plain = who.rstrip(",")
    g = c.counsel_gender

    if c.quote:
        return who + " " + lx.word("stated", g) + " כי עמדתו היא \u201c" + c.quote + "\u201d."
    if c.status == "agreed":
        return who + " " + lx.word("gave", g) + " " + lx.word("his_consent", g) + " לבקשה."
    if c.status == "discretion":
        return (who + " " + lx.word("stated", g) + " כי " + lx.word("he_she", g) + " "
                + lx.word("leaves", g) + " לשיקול דעת בית המשפט את ההחלטה בבקשה.")
    if c.status == "opposed":
        return who + " " + lx.word("objects", g) + " לבקשה."
    if c.status == "coordinated":
        return "המועדים המוצעים תואמו עם " + plain + "."
    if c.status == "not_obtained":
        # source: "בקשה לדחות דיון גישור 66666-06-26 06072026.docx"
        return ("בשל סד הזמנים הקצר, טרם עלה בידי " + lx.UNDERSIGNED
                + " לתאם את הבקשה עם " + plain + ".")
    return None


def co_counsel_items(ctx: Ctx) -> List[str]:
    out = []
    for cc in ctx.req.co_counsel_consents:
        if not cc.name:
            continue
        who = _named(cc.role, cc.name) if cc.role else 'עו"ד ' + cc.name
        plain = who.rstrip(",")
        if cc.status == "agreed":
            out.append(who + " " + lx.word("gave", cc.gender) + " "
                       + lx.word("his_consent", cc.gender) + " לבקשה.")
        elif cc.status == "discretion":
            out.append(who + " " + lx.word("leaves", cc.gender)
                       + " לשיקול דעת בית המשפט.")
        elif cc.status == "opposed":
            out.append(who + " " + lx.word("objects", cc.gender) + " לבקשה.")
        elif cc.status == "coordinated":
            out.append("המועדים המוצעים תואמו עם " + plain + ".")
    return out


def _co_counsel_names(ctx: Ctx) -> str:
    names = []
    c = ctx.req.consent
    if c.counsel_name:
        names.append('ב"כ ' + (c.party_label or ctx.case.opponent.label))
    for cc in ctx.req.co_counsel_consents:
        if cc.role:
            names.append(cc.role)
    return lx.join_list(names, "ו")


def coordination_item(ctx: Ctx) -> Optional[str]:
    """States that the proposed dates were cleared with everyone.

    source: "יובהר כי המועדים המוצעים, תואמו עם כלל הסניגורים..."
            ("בקשה לדחות דיון 11111-01-25 29032026.docx")
    """
    if not ctx.req.coordinated_with_all_counsel:
        return None
    return "יובהר כי המועדים המוצעים תואמו עם כלל הסניגורים בתיק."


# ---------------------------------------------------------------------------
# the "therefore" item and the proposed dates
# ---------------------------------------------------------------------------


def therefore_item(ctx: Ctx) -> Optional[str]:
    r = ctx.req
    builder = _THEREFORE.get(r.type)
    return builder(ctx) if builder else None


def _therefore_postpone(ctx: Ctx) -> str:
    # source: "לפיכך ובהתאם לאמור לעיל, מבוקש בזאת לדחות את מועד הדיון... ובאם
    #          אפשר לאחד המועדים שלהלן;"
    r = ctx.req
    text = "לפיכך ובהתאם לאמור לעיל, מבוקש בזאת לדחות את מועד " + ctx.hearing_noun
    if r.postponement_length:
        text += ", דחייה בת " + r.postponement_length
    if r.proposed_dates:
        if len(r.proposed_dates) == 1:
            d = r.proposed_dates[0]
            text += ", ובאם אפשר ליום " + d.render() + "."
        else:
            text += ", ובאם אפשר לאחד המועדים שלהלן;"
    else:
        text += "."
    return text


def _therefore_cancel(ctx: Ctx) -> str:
    # source: "בקשה לביטול דיון 55555-05-21 08102024.docx"
    r = ctx.req
    text = "לפיכך ובהתאם לאמור לעיל, מבוקש לבטל או לדחות את " + ctx.hearing_noun
    if r.hearing.date:
        text += " הקבוע ליום " + r.hearing.date
    if r.proposed_dates:
        text += ", ובאם אפשר לקבוע דיון חדש באחד המועדים שלהלן;"
    else:
        text += "."
    return text


def _therefore_exempt(ctx: Ctx) -> str:
    # source: "לפיכך ובהתאם לאמור לעיל, מבוקש לקיים את הדיון בהעדרה של המבקשת,
    #          תוך שהח"מ תתייצב לדיון."
    return ("לפיכך ובהתאם לאמור לעיל, מבוקש לקיים את הדיון " + ctx.cw("in_absence")
            + " של " + ctx.party + ", תוך ש" + lx.UNDERSIGNED + " "
            + ctx.lw("will_appear") + " לדיון.")


def _therefore_change_time(ctx: Ctx) -> str:
    # source: "בקשה לשינוי שעת דיון 11111-01-25 26062026.docx"
    r = ctx.req
    text = "לפיכך"
    if r.modifiers.agreed:
        text += " ועל דעת " + _consent_party(ctx)
    text += ", מבוקש בזאת לשנות את שעת הדיון, החל משעה " + (r.hearing.new_time or "") + "."
    return text


def _therefore_obviate(ctx: Ctx) -> str:
    # source: "בקשה לייתור הדיון 11111-01-25 27032025.docx"
    return ("לפיכך ובהתאם לאמור לעיל, מבוקש בזאת לפטור את " + ctx.party
            + " מהתייצבות לדיון, תוך ש" + ctx.party + " "
            + ("שומרת" if ctx.client.gender in ("f", "fp") else "שומר")
            + " לעצמ" + ("ה" if ctx.client.gender in ("f", "fp") else "ו")
            + " על הזכויות והטענות בגוף ההליך.")


def _therefore_extension(ctx: Ctx) -> str:
    # source: "בקשה לארכה לתגובה להתנגדות לתיקון כתב האישום 22222-02-20 10092024.docx"
    r = ctx.req
    text = "לפיכך מבוקש בזאת ליתן ארכה"
    if r.duration:
        text += " בת " + r.duration
    if r.deadline:
        text += ", עד ליום " + r.deadline
    return text + "."


def _therefore_re_summon(ctx: Ctx) -> str:
    # source: "33333-03-22 בקשה לזימון מחדש 06052026.docx"
    return ("לפיכך מבוקש בזאת לזמן את " + ctx.party + " מחדש, וזאת תוך מאמץ כי הדבר "
            "יעשה בטרם הדיון הקבוע בתיק ובמטרה שלא להביא לדחיית הדיון.")


_THEREFORE = {
    "postpone_hearing": _therefore_postpone,
    "cancel_hearing": _therefore_cancel,
    "exempt_appearance": _therefore_exempt,
    "change_hearing_time": _therefore_change_time,
    "obviate_hearing": _therefore_obviate,
    "extension_of_time": _therefore_extension,
    "re_summon": _therefore_re_summon,
}


def date_items(ctx: Ctx) -> List[str]:
    """The alternative dates, one per line — only when there is more than one."""
    dates = ctx.req.proposed_dates
    if len(dates) < 2:
        return []
    return [d.render() for d in dates]


def attachments_item(ctx: Ctx) -> Optional[str]:
    items = [a for a in ctx.req.attachments if a]
    if not items:
        return None
    return 'מצ"ב ' + lx.join_list(items, "וכן") + "."
