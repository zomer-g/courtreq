# -*- coding: utf-8 -*-
"""Format fidelity of the generated .docx.

The reference is a filing the office actually sent to court. These tests assert
the generated package carries the same page geometry, font, sizes, indents and
numbering definition — the things that make a filing look like the ones already
in the client folder.
"""

import json
import re
import sys
import zipfile
from io import BytesIO
from pathlib import Path
from xml.dom.minidom import parseString

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import courtreq  # noqa: E402

EXAMPLES = sorted((ROOT / "examples").glob("*.json"))
IDS = [p.stem for p in EXAMPLES]

# measured from
# I:\Shared drives\משרד\מרים לוי\בקשה לפטור מהתייצבות 11111-01-25 17092025.docx
REFERENCE = {
    "page": ("11906", "16838"),
    "margin": "1247",
    "font": "David",
    "body_half_points": "24",     # 12pt
    "header_half_points": "28",   # 14pt
    "title_half_points": "36",    # 18pt, per the filed PDFs
    "list_indent": ("1077", "357"),
}


def docx_for(path):
    spec = courtreq.load(json.loads(path.read_text(encoding="utf-8")))
    return courtreq.build_docx(spec)


def parts(data):
    with zipfile.ZipFile(BytesIO(data)) as z:
        return {name: z.read(name).decode("utf-8") for name in z.namelist()}


@pytest.fixture(scope="module")
def sample():
    return parts(docx_for(ROOT / "examples" / "exempt_medical.json"))


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_every_part_is_well_formed_xml(path):
    for name, xml in parts(docx_for(path)).items():
        parseString(xml.encode("utf-8"))


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_opens_with_a_real_ooxml_consumer(path):
    docx = pytest.importorskip("docx")
    document = docx.Document(BytesIO(docx_for(path)))
    assert len(document.paragraphs) > 10
    assert {"Normal", "Heading 1", "Body Text Indent 2"} >= {
        p.style.name for p in document.paragraphs
    }


def test_page_geometry_matches_the_reference(sample):
    sect = re.search(r"<w:sectPr>.*?</w:sectPr>", sample["word/document.xml"], re.S).group(0)
    w, h = REFERENCE["page"]
    assert 'w:w="%s"' % w in sect and 'w:h="%s"' % h in sect
    for side in ("top", "right", "bottom", "left"):
        assert 'w:%s="%s"' % (side, REFERENCE["margin"]) in sect
    assert "<w:bidi/>" in sect and "<w:rtlGutter/>" in sect


def test_font_is_david_everywhere(sample):
    doc = sample["word/document.xml"]
    fonts = set(re.findall(r'<w:rFonts[^>]*w:cs="([^"]+)"', doc))
    fonts |= set(re.findall(r'<w:rFonts[^>]*w:cs="([^"]+)"', sample["word/styles.xml"]))
    assert fonts == {REFERENCE["font"]}
    assert REFERENCE["font"] in sample["word/numbering.xml"]


def test_type_sizes_match_the_reference(sample):
    doc = sample["word/document.xml"]
    sizes = set(re.findall(r'<w:sz w:val="(\d+)"/>', doc))
    assert sizes <= {
        REFERENCE["body_half_points"],
        REFERENCE["header_half_points"],
        REFERENCE["title_half_points"],
    }
    assert REFERENCE["title_half_points"] in sizes


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_every_run_is_marked_right_to_left(path):
    doc = parts(docx_for(path))["word/document.xml"]
    runs = re.findall(r"<w:r><w:rPr>.*?</w:rPr>", doc)
    assert runs
    assert all("<w:rtl/>" in r for r in runs)


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_paragraph_marks_carry_the_font(path):
    """Without this Word resolves the mark's Latin font from the theme, embeds
    it, and types the next character in the wrong face."""
    doc = parts(docx_for(path))["word/document.xml"]
    paragraphs = re.findall(r"<w:p>.*?</w:p>", doc)
    assert paragraphs
    for para in paragraphs:
        ppr = re.search(r"<w:pPr>.*?</w:pPr>", para)
        assert ppr, para[:80]
        assert 'w:ascii="David"' in ppr.group(0)


def test_numbering_definition_matches_the_reference(sample):
    num = sample["word/numbering.xml"]
    assert '<w:numFmt w:val="decimal"/>' in num
    assert '<w:lvlText w:val="%1."/>' in num
    assert '<w:num w:numId="2">' in num

    left, hanging = REFERENCE["list_indent"]
    doc = sample["word/document.xml"]
    assert '<w:ind w:left="%s" w:hanging="%s"/>' % (left, hanging) in doc
    assert '<w:numId w:val="2"/>' in doc


def test_list_items_and_closing_are_all_numbered(sample):
    doc = sample["word/document.xml"]
    plan = courtreq.compose(
        courtreq.load(
            json.loads((ROOT / "examples" / "exempt_medical.json").read_text(encoding="utf-8"))
        )
    )
    # every body item plus the closing formula carries the list reference
    assert doc.count('<w:numId w:val="2"/>') == len(plan.items) + 1


@pytest.mark.parametrize("path", EXAMPLES, ids=IDS)
def test_filename_follows_the_office_convention(path):
    spec = courtreq.load(json.loads(path.read_text(encoding="utf-8")))
    name = courtreq.compose(spec).filename
    assert name.endswith(".docx")
    assert spec.case.docket.number in name
    # trailing DDMMYYYY stamp
    assert re.search(r"\s\d{8}\.docx$", name)
    assert not re.search(r'[\\/:*?"<>|]', name)
