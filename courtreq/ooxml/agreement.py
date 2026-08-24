# -*- coding: utf-8 -*-
"""``word/document.xml`` for a power of attorney or a fee agreement.

Same font and the same RTL machinery as the court filings, different page:

    page       A4; margins 2.54 cm top/bottom, 3.17 cm left/right
    title      centred and bold — 20pt for a power of attorney, 16pt for a
               fee agreement, as measured from the office's own forms
    body       David 12pt, justified
    clauses    the shared decimal list
    sub-items  a second level under a numbered clause, for a payment schedule
    signature  the fee agreement closes with two columns; the power of attorney
               with a single rule and the attorney's confirmation

Measured from:
    I:\\Shared drives\\משרד\\מנהלה\\ייפוי כח.docx
    I:\\Shared drives\\משרד\\ניסים ביטון\\הסכם שכט.docx
"""

from __future__ import annotations

from typing import Any, Dict, List

from . import xml as X

_NS = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
)

# agreements use wider side margins than the filings
MARGIN_SIDE = 1800
MARGIN_TOP = 1440
MARGIN_BOTTOM = 1440

SZ_TITLE_POA = 40        # 20pt
SZ_TITLE_FEE = 32        # 16pt

IND_CLAUSE = 720
HANG_CLAUSE = 360
IND_SUB = 1440
HANG_SUB = 360

SECT_PR = (
    "<w:sectPr>"
    '<w:pgSz w:w="%d" w:h="%d"/>'
    '<w:pgMar w:top="%d" w:right="%d" w:bottom="%d" w:left="%d"'
    ' w:header="720" w:footer="720" w:gutter="0"/>'
    '<w:cols w:space="720"/>'
    "<w:bidi/><w:rtlGutter/>"
    '<w:docGrid w:linePitch="360"/>'
    "</w:sectPr>"
) % (X.PAGE_W, X.PAGE_H, MARGIN_TOP, MARGIN_SIDE, MARGIN_BOTTOM, MARGIN_SIDE)

CONTENT_W = X.PAGE_W - 2 * MARGIN_SIDE


def _title(text: str, size: int) -> str:
    return X.para(
        [X.run(text, size, bold=True)],
        style="Heading1", center=True, mark_size=size,
    )


def _signature_row(labels: List[str]) -> List[str]:
    """Two columns: the attorney on the right, the client on the left."""
    rule = "_" * 20
    tab = [("right", CONTENT_W)]
    return [
        X.empty_para(),
        X.empty_para(),
        X.para([X.run(rule), X.tab_run(), X.run(rule)], tabs=tab),
        X.para(
            [X.run(labels[0], bold=True), X.tab_run(), X.run(labels[1], bold=True)],
            tabs=tab,
        ),
    ]


def build(composed: Dict[str, Any]) -> str:
    """Render a composed agreement (see :mod:`courtreq.agreements`)."""
    title_size = SZ_TITLE_POA if composed["title"] == "ייפוי כוח" else SZ_TITLE_FEE
    paragraphs: List[str] = []

    for line in composed["lines"]:
        kind = line.kind

        if kind == "title":
            paragraphs.append(_title(line.text, title_size))

        elif kind == "spacer":
            paragraphs.append(X.empty_para())

        elif kind == "numbered":
            paragraphs.append(X.para(
                [X.run(line.text)],
                numbered=True, ind_left=IND_CLAUSE, hanging=HANG_CLAUSE,
                justify=True, line_spacing=276,
            ))

        elif kind == "sub":
            # a payment schedule sits under its clause, indented and unnumbered:
            # Word's second list level would restart the outer numbering
            paragraphs.append(X.para(
                [X.run("- " + line.text)],
                ind_left=IND_SUB, hanging=HANG_SUB, justify=True, line_spacing=276,
            ))

        elif kind == "rich":
            paragraphs.append(X.para(
                [X.run(text, bold=bold) for text, bold in (line.segments or [])],
                justify=True, line_spacing=276))

        elif kind == "bold":
            paragraphs.append(X.para(
                [X.run(line.text, bold=True)], justify=True, line_spacing=276))

        else:  # para
            paragraphs.append(X.para(
                [X.run(line.text)], justify=True, line_spacing=276))

    if composed.get("signature_row"):
        paragraphs += _signature_row(composed["signature_row"])

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        "<w:document " + _NS + "><w:body>"
        + "".join(paragraphs)
        + SECT_PR
        + "</w:body></w:document>"
    )
