# -*- coding: utf-8 -*-
"""``word/document.xml`` — the layout A body, built from a DocumentPlan."""

from __future__ import annotations

from typing import List

from . import xml as X

_NS = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
)

# right tab at the far end of the text column: in a bidi paragraph this lands
# the docket number against the left margin, opposite the court name
_HEADER_TABS = [("right", X.CONTENT_W)]


def _header(plan) -> List[str]:
    out = [
        X.para(
            [X.run(plan.court_name, X.SZ_HEADER, bold=True),
             X.tab_run(),
             X.run(plan.docket, X.SZ_HEADER, bold=True, underline=True)],
            tabs=_HEADER_TABS,
            mark_size=X.SZ_HEADER,
        )
    ]
    if plan.city_line:
        out.append(X.para([X.run(plan.city_line, X.SZ_HEADER, bold=True)],
                          mark_size=X.SZ_HEADER))
    if plan.judge:
        out.append(X.para([X.run("כב' השו' " + plan.judge, X.SZ_HEADER)],
                          mark_size=X.SZ_HEADER))
    return out


def _labelled(label: str, value: str) -> str:
    """A "Label:<tab>value" line in the parties block.

    The label stays regular and the party name is bold, as in the filed PDFs.
    """
    return X.para(
        [X.run(label, X.SZ_HEADER),
         X.tab_run(),
         X.run(value, X.SZ_HEADER, bold=True)],
        ind_left=X.IND_LABEL,
        tabs=[("left", X.IND_VALUE)],
        mark_size=X.SZ_HEADER,
    )


def _parties(plan) -> List[str]:
    p = plan.parties
    name = p.client_name
    if p.client_extra:
        name += ", " + p.client_extra

    out = [_labelled(p.client_label, name)]
    for line in p.counsel_lines:
        out.append(X.para([X.run(line, X.SZ_HEADER)], ind_left=X.IND_VALUE,
                             mark_size=X.SZ_HEADER))
    # co-defendants stand on the client's side of the caption, not the state's
    for line in p.co_party_lines:
        out.append(X.para([X.run(line, X.SZ_HEADER)], ind_left=X.IND_VALUE,
                             mark_size=X.SZ_HEADER))

    out.append(X.empty_para(X.SZ_HEADER))
    out.append(X.para([X.run("נגד", X.SZ_HEADER, bold=True)],
                      ind_left=X.IND_VERSUS, mark_size=X.SZ_HEADER))
    out.append(X.empty_para(X.SZ_HEADER))

    out.append(_labelled(p.opponent_label, p.opponent_name))
    if p.opponent_counsel:
        out.append(X.para([X.run(p.opponent_counsel, X.SZ_HEADER)],
                          ind_left=X.IND_VALUE, mark_size=X.SZ_HEADER))
    return out


def _body(plan) -> List[str]:
    out = [
        X.para(
            [X.run(plan.title, X.SZ_TITLE, bold=True, underline=True)],
            style="Heading1",
            center=True,
            mark_size=X.SZ_TITLE,
        ),
        X.empty_para(),
        X.para(
            [X.run(plan.opening, X.SZ_BODY, bold=plan.bold_opening)],
            justify=True,
            line_spacing=360,
        ),
        X.empty_para(),
    ]

    def numbered(text):
        return X.para(
            [X.run(text, X.SZ_BODY)],
            style="BodyTextIndent2",
            numbered=True,
            ind_left=X.IND_LIST,
            hanging=X.HANG_LIST,
            justify=True,
        )

    for item in plan.items:
        if item.is_date and not plan.numbered_dates:
            out.append(
                X.para(
                    [X.run(item.text, X.SZ_BODY)],
                    style="BodyTextIndent2",
                    ind_left=X.IND_PLAIN_LIST,
                )
            )
        else:
            out.append(numbered(item.text))

    if plan.items:
        out.append(numbered(plan.closing))
    else:
        # nothing to enumerate — a lone "1." before the closing reads as an error
        out.append(X.empty_para())
        out.append(X.para([X.run(plan.closing, X.SZ_BODY)],
                          style="BodyTextIndent2", justify=True))
    return out


def _signature(plan) -> List[str]:
    out = [X.empty_para(), X.empty_para(), X.empty_para()]
    for text in ("______________", plan.signature_name, plan.signature_role):
        out.append(X.para([X.run(text, X.SZ_BODY)], ind_left=X.IND_SIGNATURE))
    return out


def build(plan) -> str:
    """Render the whole ``document.xml`` for one filing."""
    paragraphs: List[str] = []
    paragraphs += _header(plan)
    paragraphs.append(X.empty_para(X.SZ_HEADER))
    paragraphs += _parties(plan)
    for _ in range(3):
        paragraphs.append(X.empty_para(X.SZ_HEADER))
    paragraphs += _body(plan)
    paragraphs += _signature(plan)

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        "<w:document " + _NS + "><w:body>"
        + "".join(paragraphs)
        + X.SECT_PR
        + "</w:body></w:document>"
    )
