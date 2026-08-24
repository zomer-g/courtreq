# -*- coding: utf-8 -*-
"""HTTP API.

    uvicorn courtreq.api:app --port 8787

Every endpoint takes the same uniform structure in the request body — the one
documented in ``docs/fields.md`` and validated by ``schema/request.schema.json``.
Interactive docs are at ``/docs`` once the server is running.
"""

from __future__ import annotations

import ipaddress
import json
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import quote, urlsplit

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
from fastapi.staticfiles import StaticFiles

from . import __version__, compose
from .lexicon import HEARING_KINDS
from .models import (
    CLIENT_ROLES,
    CONSENT_STATUSES,
    GENDERS,
    REASON_CATEGORIES,
    REQUEST_TYPES,
    Spec,
    validate,
)
from .recipes import blocks_for
from .ooxml import write_agreement_docx
from .render_docx import render_bytes
from .render_gdocs import render_batch_update
from .render_text import render as render_text

ROOT = Path(__file__).resolve().parent.parent
WEBAPP = Path(__file__).resolve().parent / "webapp"
DOCX_MEDIA = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_MEDIA = "application/pdf"

app = FastAPI(
    title="courtreq",
    version=__version__,
    description="יצירת בקשות לבית משפט ממבנה נתונים אחיד",
)


def _hostname(authority: str) -> str:
    """Strip the port from a Host-style ``host[:port]`` (IPv6-literal aware)."""
    authority = authority.strip()
    if authority.startswith("["):  # IPv6 literal, e.g. "[::1]:8931"
        end = authority.find("]")
        return authority[1:end] if end != -1 else authority[1:]
    return authority.rsplit(":", 1)[0] if ":" in authority else authority


def _is_loopback(hostname: str) -> bool:
    host = (hostname or "").strip().strip("[]").lower()
    if host in {"localhost", ""}:
        return host == "localhost"
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


@app.middleware("http")
async def _guard_local_only(request, call_next):
    """Defence in depth for a keyless localhost service. The server binds only to
    127.0.0.1, but a page on another site — open in the same browser — could still
    try to drive this API (CSRF) or reach it via DNS-rebinding. So every request
    must look loopback: the ``Host`` must resolve to localhost (blocks rebinding),
    and any ``Origin``/``Referer`` the browser attaches must be loopback too
    (blocks cross-site calls). Non-browser clients (curl, the CLI) send no Origin
    and pass untouched."""
    host = request.headers.get("host")
    if host is not None and not _is_loopback(_hostname(host)):
        return PlainTextResponse("forbidden: non-local host", status_code=403)
    for header in ("origin", "referer"):
        value = request.headers.get(header)
        if value and not _is_loopback(urlsplit(value).hostname or ""):
            return PlainTextResponse("forbidden: cross-origin request", status_code=403)
    return await call_next(request)


@app.middleware("http")
async def _no_cache_app_assets(request, call_next):
    """The app's static files change between builds; a local single-user tool has
    no reason to cache them. Without this the browser can run a stale app.js and
    the UI desyncs (e.g. filing fields showing under an agreement)."""
    response = await call_next(request)
    if request.url.path.startswith("/app"):
        response.headers["Cache-Control"] = "no-store, must-revalidate"
    return response


def _spec_or_422(payload: Dict[str, Any]) -> Spec:
    spec = Spec.from_dict(payload)
    errors, warnings = validate(spec)
    if errors:
        raise HTTPException(
            status_code=422,
            detail={"errors": errors, "warnings": warnings},
        )
    return spec


def _content_disposition(filename: str) -> str:
    """RFC 5987 encoding — the filenames are Hebrew."""
    return "attachment; filename*=UTF-8''" + quote(filename)


@app.post("/render/docx", response_class=Response, tags=["render"])
def render_docx_endpoint(payload: Dict[str, Any] = Body(...)) -> Response:
    """Return the filing as a .docx, named by the office convention."""
    plan = compose(_spec_or_422(payload))
    return Response(
        content=render_bytes(plan),
        media_type=DOCX_MEDIA,
        headers={"Content-Disposition": _content_disposition(plan.filename)},
    )


@app.post("/render/text", response_class=PlainTextResponse, tags=["render"])
def render_text_endpoint(
    payload: Dict[str, Any] = Body(...), body_only: bool = False
) -> PlainTextResponse:
    """Return the composed filing as plain text, for review before export."""
    plan = compose(_spec_or_422(payload))
    return PlainTextResponse(
        render_text(plan, body_only=body_only), media_type="text/plain; charset=utf-8"
    )


@app.post("/render/gdocs", tags=["render"])
def render_gdocs_endpoint(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    """Return a Google Docs ``documents.batchUpdate`` payload."""
    return render_batch_update(compose(_spec_or_422(payload)))


@app.post("/validate", tags=["meta"])
def validate_endpoint(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    """Check the input without rendering. Always 200; read ``valid``."""
    errors, warnings = validate(Spec.from_dict(payload))
    return {"valid": not errors, "errors": errors, "warnings": warnings}


@app.get("/request-types", tags=["meta"])
def request_types() -> Dict[str, Any]:
    """The taxonomy, plus the paragraph order each type composes."""
    return {
        "request_types": [
            {"name": name, "blocks": list(blocks_for(name))} for name in REQUEST_TYPES
        ],
        "reason_categories": list(REASON_CATEGORIES),
        "consent_statuses": list(CONSENT_STATUSES),
        "client_roles": list(CLIENT_ROLES),
        "genders": list(GENDERS),
        "hearing_kinds": list(HEARING_KINDS),
    }


@app.get("/schema", tags=["meta"])
def schema() -> JSONResponse:
    path = ROOT / "schema" / "request.schema.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="schema not bundled")
    return JSONResponse(json.loads(path.read_text(encoding="utf-8")))


@app.get("/examples", tags=["meta"])
def examples() -> List[str]:
    return sorted(p.stem for p in (ROOT / "examples").glob("*.json"))


@app.get("/examples/{name}", tags=["meta"])
def example(name: str) -> Dict[str, Any]:
    path = (ROOT / "examples" / (name + ".json")).resolve()
    if path.parent != (ROOT / "examples").resolve() or not path.exists():
        raise HTTPException(status_code=404, detail="unknown example")
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/health", tags=["meta"])
def health() -> Dict[str, str]:
    return {"status": "ok", "version": __version__}


# ---------------------------------------------------------------------------
# the local app
#
# A browser UI over the same engine: paste the flat text, pick a request type,
# get Word or a Google Doc. Everything under /app is for that page only; the
# endpoints above stay the machine-facing API.
# ---------------------------------------------------------------------------

from . import agreements  # noqa: E402
from . import caseimport  # noqa: E402
from . import formspec  # noqa: E402
from . import gdocs_upload  # noqa: E402
from . import store  # noqa: E402
from . import topdf  # noqa: E402
from . import textspec  # noqa: E402


@app.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    return RedirectResponse("/app/")


@app.get("/app/", include_in_schema=False)
def app_index() -> FileResponse:
    return FileResponse(WEBAPP / "index.html")


@app.get("/app/integration", include_in_schema=False)
def app_integration() -> FileResponse:
    return FileResponse(WEBAPP / "integration.html")


@app.get("/app/contract", tags=["app"])
def app_contract() -> Dict[str, Any]:
    """The input contract, for another system that feeds courtreq.

    Built from the live vocabularies, so it always describes what the parser
    currently accepts.
    """
    return textspec.contract()


@app.get("/app/meta", tags=["app"])
def app_meta() -> Dict[str, Any]:
    """Everything the page needs to build its controls."""
    return {
        "request_types": [
            {"name": name, "label": label} for name, label in textspec.TYPE_LABELS
        ],
        "examples": sorted(p.stem for p in (ROOT / "examples").glob("*.json")),
        "fields": [
            {"field": field, "keys": keys, "hint": hint}
            for field, keys, hint in textspec.FIELD_HELP
        ],
        "google": gdocs_upload.status(),
    }


@app.get("/app/example/{name}", response_class=PlainTextResponse, tags=["app"])
def app_example(name: str) -> PlainTextResponse:
    """An example, rendered back into the flat text format."""
    path = (ROOT / "examples" / (name + ".json")).resolve()
    if path.parent != (ROOT / "examples").resolve() or not path.exists():
        raise HTTPException(status_code=404, detail="unknown example")
    data = json.loads(path.read_text(encoding="utf-8"))
    return PlainTextResponse(
        textspec.to_text(data), media_type="text/plain; charset=utf-8"
    )


@app.post("/app/compose", tags=["app"])
def app_compose(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    """Compose from either input mode, and return what the page renders.

    Two ways in, one result:
      * ``{"case_id": ..., "request": {...}}`` — the structured form
      * ``{"text": "..."}``                    — the flat text box

    Never raises on bad input: the page shows ``problems`` / ``errors`` inline
    while the user is still filling the form.
    """
    problems: List[str] = []

    if payload.get("text"):
        spec_dict, problems = textspec.parse(payload["text"])
    else:
        case_id = payload.get("case_id")
        if not case_id:
            return {
                "spec": None, "document": None, "problems": [],
                "errors": ["לא נבחר תיק."], "warnings": [],
            }
        try:
            case_block = store.resolve_case(case_id)
        except store.NotFound:
            return {
                "spec": None, "document": None, "problems": [],
                "errors": ["התיק לא נמצא — ייתכן שנמחק."], "warnings": [],
            }
        spec_dict = {
            "case": case_block,
            "request": payload.get("request") or {},
            "render": payload.get("render") or {"layout": "A"},
        }

    override = payload.get("type")
    if override:
        spec_dict.setdefault("request", {})["type"] = override

    spec = Spec.from_dict(spec_dict)
    errors, warnings = validate(spec)
    if errors:
        return {
            "spec": spec_dict, "document": None,
            "problems": problems, "errors": errors, "warnings": warnings,
        }

    plan = compose(spec)
    return {
        "spec": spec_dict,
        "filename": plan.filename,
        "text": textspec.to_text(spec_dict),
        "document": {
            "title": plan.title,
            "opening": plan.opening,
            "items": [item.text for item in plan.items],
            "closing": plan.closing,
            "signature_name": plan.signature_name,
            "signature_role": plan.signature_role,
        },
        "problems": problems,
        "errors": [],
        "warnings": warnings,
    }


@app.post("/app/docx", response_class=Response, tags=["app"])
def app_docx(payload: Dict[str, Any] = Body(...)) -> Response:
    plan = compose(_spec_or_422(payload))
    return Response(
        content=render_bytes(plan),
        media_type=DOCX_MEDIA,
        headers={"Content-Disposition": _content_disposition(plan.filename)},
    )


@app.post("/app/pdf", response_class=Response, tags=["app"])
def app_pdf(payload: Dict[str, Any] = Body(...)) -> Response:
    """The filing as a PDF (converted from the .docx by Word)."""
    plan = compose(_spec_or_422(payload))
    try:
        data = topdf.to_pdf(render_bytes(plan))
    except topdf.PdfError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    name = plan.filename[:-5] + ".pdf" if plan.filename.endswith(".docx") else plan.filename
    return Response(content=data, media_type=PDF_MEDIA,
                    headers={"Content-Disposition": _content_disposition(name)})


@app.post("/app/gdoc", tags=["app"])
def app_gdoc(payload: Dict[str, Any] = Body(...)) -> Dict[str, str]:
    """Upload the .docx to Drive as a Google Doc and return its link."""
    plan = compose(_spec_or_422(payload))
    name = plan.filename[:-5] if plan.filename.endswith(".docx") else plan.filename
    try:
        return gdocs_upload.create_doc(render_bytes(plan), name)
    except gdocs_upload.GoogleNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:  # network, revoked grant, quota
        raise HTTPException(
            status_code=502, detail="Google Drive החזיר שגיאה: %s" % exc
        )


@app.post("/app/google/disconnect", tags=["app"])
def app_google_disconnect() -> Dict[str, bool]:
    return {"disconnected": gdocs_upload.disconnect()}




# ---------------------------------------------------------------------------
# case library and lawyer registry
# ---------------------------------------------------------------------------


@app.get("/app/forms", tags=["app"])
def app_forms() -> Dict[str, Any]:
    """Every request type's form definition, plus the shared option lists."""
    return formspec.all_forms()


@app.get("/app/cases", tags=["app"])
def app_cases() -> List[Dict[str, Any]]:
    return store.list_cases()


@app.post("/app/cases", tags=["app"])
def app_case_create(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    return store.save_case(
        payload.get("case") or {}, lawyer_id=payload.get("lawyer_id")
    )


@app.post("/app/cases/import", tags=["app"])
def app_case_import(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    """Read a case block out of a previous filing — pasted text or a .docx path."""
    path = (payload.get("path") or "").strip()
    text = payload.get("text") or ""
    try:
        if path:
            case_block, notes = caseimport.parse_docx(path)
        elif text.strip():
            case_block, notes = caseimport.parse_filing(text)
        else:
            raise HTTPException(status_code=422, detail="לא נמסר טקסט או נתיב קובץ")
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="הקובץ לא נמצא: %s" % path)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail="לא ניתן לקרוא את הקובץ: %s" % exc)
    return {"case": case_block, "notes": notes}


@app.get("/app/cases/{case_id}", tags=["app"])
def app_case_get(case_id: str) -> Dict[str, Any]:
    try:
        return store.get_case(case_id)
    except store.NotFound:
        raise HTTPException(status_code=404, detail="התיק לא נמצא")


@app.put("/app/cases/{case_id}", tags=["app"])
def app_case_update(case_id: str, payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    try:
        return store.save_case(
            payload.get("case") or {}, case_id=case_id,
            lawyer_id=payload.get("lawyer_id"),
        )
    except store.NotFound:
        raise HTTPException(status_code=404, detail="התיק לא נמצא")


@app.delete("/app/cases/{case_id}", tags=["app"])
def app_case_delete(case_id: str) -> Dict[str, bool]:
    try:
        store.delete_case(case_id)
    except store.NotFound:
        raise HTTPException(status_code=404, detail="התיק לא נמצא")
    return {"deleted": True}


@app.get("/app/lawyers", tags=["app"])
def app_lawyers() -> List[Dict[str, Any]]:
    return store.list_lawyers()


@app.post("/app/lawyers", tags=["app"])
def app_lawyer_create(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    try:
        return store.save_lawyer(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.put("/app/lawyers/{lawyer_id}", tags=["app"])
def app_lawyer_update(lawyer_id: str,
                      payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    try:
        return store.save_lawyer(payload, lawyer_id=lawyer_id)
    except store.NotFound:
        raise HTTPException(status_code=404, detail="עורך הדין לא נמצא")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.delete("/app/lawyers/{lawyer_id}", tags=["app"])
def app_lawyer_delete(lawyer_id: str) -> Dict[str, bool]:
    try:
        store.delete_lawyer(lawyer_id)
    except store.NotFound:
        raise HTTPException(status_code=404, detail="עורך הדין לא נמצא")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# powers of attorney and fee agreements
#
# Same shape as the filing endpoints: compose returns errors inline and never
# raises, then the caller posts what it got back to get a document.
# ---------------------------------------------------------------------------


@app.get("/app/agreement/forms", tags=["agreements"])
def agreement_forms() -> Dict[str, Any]:
    return formspec.all_agreement_forms()


def _agreement_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Merge the chosen lawyer into the payload as ``counsel``."""
    data = dict(payload.get("data") or {})
    lawyer_id = payload.get("lawyer_id")
    if lawyer_id:
        try:
            data["counsel"] = store.lawyer_as_counsel(store.get_lawyer(lawyer_id))
        except store.NotFound:
            data.setdefault("counsel", {})
    case_id = payload.get("case_id")
    typed = [c for c in (data.get("clients") or []) if (c or {}).get("name")]
    if case_id and not typed and not (data.get("client_name") or "").strip():
        # a case was picked but no client was typed — take it from the case
        try:
            client = (store.resolve_case(case_id).get("client") or {})
            if client.get("name"):
                data["clients"] = [{"name": client["name"],
                                    "id": client.get("id_number") or ""}]
        except store.NotFound:
            pass
    return data


@app.post("/app/agreement/compose", tags=["agreements"])
def agreement_compose(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    document_type = payload.get("type") or ""
    data = _agreement_payload(payload)

    errors, warnings = agreements.validate(document_type, data)
    if errors:
        return {"data": data, "document": None, "errors": errors, "warnings": warnings}

    composed = agreements.compose(document_type, data)
    return {
        "data": data,
        "filename": composed["filename"],
        "text": agreements.preview_text(composed),
        "document": {
            "title": composed["title"],
            "lines": [
                {"text": line.text, "kind": line.kind} for line in composed["lines"]
            ],
            "signature_row": composed.get("signature_row"),
        },
        "errors": [],
        "warnings": warnings,
    }


def _agreement_docx(payload: Dict[str, Any]):
    document_type = payload.get("type") or ""
    data = _agreement_payload(payload)
    errors, warnings = agreements.validate(document_type, data)
    if errors:
        raise HTTPException(status_code=422,
                            detail={"errors": errors, "warnings": warnings})
    composed = agreements.compose(document_type, data)
    return composed, write_agreement_docx(composed)


@app.post("/app/agreement/docx", response_class=Response, tags=["agreements"])
def agreement_docx(payload: Dict[str, Any] = Body(...)) -> Response:
    composed, data = _agreement_docx(payload)
    return Response(
        content=data,
        media_type=DOCX_MEDIA,
        headers={"Content-Disposition": _content_disposition(composed["filename"])},
    )


@app.post("/app/agreement/pdf", response_class=Response, tags=["agreements"])
def agreement_pdf(payload: Dict[str, Any] = Body(...)) -> Response:
    """The power of attorney / fee agreement as a PDF (converted by Word)."""
    composed, docx = _agreement_docx(payload)
    try:
        data = topdf.to_pdf(docx)
    except topdf.PdfError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    name = composed["filename"]
    name = name[:-5] + ".pdf" if name.endswith(".docx") else name + ".pdf"
    return Response(content=data, media_type=PDF_MEDIA,
                    headers={"Content-Disposition": _content_disposition(name)})


@app.post("/app/agreement/gdoc", tags=["agreements"])
def agreement_gdoc(payload: Dict[str, Any] = Body(...)) -> Dict[str, str]:
    composed, data = _agreement_docx(payload)
    name = composed["filename"]
    name = name[:-5] if name.endswith(".docx") else name
    try:
        return gdocs_upload.create_doc(data, name)
    except gdocs_upload.GoogleNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502,
                            detail="Google Drive החזיר שגיאה: %s" % exc)


# Mounted last on purpose: routes are matched in order, and a mount at /app
# would otherwise shadow every /app/... endpoint declared below it.
app.mount("/app", StaticFiles(directory=str(WEBAPP)), name="app")
