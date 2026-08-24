# -*- coding: utf-8 -*-
"""``word/numbering.xml``.

One decimal list, reproducing the definition measured in the corpus files:
``<w:lvlText w:val="%1."/>`` with ``ind left=1080 hanging=360``. The paragraphs
override the indent to 1077/357, which is what Word itself wrote there.

This part is the reason the renderer emits OOXML directly — python-docx has no
API for creating a numbering definition.
"""

from .xml import FONT, NUM_ID

_ABSTRACT_ID = 1

_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'

NUMBERING_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    "<w:numbering " + _W + ">"
    '<w:abstractNum w:abstractNumId="%(abstract)d">'
    '<w:multiLevelType w:val="singleLevel"/>'
    '<w:lvl w:ilvl="0">'
    '<w:start w:val="1"/>'
    '<w:numFmt w:val="decimal"/>'
    '<w:lvlText w:val="%%1."/>'
    '<w:lvlJc w:val="left"/>'
    "<w:pPr>"
    '<w:tabs><w:tab w:val="num" w:pos="1080"/></w:tabs>'
    '<w:ind w:left="1080" w:hanging="360"/>'
    "</w:pPr>"
    '<w:rPr><w:rFonts w:hint="cs" w:ascii="%(font)s" w:hAnsi="%(font)s"'
    ' w:cs="%(font)s"/></w:rPr>'
    "</w:lvl>"
    "</w:abstractNum>"
    '<w:num w:numId="%(num)d">'
    '<w:abstractNumId w:val="%(abstract)d"/>'
    "</w:num>"
    "</w:numbering>"
) % {"abstract": _ABSTRACT_ID, "num": NUM_ID, "font": FONT}
