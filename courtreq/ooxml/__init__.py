# -*- coding: utf-8 -*-
"""Raw OOXML for the Rehovot-style filing (layout A).

Written by hand rather than through python-docx because the body is a numbered
list, and python-docx cannot create a numbering definition — the one part of
this document that carries the most formatting detail.

The numbers here were measured from
``I:\\Shared drives\\משרד\\מרים לוי\\בקשה לפטור מהתייצבות 11111-01-25 17092025.docx``:

    page          A4, 11906 x 16838 twips
    margins       1247 twips (2.2 cm) on all four sides, ``w:bidi`` + ``w:rtlGutter``
    font          David, complex-script
    header block  14pt (sz 28); court and city lines bold
    title         Heading1 — centred, 24pt (sz 48), no bold, no underline
    body          12pt (sz 24), justified, 1.5 line spacing
    list          decimal "%1.", ind left 1077 hanging 357
    signature     ind left 6480 — in a bidi paragraph that is measured from the
                  right margin, so the block lands on the left of the page

This package is the single source of truth: both the generated filings and the
``templates/layout_a.dotx`` skeleton are produced from it.
"""

from .package import (  # noqa: F401
    write_agreement_docx,
    write_docx,
    write_dotx,
)
