# -*- coding: utf-8 -*-
"""courtreq — generate Israeli court filings from one uniform data structure.

    from courtreq import build_docx, preview, load

    spec = load(json.load(open("case.json", encoding="utf-8")))
    open("out.docx", "wb").write(build_docx(spec))

Layout follows the office's Rehovot-style filings: A4, RTL, David, numbered
body list, signature block on the left.
"""

from .models import Spec, load, validate, SpecError, REQUEST_TYPES  # noqa: F401
from .composer import compose, DocumentPlan  # noqa: F401

__version__ = "1.0.0"


def preview(spec: Spec, body_only: bool = False) -> str:
    """Composed filing as plain text."""
    from .render_text import render

    return render(compose(spec), body_only=body_only)


def build_docx(spec: Spec) -> bytes:
    """Composed filing as a .docx byte string."""
    from .render_docx import render_bytes

    return render_bytes(compose(spec))


def build_gdocs(spec: Spec, title: str = None):
    """Composed filing as a Google Docs ``documents.batchUpdate`` payload."""
    from .render_gdocs import render_batch_update

    return render_batch_update(compose(spec), title=title)
