# -*- coding: utf-8 -*-
"""DocumentPlan -> a Google Docs ``documents.batchUpdate`` payload.

Send the returned ``requests`` list to
``POST https://docs.googleapis.com/v1/documents/{id}:batchUpdate`` against an
empty document and it builds the same filing that :mod:`courtreq.render_docx`
produces.

The whole body is inserted in one ``insertText`` and then styled by range, which
is the only ordering that keeps indices stable — every later request addresses
the text that is already there.

One thing the Docs API cannot express is a custom tab stop, so the court name
and the docket number sit on one line separated by a tab character and land on
Google's default tab grid rather than flush against the margins. If that matters
for a particular filing, import the .docx instead — see ``docs/google-docs.md``.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .composer import DocumentPlan
from .ooxml import xml as X

# twips -> points
_PT = 20.0

FONT = X.FONT
SIZE_BODY = X.SZ_BODY / 2.0        # 12
SIZE_HEADER = X.SZ_HEADER / 2.0    # 14
SIZE_TITLE = X.SZ_TITLE / 2.0      # 18


class _Segment:
    """One paragraph queued for insertion."""

    __slots__ = ("text", "size", "bold", "underline", "align", "indent", "numbered")

    def __init__(self, text, size=SIZE_BODY, bold=False, underline=False,
                 align="START", indent=0.0, numbered=False):
        self.text = text
        self.size = size
        self.bold = bold
        self.underline = underline
        self.align = align
        self.indent = indent
        self.numbered = numbered


def _segments(plan: DocumentPlan) -> List[_Segment]:
    out: List[_Segment] = []
    add = out.append

    # ------------------------------------------------------------- header
    add(_Segment(plan.court_name + "\t" + plan.docket, SIZE_HEADER,
                 bold=True, underline=False))
    if plan.city_line:
        add(_Segment(plan.city_line, SIZE_HEADER, bold=True))
    if plan.judge:
        add(_Segment("כב' השו' " + plan.judge, SIZE_HEADER))
    add(_Segment("", SIZE_HEADER))

    # ------------------------------------------------------------ parties
    p = plan.parties
    name = p.client_name + (", " + p.client_extra if p.client_extra else "")
    add(_Segment(p.client_label + "\t" + name, SIZE_HEADER,
                 indent=X.IND_LABEL / _PT))
    for line in p.counsel_lines:
        add(_Segment(line, SIZE_HEADER, indent=X.IND_VALUE / _PT))
    # co-defendants stand on the client's side of the caption, not the state's
    for line in p.co_party_lines:
        add(_Segment(line, SIZE_HEADER, indent=X.IND_VALUE / _PT))
    add(_Segment("", SIZE_HEADER))
    add(_Segment("נגד", SIZE_HEADER, bold=True, indent=X.IND_VERSUS / _PT))
    add(_Segment("", SIZE_HEADER))
    add(_Segment(p.opponent_label + "\t" + p.opponent_name, SIZE_HEADER,
                 indent=X.IND_LABEL / _PT))
    if p.opponent_counsel:
        add(_Segment(p.opponent_counsel, SIZE_HEADER, indent=X.IND_VALUE / _PT))
    for _ in range(3):
        add(_Segment("", SIZE_HEADER))

    # --------------------------------------------------------------- body
    add(_Segment(plan.title, SIZE_TITLE, bold=True, underline=True, align="CENTER"))
    add(_Segment("", SIZE_BODY))
    add(_Segment(plan.opening, SIZE_BODY, bold=plan.bold_opening, align="JUSTIFIED"))
    add(_Segment("", SIZE_BODY))

    for item in plan.items:
        if item.is_date and not plan.numbered_dates:
            add(_Segment(item.text, SIZE_BODY, indent=X.IND_PLAIN_LIST / _PT))
        else:
            add(_Segment(item.text, SIZE_BODY, align="JUSTIFIED",
                         indent=X.IND_LIST / _PT, numbered=True))
    add(_Segment(plan.closing, SIZE_BODY, align="JUSTIFIED",
                 indent=X.IND_LIST / _PT, numbered=bool(plan.items)))

    # ---------------------------------------------------------- signature
    for _ in range(3):
        add(_Segment("", SIZE_BODY))
    for line in ("______________", plan.signature_name, plan.signature_role):
        add(_Segment(line, SIZE_BODY, indent=X.IND_SIGNATURE / _PT))
    return out


def _dimension(points: float) -> Dict[str, Any]:
    return {"magnitude": round(points, 1), "unit": "PT"}


def render_batch_update(plan: DocumentPlan, title: Optional[str] = None) -> Dict[str, Any]:
    """Return ``{"title": ..., "requests": [...]}`` ready for the Docs API."""
    segments = _segments(plan)
    body = "\n".join(s.text for s in segments) + "\n"

    requests: List[Dict[str, Any]] = [
        {"insertText": {"location": {"index": 1}, "text": body}}
    ]

    # ranges are computed against the text just inserted, which starts at index 1
    cursor = 1
    bullet_runs: List[List[int]] = []
    for seg in segments:
        start = cursor
        end = cursor + len(seg.text)
        cursor = end + 1  # the newline

        requests.append({
            "updateParagraphStyle": {
                "range": {"startIndex": start, "endIndex": cursor},
                "paragraphStyle": {
                    "direction": "RIGHT_TO_LEFT",
                    "alignment": seg.align,
                    "indentStart": _dimension(seg.indent),
                    "lineSpacing": 150,
                },
                "fields": "direction,alignment,indentStart,lineSpacing",
            }
        })
        if seg.text:
            requests.append({
                "updateTextStyle": {
                    "range": {"startIndex": start, "endIndex": end},
                    "textStyle": {
                        "weightedFontFamily": {"fontFamily": FONT},
                        "fontSize": _dimension(seg.size),
                        "bold": seg.bold,
                        "underline": seg.underline,
                    },
                    "fields": "weightedFontFamily,fontSize,bold,underline",
                }
            })

        if seg.numbered:
            if bullet_runs and bullet_runs[-1][1] == start:
                bullet_runs[-1][1] = cursor
            else:
                bullet_runs.append([start, cursor])

    # one bullet request per contiguous run keeps the numbering continuous
    for start, end in bullet_runs:
        requests.append({
            "createParagraphBullets": {
                "range": {"startIndex": start, "endIndex": end},
                "bulletPreset": "NUMBERED_DECIMAL_ALPHA_ROMAN",
            }
        })

    return {"title": title or plan.title, "requests": requests}
