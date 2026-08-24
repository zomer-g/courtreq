# -*- coding: utf-8 -*-
"""Produce the two template artefacts.

``layout_a.dotx``         a Word template: the real styles, with {{field}}
                          placeholders where the data goes. Open it in Word to
                          adjust the house style; the placeholders name the JSON
                          path each one is filled from.
``layout_a_sample.docx``  a filled example. Upload it once to Drive and use
                          "Make a copy", or open it with Google Docs to check
                          the layout survives the import.

Both are generated from :mod:`courtreq.ooxml`, so they cannot drift from what
the engine actually emits.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

from .composer import DocumentPlan, Item, Parties, compose
from .models import load
from .ooxml import write_docx, write_dotx

PLACEHOLDER_PLAN = DocumentPlan(
    court_name="{{case.court.name}}",
    city_line="{{case.court.city_line}}",
    docket="{{case.docket.type}} {{case.docket.number}}",
    judge=None,
    parties=Parties(
        client_label="{{המבקש/המבקשת}}:",
        client_name="{{case.client.name}}",
        client_extra=None,
        counsel_lines=[
            'ע"י ב"כ עו"ד {{case.counsel.name}}, מ.ר. {{case.counsel.license}}',
            "{{case.counsel.address}}",
            "טל': {{case.counsel.phone}}",
            "פקס': {{case.counsel.fax}}",
        ],
        opponent_label="{{case.opponent.label}}:",
        opponent_name="{{case.opponent.name}}",
        opponent_counsel=None,
        co_party_lines=[],
    ),
    title="{{כותרת הבקשה — נגזרת מ-request.type ומ-request.modifiers}}",
    opening="{{פסקת פתיחה — נגזרת מ-request.type, request.hearing ו-request.reason}}",
    items=[
        Item("{{רקע — request.background[0]}}"),
        Item("{{רקע — request.background[1]}}"),
        Item("{{נימוק — request.reason}}"),
        Item("{{עמדת הצד שכנגד — request.consent}}"),
        Item("{{פסקה מבצעת — נגזרת מ-request.type}}"),
        Item("{{מועד מוצע — request.proposed_dates[0]}}", block="dates"),
    ],
    signature_name='{{case.counsel.name}}, עו"ד',
    signature_role='ב"כ {{המבקש/המבקשת}}',
)


def write_templates(out_dir) -> List[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = []

    dotx = out / "layout_a.dotx"
    dotx.write_bytes(write_dotx(PLACEHOLDER_PLAN, title="תבנית בקשה — פריסה A"))
    written.append(dotx)

    skeleton = out / "layout_a_skeleton.docx"
    skeleton.write_bytes(write_docx(PLACEHOLDER_PLAN, title="תבנית בקשה — פריסה A"))
    written.append(skeleton)

    sample_spec = Path(__file__).resolve().parent.parent / "examples" / "exempt_medical.json"
    if sample_spec.exists():
        plan = compose(load(json.loads(sample_spec.read_text(encoding="utf-8"))))
        sample = out / "layout_a_sample.docx"
        sample.write_bytes(write_docx(plan))
        written.append(sample)

    return written
