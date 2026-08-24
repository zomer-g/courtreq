# -*- coding: utf-8 -*-
"""Turn a :class:`~courtreq.models.Spec` into a :class:`DocumentPlan`.

The plan is the hand-off point between "what the filing says" and "how it is
laid out". Every renderer (docx, text, Google Docs) consumes a plan and nothing
else, so the three outputs can never drift apart in content.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date as _date
from typing import List, Optional

from . import lexicon as lx
from . import phrases as ph
from . import recipes
from .models import Spec


@dataclass
class Item:
    """One entry in the numbered list."""

    text: str
    block: str = "item"

    @property
    def is_date(self) -> bool:
        return self.block == "dates"


@dataclass
class Parties:
    client_label: str = ""        # "המבקשת:"
    client_name: str = ""
    client_extra: Optional[str] = None    # id number / defendant index
    counsel_lines: List[str] = field(default_factory=list)
    opponent_label: str = ""      # "המשיבה:"
    opponent_name: str = ""
    opponent_counsel: Optional[str] = None
    co_party_lines: List[str] = field(default_factory=list)


@dataclass
class DocumentPlan:
    court_name: str = ""
    city_line: str = ""
    docket: str = ""
    judge: Optional[str] = None
    parties: Parties = field(default_factory=Parties)
    title: str = ""
    opening: str = ""
    items: List[Item] = field(default_factory=list)
    closing: str = lx.CLOSING
    signature_name: str = ""
    signature_role: str = ""
    bold_opening: bool = True
    numbered_dates: bool = True
    filename: str = "בקשה.docx"


# ---------------------------------------------------------------------------


def _counsel_lines(spec: Spec) -> List[str]:
    c = spec.case.counsel
    lines = []
    head = 'ע"י ב"כ עו"ד ' + c.name
    if c.license:
        head += ", מ.ר. " + c.license
    lines.append(head)
    if c.address:
        lines.append(c.address)
    if c.phone:
        lines.append("טל': " + c.phone)
    if c.fax:
        lines.append("פקס': " + c.fax)
    if c.email:
        lines.append('דוא"ל: ' + c.email)
    return lines


def _parties(spec: Spec) -> Parties:
    case = spec.case
    client = case.client

    extra = None
    bits = []
    if client.id_number:
        bits.append('ת"ז ' + client.id_number)
    if client.defendant_index:
        bits.append("(" + client.defendant_index + ")")
    if bits:
        extra = ", ".join(bits)

    co_lines = []
    for cp in case.co_parties:
        line = cp.label
        if cp.name:
            line += ": " + cp.name
        if cp.counsel:
            line += ' — ע"י ב"כ עו"ד ' + cp.counsel
        co_lines.append(line)

    opponent_counsel = None
    if case.opponent.counsel:
        opponent_counsel = 'ע"י ב"כ עו"ד ' + case.opponent.counsel

    return Parties(
        client_label=lx.party_heading(client.role, client.gender),
        client_name=client.name,
        client_extra=extra,
        counsel_lines=_counsel_lines(spec),
        opponent_label=case.opponent.label + ":",
        opponent_name=case.opponent.name,
        opponent_counsel=opponent_counsel,
        co_party_lines=co_lines,
    )


_FILENAME_BAD = re.compile(r'[\\/:*?"<>|\n\r\t]+')


def build_filename(spec: Spec, title: str) -> str:
    """Mirror the office naming convention: ``<title> <docket> <DDMMYYYY>.docx``.

    e.g. ``בקשה לדחות דיון 11111-01-25 21012026.docx``
    """
    raw = spec.request.filing_date
    stamp = ""
    if raw:
        # accept DD.M.YYYY / DD/MM/YYYY / DDMMYYYY and normalise to DDMMYYYY
        digits = re.findall(r"\d+", raw)
        if len(digits) == 3:
            d, m, y = digits
            stamp = d.zfill(2) + m.zfill(2) + y.zfill(4)
        elif len(digits) == 1 and len(digits[0]) == 8:
            stamp = digits[0]
    if not stamp:
        today = _date.today()
        stamp = "%02d%02d%04d" % (today.day, today.month, today.year)

    parts = [title, spec.case.docket.number, stamp]
    name = " ".join(p for p in parts if p)
    name = _FILENAME_BAD.sub("", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name + ".docx"


def compose(spec: Spec) -> DocumentPlan:
    ctx = ph.Ctx(spec)
    title = ph.title(ctx)

    items = [Item(text=text, block=block) for block, text in recipes.build_items(ctx)]

    return DocumentPlan(
        court_name=spec.case.court.name,
        city_line=spec.case.court.city_line,
        docket=spec.case.docket.full,
        judge=spec.case.court.judge,
        parties=_parties(spec),
        title=title,
        opening=ph.opening(ctx),
        items=items,
        closing=lx.CLOSING,
        signature_name=spec.case.counsel.name + ', עו"ד',
        signature_role=lx.signature_role(spec.case.client.role, spec.case.client.gender),
        bold_opening=spec.render.bold_opening,
        numbered_dates=spec.render.numbered_dates,
        filename=build_filename(spec, title),
    )
