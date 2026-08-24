# -*- coding: utf-8 -*-
"""Plain-text rendering of a :class:`~courtreq.composer.DocumentPlan`.

Two jobs: a readable preview before exporting to Word, and the comparison
surface for the golden tests. ``body_only=True`` drops the header, parties and
signature so a test can assert on the composed prose alone.
"""

from __future__ import annotations

from typing import List

from .composer import DocumentPlan

SIGNATURE_RULE = "______________"


def render(plan: DocumentPlan, body_only: bool = False) -> str:
    lines: List[str] = []

    if not body_only:
        lines.append(plan.court_name + "\t" + plan.docket)
        if plan.city_line:
            lines.append(plan.city_line)
        if plan.judge:
            lines.append("כב' השו' " + plan.judge)
        lines.append("")

        p = plan.parties
        first = p.client_label + "\t" + p.client_name
        if p.client_extra:
            first += ", " + p.client_extra
        lines.append(first)
        lines.extend(p.counsel_lines)
        lines.extend(p.co_party_lines)
        lines.append("")
        lines.append("נגד")
        lines.append("")
        lines.append(p.opponent_label + "\t" + p.opponent_name)
        if p.opponent_counsel:
            lines.append(p.opponent_counsel)
        lines.append("")

    lines.append(plan.title)
    lines.append("")
    lines.append(plan.opening)
    lines.append("")

    n = 0
    for item in plan.items:
        if item.is_date and not plan.numbered_dates:
            lines.append("\t" + item.text)
            continue
        n += 1
        lines.append("%d. %s" % (n, item.text))

    if n:
        lines.append("%d. %s" % (n + 1, plan.closing))
    else:
        # nothing to enumerate — a lone "1." before the closing reads as an error
        lines.append(plan.closing)

    if not body_only:
        lines.append("")
        lines.append(SIGNATURE_RULE)
        lines.append(plan.signature_name)
        lines.append(plan.signature_role)

    return "\n".join(lines).rstrip() + "\n"
