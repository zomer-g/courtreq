# -*- coding: utf-8 -*-
"""Assemble the OOXML parts into a .docx / .dotx package."""

from __future__ import annotations

import zipfile
from io import BytesIO
from typing import Optional

from . import agreement as agreement_part
from . import document as doc_part
from .numbering import NUMBERING_XML
from .styles import STYLES_XML
from .xml import esc

_DOCX_MAIN = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ".main+xml"
)
_DOTX_MAIN = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.template"
    ".main+xml"
)


def _content_types(main_type: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-'
        'package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="' + main_type + '"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.'
        'openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '<Override PartName="/word/numbering.xml" ContentType="application/vnd.'
        'openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
        '<Override PartName="/word/settings.xml" ContentType="application/vnd.'
        'openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.'
        'openxmlformats-package.core-properties+xml"/>'
        '<Override PartName="/docProps/app.xml" ContentType="application/vnd.'
        'openxmlformats-officedocument.extended-properties+xml"/>'
        "</Types>"
    )


_ROOT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
    'relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/'
    'officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
    '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/'
    'relationships/metadata/core-properties" Target="docProps/core.xml"/>'
    '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/'
    'officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
    "</Relationships>"
)

_DOC_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
    'relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/'
    'officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/'
    'officeDocument/2006/relationships/numbering" Target="numbering.xml"/>'
    '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/'
    'officeDocument/2006/relationships/settings" Target="settings.xml"/>'
    "</Relationships>"
)

# rtlGutter alone is not enough — Word needs the document-level RTL hint too,
# otherwise a fresh install opens the file with the cursor on the wrong side.
_SETTINGS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/'
    '2006/main">'
    '<w:zoom w:percent="100"/>'
    "<w:defaultTabStop w:val=\"720\"/>"
    "<w:characterSpacingControl w:val=\"doNotCompress\"/>"
    "<w:themeFontLang w:val=\"en-US\" w:bidi=\"he-IL\"/>"
    "</w:settings>"
)

_APP = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/'
    'extended-properties">'
    "<Application>courtreq</Application>"
    "</Properties>"
)


def _core(title: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/'
        '2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">'
        "<dc:title>" + esc(title or "") + "</dc:title>"
        "<dc:language>he-IL</dc:language>"
        "</cp:coreProperties>"
    )


def _package(document_xml: str, title: str, main_type: str) -> bytes:
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _content_types(main_type))
        z.writestr("_rels/.rels", _ROOT_RELS)
        z.writestr("word/document.xml", document_xml)
        z.writestr("word/_rels/document.xml.rels", _DOC_RELS)
        z.writestr("word/styles.xml", STYLES_XML)
        z.writestr("word/numbering.xml", NUMBERING_XML)
        z.writestr("word/settings.xml", _SETTINGS)
        z.writestr("docProps/core.xml", _core(title))
        z.writestr("docProps/app.xml", _APP)
    return buf.getvalue()


def write_docx(plan, title: Optional[str] = None) -> bytes:
    return _package(doc_part.build(plan), title or plan.title, _DOCX_MAIN)


def write_dotx(plan, title: Optional[str] = None) -> bytes:
    """Same layout, packaged as a Word template."""
    return _package(doc_part.build(plan), title or plan.title, _DOTX_MAIN)


def write_agreement_docx(composed, title: Optional[str] = None) -> bytes:
    """A power of attorney or fee agreement, packaged the same way as a filing."""
    return _package(
        agreement_part.build(composed), title or composed.get("title", ""), _DOCX_MAIN
    )
