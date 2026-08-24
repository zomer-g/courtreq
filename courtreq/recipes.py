# -*- coding: utf-8 -*-
"""Per request-type composition recipes.

A recipe is just the order of blocks in the numbered list. The wording of each
block lives in :mod:`courtreq.phrases`; nothing here writes Hebrew.

Block names:
  ``background``   chronological facts supplied by the caller, else the standard
                   "the court set a hearing for ..." sentence
  ``reason``       the reason clause for ``request.reason.category``
  ``co_counsel``   positions of counsel for co-defendants
  ``coordination`` "the proposed dates were cleared with all counsel"
  ``consent``      position of the opposing party
  ``therefore``    the operative "therefore it is requested ..." sentence
  ``dates``        the alternative dates, one per line
  ``attachments``  the enclosures line
  ``extra``        free paragraphs from ``request.extra_paragraphs``

``extra`` sits before ``therefore`` in every recipe: extra paragraphs are almost
always more reasoning, and the operative ask should stay next to the closing.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from . import phrases as ph
from .phrases import Ctx

# request type -> ordered block names
RECIPES: Dict[str, Tuple[str, ...]] = {
    "postpone_hearing": (
        "background", "reason", "extra", "co_counsel", "coordination", "consent",
        "therefore", "dates", "attachments",
    ),
    "cancel_hearing": (
        "background", "reason", "extra", "consent", "therefore", "dates", "attachments",
    ),
    "exempt_appearance": (
        "background", "reason", "extra", "consent", "therefore", "attachments",
    ),
    "change_hearing_time": (
        "background", "reason", "extra", "consent", "therefore", "attachments",
    ),
    "obviate_hearing": (
        "background", "reason", "extra", "consent", "therefore", "attachments",
    ),
    "propose_date": ("extra",),
    "extension_of_time": (
        "background", "reason", "extra", "therefore", "attachments",
    ),
    "procedural_order": (
        "background", "reason", "extra", "consent", "attachments",
    ),
    "re_summon": ("background", "reason", "extra", "therefore", "attachments"),
    "upload_protocol": ("background", "extra", "attachments"),
    "free_form": ("background", "reason", "extra", "consent", "attachments"),
}

# types whose first list item defaults to "the court set a hearing for ..."
# when the caller supplied no background of their own
_IMPLIES_HEARING = {
    "postpone_hearing",
    "cancel_hearing",
    "exempt_appearance",
    "change_hearing_time",
    "obviate_hearing",
}


def _block_background(ctx: Ctx) -> List[str]:
    items = ph.background_items(ctx)
    if items:
        return items
    if ctx.req.type in _IMPLIES_HEARING:
        standard = ph.hearing_set_item(ctx)
        return [standard] if standard else []
    return []


def _sentence(text: str) -> str:
    """Caller prose, with the closing full stop the list items all carry."""
    text = text.strip()
    return text if text.endswith((".", ";", ":", "!", "?", '"')) else text + "."


def _one(fn):
    def wrapper(ctx: Ctx) -> List[str]:
        value = fn(ctx)
        return [value] if value else []
    return wrapper


_BLOCKS = {
    "background": _block_background,
    "reason": _one(ph.reason_item),
    "co_counsel": ph.co_counsel_items,
    "coordination": _one(ph.coordination_item),
    "consent": _one(ph.consent_item),
    "therefore": _one(ph.therefore_item),
    "dates": ph.date_items,
    "attachments": _one(ph.attachments_item),
    "extra": lambda ctx: [_sentence(p) for p in ctx.req.extra_paragraphs if p and p.strip()],
}


def blocks_for(request_type: str) -> Tuple[str, ...]:
    return RECIPES.get(request_type, RECIPES["free_form"])


def build_items(ctx: Ctx) -> List[Tuple[str, str]]:
    """Return ``(block_name, text)`` pairs in document order.

    The block name travels with the text so the renderer can style the date
    lines differently from ordinary items.
    """
    out: List[Tuple[str, str]] = []
    for name in blocks_for(ctx.req.type):
        for text in _BLOCKS[name](ctx):
            if text:
                out.append((name, text))
    return out
