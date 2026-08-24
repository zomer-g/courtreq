# -*- coding: utf-8 -*-
"""Hebrew inflection tables.

The whole point of this module is that the caller supplies ``gender`` and
``role`` once, in the ``case`` block, and every downstream sentence agrees:
the party label, the signature line, the verb the opposing counsel used, the
possessive on "his/her consent". Getting this wrong is the single most common
defect in the corpus (a filing for a female client that still says המבקש).

Gender codes: ``m`` male singular, ``f`` female singular,
``mp`` male plural, ``fp`` female plural.
"""

from __future__ import annotations

from typing import Sequence

_ORDER = ("m", "f", "mp", "fp")


def inflect(forms: Sequence[str], gender: str) -> str:
    """Pick the form matching ``gender``.

    ``forms`` may hold 2 entries (singular male, singular female) or 4
    (male, female, male plural, female plural). With 2 entries a plural gender
    falls back to the matching singular.
    """
    if gender not in _ORDER:
        gender = "m"
    idx = _ORDER.index(gender)
    if len(forms) == 2:
        idx = idx % 2
    return forms[idx]


def is_plural(gender: str) -> bool:
    return gender in ("mp", "fp")


# ---------------------------------------------------------------------------
# party labels
# ---------------------------------------------------------------------------

# role -> (m, f, mp, fp), definite form as used in the body and the signature
_ROLE_LABELS = {
    "applicant": ("המבקש", "המבקשת", "המבקשים", "המבקשות"),
    "respondent": ("המשיב", "המשיבה", "המשיבים", "המשיבות"),
    "defendant": ("הנאשם", "הנאשמת", "הנאשמים", "הנאשמות"),
}


def party_label(role: str, gender: str) -> str:
    """Definite party label, e.g. המבקשת."""
    return inflect(_ROLE_LABELS.get(role, _ROLE_LABELS["applicant"]), gender)


def party_heading(role: str, gender: str) -> str:
    """Label used in the parties block, with a trailing colon."""
    return party_label(role, gender) + ":"


def signature_role(role: str, gender: str) -> str:
    """Line under the signature, e.g. ב"כ המבקשת."""
    return 'ב"כ ' + party_label(role, gender)


# ---------------------------------------------------------------------------
# pronouns and verb forms
# ---------------------------------------------------------------------------

_TABLE = {
    # third person, about the client
    "in_absence": ("בהעדרו", "בהעדרה", "בהעדרם", "בהעדרן"),
    "he_she": ("הוא", "היא", "הם", "הן"),
    "his_her": ("שלו", "שלה", "שלהם", "שלהן"),
    "to_him": ("לו", "לה", "להם", "להן"),
    "him": ("אותו", "אותה", "אותם", "אותן"),
    "his_matter": ("בעניינו", "בעניינה", "בעניינם", "בעניינן"),
    # verbs said of opposing / co-counsel
    "gave": ("נתן", "נתנה", "נתנו", "נתנו"),
    "his_consent": ("הסכמתו", "הסכמתה", "הסכמתם", "הסכמתן"),
    "agreed": ("הסכים", "הסכימה", "הסכימו", "הסכימו"),
    "stated": ("מסר", "מסרה", "מסרו", "מסרו"),
    "objects": ("מתנגד", "מתנגדת", "מתנגדים", "מתנגדות"),
    "leaves": ("מותיר", "מותירה", "מותירים", "מותירות"),
    # verbs said of the undersigned counsel
    "will_appear": ("יתייצב", "תתייצב", "יתייצבו", "יתייצבו"),
    "expects_to": ("צפוי", "צפויה", "צפויים", "צפויות"),
    "will_be_able": ("יתאפשר לו", "יתאפשר לה", "יתאפשר להם", "יתאפשר להן"),
    "unable_to_attend": (
        "לא יהיה באפשרותו להתייצב",
        "לא יהיה באפשרותה להתייצב",
        "לא יהיה באפשרותם להתייצב",
        "לא יהיה באפשרותן להתייצב",
    ),
}


def word(key: str, gender: str) -> str:
    """Look up an inflected word/phrase by key."""
    if key not in _TABLE:
        raise KeyError("unknown lexicon key: " + key)
    return inflect(_TABLE[key], gender)


# ---------------------------------------------------------------------------
# fixed vocabulary
# ---------------------------------------------------------------------------

COURT = "בית המשפט הנכבד"
UNDERSIGNED = 'הח"מ'
# the definite article is absorbed by the preposition: לח"מ, not להח"מ
UNDERSIGNED_TO = 'לח"מ'
CLOSING = "מן הדין ומן הצדק להיעתר לבקשה."

# hearing kinds seen in the corpus, for the CLI help and API discovery
HEARING_KINDS = (
    "הקראה",
    "הוכחות",
    "טיעונים לעונש",
    "גישור",
    "מעצר",
    "תזכורת",
    "קדם משפט",
)


# hearing kinds the corpus names explicitly in the operative sentence rather
# than calling them simply "the hearing"
_NAMED_KINDS = {"גישור": "דיון הגישור"}


def hearing_noun(kind: str = None, plural: bool = False) -> str:
    """How the hearing is referred to in the operative sentence.

    Plain הדיון in almost every filing; only a mediation session is named
    ("דיון הגישור"), matching the corpus.
    """
    if plural:
        return "הדיונים"
    if kind and kind in _NAMED_KINDS:
        return _NAMED_KINDS[kind]
    return "הדיון"


def hearing_noun_indefinite(kind: str = None) -> str:
    """Indefinite form, for asking the court to schedule one: דיון גישור."""
    return "דיון " + kind if kind else "דיון"


def with_time(date: str, time: str = None, prefix: str = "בשעה") -> str:
    """Join a date and an optional time."""
    if not date:
        return ""
    return date + " " + prefix + " " + time if time else date


def join_list(items, conjunction: str = "וכן") -> str:
    """Hebrew-style comma list: א, ב וכן ג."""
    items = [i for i in items if i]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " " + conjunction + " " + items[-1]
