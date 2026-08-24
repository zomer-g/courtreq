# -*- coding: utf-8 -*-
"""Small builders for WordprocessingML runs and paragraphs."""

from __future__ import annotations

from typing import Iterable, List, Optional

FONT = "David"

# point sizes, in half-points as OOXML wants them
SZ_BODY = 24        # 12pt
SZ_HEADER = 28      # 14pt
SZ_TITLE = 36       # 18pt

# indents, in twips, measured from the right margin in a bidi paragraph
IND_LABEL = 2160
IND_VALUE = 3600
IND_VERSUS = 2880
IND_SIGNATURE = 6480
IND_LIST = 1077
HANG_LIST = 357
IND_PLAIN_LIST = 1440

# page geometry
PAGE_W = 11906
PAGE_H = 16838
MARGIN = 1247
CONTENT_W = PAGE_W - 2 * MARGIN     # 9412

NUM_ID = 2                          # the decimal list defined in numbering.xml


def esc(text: str) -> str:
    """Escape text for an XML text node."""
    if text is None:
        return ""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _rfonts() -> str:
    return ('<w:rFonts w:ascii="%s" w:hAnsi="%s" w:cs="%s" w:eastAsia="%s"/>'
            % (FONT, FONT, FONT, FONT))


def mark_props(size: int = SZ_BODY, bold: bool = False,
               underline: bool = False) -> str:
    """Run properties for the paragraph mark itself."""
    out = [_rfonts()]
    if bold:
        out.append("<w:b/><w:bCs/>")
    out.append('<w:u w:val="%s"/>' % ("single" if underline else "none"))
    out.append('<w:sz w:val="%d"/><w:szCs w:val="%d"/>' % (size, size))
    out.append("<w:rtl/>")
    return "<w:rPr>" + "".join(out) + "</w:rPr>"


def run(text: str, size: int = SZ_BODY, bold: bool = False,
        underline: bool = False) -> str:
    """A single run. Always David, always marked right-to-left."""
    rpr = [_rfonts()]
    if bold:
        rpr.append("<w:b/><w:bCs/>")
    rpr.append('<w:u w:val="%s"/>' % ("single" if underline else "none"))
    rpr.append('<w:sz w:val="%d"/><w:szCs w:val="%d"/>' % (size, size))
    rpr.append("<w:rtl/>")
    return (
        "<w:r><w:rPr>" + "".join(rpr) + "</w:rPr>"
        + '<w:t xml:space="preserve">' + esc(text) + "</w:t></w:r>"
    )


def tab_run() -> str:
    return "<w:r><w:tab/></w:r>"


def para(
    runs: Iterable[str],
    style: Optional[str] = None,
    ind_left: Optional[int] = None,
    hanging: Optional[int] = None,
    justify: bool = False,
    center: bool = False,
    numbered: bool = False,
    tabs: Optional[List[tuple]] = None,
    line_spacing: Optional[int] = None,
    mark_size: int = SZ_BODY,
) -> str:
    """One paragraph.

    ``ind_left`` and the tab positions are measured from the right margin,
    because every paragraph here carries ``<w:bidi/>``.
    """
    ppr = ["<w:bidi/>"]
    if style:
        ppr.insert(0, '<w:pStyle w:val="%s"/>' % style)
    if numbered:
        ppr.append('<w:numPr><w:ilvl w:val="0"/><w:numId w:val="%d"/></w:numPr>' % NUM_ID)
    if tabs:
        ppr.append(
            "<w:tabs>"
            + "".join('<w:tab w:val="%s" w:pos="%d"/>' % (val, pos) for val, pos in tabs)
            + "</w:tabs>"
        )
    if line_spacing:
        ppr.append('<w:spacing w:line="%d" w:lineRule="auto"/>' % line_spacing)
    if ind_left is not None:
        ind = '<w:ind w:left="%d"' % ind_left
        if hanging:
            ind += ' w:hanging="%d"' % hanging
        ppr.append(ind + "/>")
    if center:
        ppr.append('<w:jc w:val="center"/>')
    elif justify:
        ppr.append('<w:jc w:val="both"/>')

    ppr.append(mark_props(mark_size))
    return "<w:p><w:pPr>" + "".join(ppr) + "</w:pPr>" + "".join(runs) + "</w:p>"


def empty_para(size: int = SZ_BODY) -> str:
    return para([], mark_size=size)


SECT_PR = (
    "<w:sectPr>"
    '<w:pgSz w:w="%d" w:h="%d"/>'
    '<w:pgMar w:top="%d" w:right="%d" w:bottom="%d" w:left="%d"'
    ' w:header="709" w:footer="709" w:gutter="0"/>'
    '<w:cols w:space="708"/>'
    "<w:bidi/><w:rtlGutter/>"
    '<w:docGrid w:linePitch="360"/>'
    "</w:sectPr>"
) % (PAGE_W, PAGE_H, MARGIN, MARGIN, MARGIN, MARGIN)
