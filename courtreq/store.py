# -*- coding: utf-8 -*-
"""Local store for cases and lawyers.

Two JSON files under ``~/.courtreq``. Plain JSON rather than a database so the
data stays readable, backup-able and hand-editable — this is one lawyer's case
list on one machine, not a multi-user system.

    cases.json    the case block of every file, keyed by id
    lawyers.json  the signing lawyers, so the signature block is a pick not a retype

Writes are atomic: a temp file in the same directory, then ``os.replace``. A
crash mid-write leaves the previous version intact rather than a truncated file.
"""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

CONFIG_DIR = Path(os.path.expanduser("~")) / ".courtreq"
CASES_FILE = CONFIG_DIR / "cases.json"
LAWYERS_FILE = CONFIG_DIR / "lawyers.json"

# Seeded on first run. Only the name and gender are known; everything else is
# filled in through the app, because those details vary per lawyer.
SEED_LAWYERS = [
    {"name": "גיא זומר", "gender": "m"},
    {"name": "טליה גרידיש", "gender": "f"},
]


class NotFound(KeyError):
    pass


def _now() -> str:
    # microseconds, not seconds: two saves in the same second must still sort
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


def _read(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        # a corrupt file must not take the app down; keep it for inspection
        broken = path.with_suffix(path.suffix + ".broken")
        try:
            path.replace(broken)
        except OSError:
            pass
        return default


def _write(path: Path, data: Any) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=str(CONFIG_DIR), suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temp, path)
    except BaseException:
        try:
            os.unlink(temp)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# lawyers
# ---------------------------------------------------------------------------


def list_lawyers() -> List[Dict[str, Any]]:
    lawyers = _read(LAWYERS_FILE, None)
    if lawyers is None:
        lawyers = [dict(entry, id=_new_id(), created=_now()) for entry in SEED_LAWYERS]
        _write(LAWYERS_FILE, lawyers)
    return lawyers


def get_lawyer(lawyer_id: str) -> Dict[str, Any]:
    for lawyer in list_lawyers():
        if lawyer["id"] == lawyer_id:
            return lawyer
    raise NotFound(lawyer_id)


def save_lawyer(payload: Dict[str, Any], lawyer_id: Optional[str] = None) -> Dict[str, Any]:
    lawyers = list_lawyers()
    fields = {
        key: (payload.get(key) or "").strip()
        for key in ("name", "license", "address", "phone", "fax", "email")
    }
    fields["gender"] = payload.get("gender") or "m"
    if not fields["name"]:
        raise ValueError("שם עורך הדין חסר")

    if lawyer_id:
        for index, lawyer in enumerate(lawyers):
            if lawyer["id"] == lawyer_id:
                lawyers[index] = dict(lawyer, **fields, updated=_now())
                _write(LAWYERS_FILE, lawyers)
                return lawyers[index]
        raise NotFound(lawyer_id)

    entry = dict(fields, id=_new_id(), created=_now())
    lawyers.append(entry)
    _write(LAWYERS_FILE, lawyers)
    return entry


def delete_lawyer(lawyer_id: str) -> None:
    lawyers = list_lawyers()
    remaining = [lawyer for lawyer in lawyers if lawyer["id"] != lawyer_id]
    if len(remaining) == len(lawyers):
        raise NotFound(lawyer_id)
    _write(LAWYERS_FILE, remaining)


def lawyer_as_counsel(lawyer: Dict[str, Any]) -> Dict[str, Any]:
    """Shape a lawyer record into the ``case.counsel`` block."""
    return {
        key: lawyer.get(key) or None
        for key in ("name", "gender", "license", "address", "phone", "fax", "email")
    }


# ---------------------------------------------------------------------------
# cases
# ---------------------------------------------------------------------------


def _case_label(case: Dict[str, Any]) -> str:
    """What the case picker shows: client name, then docket."""
    client = ((case.get("client") or {}).get("name") or "").strip()
    docket = case.get("docket") or {}
    number = " ".join(x for x in (docket.get("type"), docket.get("number")) if x).strip()
    return " — ".join(x for x in (client, number) if x) or "תיק ללא שם"


def list_cases() -> List[Dict[str, Any]]:
    cases = _read(CASES_FILE, [])
    cases.sort(key=lambda entry: entry.get("updated") or entry.get("created") or "",
               reverse=True)
    return cases


def get_case(case_id: str) -> Dict[str, Any]:
    for case in list_cases():
        if case["id"] == case_id:
            return case
    raise NotFound(case_id)


def save_case(case_block: Dict[str, Any], case_id: Optional[str] = None,
              lawyer_id: Optional[str] = None) -> Dict[str, Any]:
    cases = _read(CASES_FILE, [])
    record = {
        "case": case_block,
        "lawyer_id": lawyer_id,
        "label": _case_label(case_block),
        "updated": _now(),
    }

    if case_id:
        for index, existing in enumerate(cases):
            if existing["id"] == case_id:
                cases[index] = dict(existing, **record)
                _write(CASES_FILE, cases)
                return cases[index]
        raise NotFound(case_id)

    entry = dict(record, id=_new_id(), created=_now())
    cases.append(entry)
    _write(CASES_FILE, cases)
    return entry


def delete_case(case_id: str) -> None:
    cases = _read(CASES_FILE, [])
    remaining = [case for case in cases if case["id"] != case_id]
    if len(remaining) == len(cases):
        raise NotFound(case_id)
    _write(CASES_FILE, remaining)


def touch_case(case_id: str) -> None:
    """Bump a case to the top of the list after it is used."""
    cases = _read(CASES_FILE, [])
    for case in cases:
        if case["id"] == case_id:
            case["updated"] = _now()
            _write(CASES_FILE, cases)
            return


def resolve_case(case_id: str) -> Dict[str, Any]:
    """The stored case block with the chosen lawyer merged into ``counsel``."""
    record = get_case(case_id)
    case_block = json.loads(json.dumps(record.get("case") or {}))
    if record.get("lawyer_id"):
        try:
            case_block["counsel"] = lawyer_as_counsel(get_lawyer(record["lawyer_id"]))
        except NotFound:
            pass  # the lawyer was deleted; keep whatever the case already holds
    return case_block
