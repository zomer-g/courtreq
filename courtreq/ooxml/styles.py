# -*- coding: utf-8 -*-
"""``word/styles.xml``.

Three styles carry the whole document, matching the measured corpus file:

``Normal``            David, 12pt, bidi
``Heading1``          the filing title — centred, 18pt, bold, underlined
``BodyTextIndent2``   the numbered body — 1.5 line spacing, indented
"""

from .xml import FONT, SZ_BODY, SZ_TITLE

_W = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
)

STYLES_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    "<w:styles " + _W + ">"
    # ------------------------------------------------------------------ defaults
    "<w:docDefaults>"
    "<w:rPrDefault><w:rPr>"
    '<w:rFonts w:ascii="%(font)s" w:eastAsia="%(font)s" w:hAnsi="%(font)s"'
    ' w:cs="%(font)s"/>'
    '<w:sz w:val="%(body)d"/><w:szCs w:val="%(body)d"/>'
    '<w:lang w:val="en-US" w:eastAsia="he-IL" w:bidi="he-IL"/>'
    "</w:rPr></w:rPrDefault>"
    "<w:pPrDefault><w:pPr><w:bidi/></w:pPr></w:pPrDefault>"
    "</w:docDefaults>"
    # ------------------------------------------------------------------- Normal
    '<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
    '<w:name w:val="Normal"/><w:qFormat/>'
    "<w:pPr><w:bidi/></w:pPr>"
    '<w:rPr><w:rFonts w:cs="%(font)s"/>'
    '<w:sz w:val="%(body)d"/><w:szCs w:val="%(body)d"/>'
    '<w:u w:val="none"/></w:rPr>'
    "</w:style>"
    # ----------------------------------------------------------------- Heading1
    '<w:style w:type="paragraph" w:styleId="Heading1">'
    '<w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>'
    '<w:next w:val="Normal"/><w:qFormat/>'
    '<w:pPr><w:keepNext/><w:bidi/><w:jc w:val="center"/>'
    '<w:outlineLvl w:val="0"/></w:pPr>'
    '<w:rPr><w:b/><w:bCs/>'
    '<w:sz w:val="%(title)d"/><w:szCs w:val="%(title)d"/>'
    '<w:u w:val="single"/></w:rPr>'
    "</w:style>"
    # ---------------------------------------------------------- BodyTextIndent2
    '<w:style w:type="paragraph" w:styleId="BodyTextIndent2">'
    '<w:name w:val="Body Text Indent 2"/><w:basedOn w:val="Normal"/>'
    "<w:pPr><w:bidi/>"
    '<w:spacing w:line="360" w:lineRule="auto"/>'
    '<w:ind w:left="1140"/></w:pPr>'
    '<w:rPr><w:sz w:val="%(body)d"/><w:szCs w:val="%(body)d"/>'
    '<w:u w:val="none"/></w:rPr>'
    "</w:style>"
    "</w:styles>"
) % {"font": FONT, "body": SZ_BODY, "title": SZ_TITLE}
