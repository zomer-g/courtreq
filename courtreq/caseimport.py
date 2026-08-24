# -*- coding: utf-8 -*-
"""Read the case block out of a filing that was already sent to court.

Adding a case by hand means retyping the court, the docket, the client and the
whole office block — details that already sit in the last request filed in that
matter. This reads them back out, from a pasted text or straight from a .docx
on disk.

It only ever fills the ``case`` block. Nothing about the specific request is
carried over: that changes every time, and a stale hearing date silently copied
forward is exactly the defect this project exists to remove.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

_TAG = re.compile(r"<[^>]+>")

_ROLE_BY_LABEL = {
    "המבקש": ("applicant", "m"),
    "המבקשת": ("applicant", "f"),
    "המבקשים": ("applicant", "mp"),
    "המבקשות": ("applicant", "fp"),
    "המשיב": ("respondent", "m"),
    "המשיבה": ("respondent", "f"),
    "הנאשם": ("defendant", "m"),
    "הנאשמת": ("defendant", "f"),
    "מבקש": ("applicant", "m"),
    "מבקשת": ("applicant", "f"),
}

# docket prefixes seen across the corpus
_DOCKET = re.compile(r'((?:[א-ת]{1,4}"[א-ת]|[א-ת]{2,4})\s*)?(\d{1,6}-\d{2}-\d{2})')
_COUNSEL = re.compile(r'ע"י\s+ב"כ\s+(?:עוה"ד|עו"ד)\s+([^\n,()]+)')
_LICENCE = re.compile(r"מ\.?\s*ר\.?\s*(\d+)")
_PHONE = re.compile(r"טל[':\s]+([\d\-+() ]{7,})")
_FAX = re.compile(r"פקס[':\s]+([\d\-+() ]{7,})")
_JUDGE = re.compile(r"כב['׳]?\s*(?:ה)?שו['׳]?\s*(?:פט[ת]?)?\s*(.+)")

# the tl8 layout puts the role at the end of the line instead of before a colon:
#     סאמי חורי   מבקש
_TRAILING_ROLE = re.compile(
    r"^(.{2,60}?)\s+(מבקש|מבקשת|מבקשים|מבקשות|משיב|משיבה|נאשם|נאשמת)$"
)


def docx_text(path) -> str:
    """Plain text of a .docx, without needing Word."""
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml").decode("utf-8")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab[^>]*/>", "\t", xml)
    xml = re.sub(r"<w:br[^>]*/>", "\n", xml)
    text = _TAG.sub("", xml)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line)


def _split_label(line: str) -> Tuple[str, str]:
    """``המבקשת: מרים לוי`` -> label, value."""
    if ":" not in line:
        return "", ""
    label, value = line.split(":", 1)
    return label.strip(), value.strip()


def parse_filing(text: str) -> Tuple[Dict[str, Any], List[str]]:
    """Return ``(case_block, notes)``.

    ``notes`` lists what could not be found, so the app can point at the fields
    that still need filling instead of presenting a half-empty form silently.
    """
    lines = [line.strip() for line in text.replace("\r\n", "\n").split("\n")]
    lines = [line for line in lines if line]
    notes: List[str] = []

    case: Dict[str, Any] = {
        "court": {}, "docket": {}, "client": {}, "counsel": {},
        "opponent": {"label": "המשיבה", "name": "מדינת ישראל"},
    }

    # ---- court, city and docket: the first few lines --------------------
    head = lines[:6]
    for line in head:
        if "בית המשפט" in line and not case["court"].get("name"):
            name = line.split("\t")[0].strip()
            # the docket often shares the line
            name = _DOCKET.sub("", name).strip(" \t-—")
            case["court"]["name"] = name
            break

    for line in head:
        match = _DOCKET.search(line)
        if match:
            case["docket"]["type"] = (match.group(1) or "").strip()
            case["docket"]["number"] = match.group(2)
            break

    # the city line follows the court line and names no party
    if case["court"].get("name"):
        for index, line in enumerate(lines[:6]):
            if case["court"]["name"] in line:
                for candidate in lines[index + 1:index + 3]:
                    if (":" not in candidate and "בית המשפט" not in candidate
                            and not _DOCKET.search(candidate)
                            and not candidate.startswith("כב")):
                        case["court"]["city_line"] = candidate
                    break
                break

    for line in head:
        if line.startswith("כב"):
            match = _JUDGE.match(line)
            if match:
                case["court"]["judge"] = match.group(1).strip()
            break

    # ---- parties --------------------------------------------------------
    for line in lines[:25]:
        label, value = _split_label(line)
        if not label:
            continue
        role = _ROLE_BY_LABEL.get(label)
        if role and not case["client"].get("name"):
            name = value.split("\t")[-1].strip() if "\t" in value else value
            name = re.sub(r"\(.*?\)", "", name).strip().rstrip(",")
            if name and "מדינת ישראל" not in name:
                case["client"]["name"] = name
                case["client"]["role"], case["client"]["gender"] = role
        elif "מדינת ישראל" in value or label in ("המשיבה", "המאשימה"):
            if case["client"].get("name"):
                case["opponent"]["label"] = label
                case["opponent"]["name"] = value.split("\t")[-1].strip() or "מדינת ישראל"

    # the tl8 layout has no label before the name — the role trails it instead
    if not case["client"].get("name"):
        for line in lines[:25]:
            match = _TRAILING_ROLE.match(line)
            if not match:
                continue
            name = match.group(1).strip().rstrip(",")
            label = match.group(2)
            if "מדינת ישראל" in name or "בית המשפט" in name:
                if not case["client"].get("name"):
                    case["opponent"]["label"] = "ה" + label
                continue
            role, gender = _ROLE_BY_LABEL.get(label, ("applicant", "m"))
            case["client"]["name"] = name
            case["client"]["role"] = role
            case["client"]["gender"] = gender
            break

    # a defendant index in brackets belongs to the client, e.g. "(נאשם 2)"
    index_match = re.search(
        r"\((נאשם|נאשמת|נאשמים|נאשמות|משיב|משיבה)\s*(\d+)\)", text)
    if index_match and case["client"].get("name"):
        case["client"]["defendant_index"] = "%s %s" % index_match.groups()

    # ---- counsel: ours first, the other side's second -------------------
    counsels = _COUNSEL.findall(text)
    if counsels:
        name = counsels[0].strip().rstrip(",")
        licence = _LICENCE.search(name)
        if licence:
            case["counsel"]["license"] = licence.group(1)
            name = name[: licence.start()].strip().rstrip(",")
        case["counsel"]["name"] = name
        if len(counsels) > 1:
            case["opponent"]["counsel"] = counsels[1].strip().rstrip(",")

    licence = _LICENCE.search(text)
    if licence and not case["counsel"].get("license"):
        case["counsel"]["license"] = licence.group(1)

    for line in lines[:25]:
        if line.startswith(("מרח'", "מרחוב", "רח'")) and not case["counsel"].get("address"):
            case["counsel"]["address"] = line
    phone = _PHONE.search(text)
    if phone:
        case["counsel"]["phone"] = phone.group(1).strip()
    fax = _FAX.search(text)
    if fax:
        case["counsel"]["fax"] = fax.group(1).strip()

    # ---- what is still missing -----------------------------------------
    if not case["court"].get("name"):
        notes.append("שם בית המשפט לא זוהה")
    if not case["docket"].get("number"):
        notes.append("מספר התיק לא זוהה")
    if not case["client"].get("name"):
        notes.append("שם הלקוח לא זוהה")
    if not case["counsel"].get("name"):
        notes.append("שם עורך הדין לא זוהה")
    if case["client"].get("name"):
        notes.append(
            "בדוק את המגדר של הלקוח — הוא נקבע לפי תווית הצד ולא תמיד מדויק"
        )

    return case, notes


def parse_docx(path) -> Tuple[Dict[str, Any], List[str]]:
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(str(source))
    if source.suffix.lower() != ".docx":
        raise ValueError("נדרש קובץ .docx")
    return parse_filing(docx_text(source))
