# -*- coding: utf-8 -*-
"""DocumentPlan -> .docx bytes."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

from .composer import DocumentPlan
from .ooxml import write_docx, write_dotx


def render_bytes(plan: DocumentPlan) -> bytes:
    return write_docx(plan)


def render_template_bytes(plan: DocumentPlan) -> bytes:
    """The same layout packaged as a .dotx Word template."""
    return write_dotx(plan)


def write(plan: DocumentPlan, path: Union[str, Path] = None) -> Path:
    """Write the filing to ``path``, defaulting to the office naming convention."""
    target = Path(path) if path else Path(plan.filename)
    if target.is_dir():
        target = target / plan.filename
    target.write_bytes(render_bytes(plan))
    return target
