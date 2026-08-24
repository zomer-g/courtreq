# -*- coding: utf-8 -*-
"""Create the filing as a Google Doc in the user's own Drive.

The .docx is uploaded with ``mimeType: application/vnd.google-apps.document``,
so Drive converts it on the way in. That keeps a single source of truth for the
layout: the same bytes that go to court become the Google Doc, rather than a
second rendering that could drift.

One-time setup is a Google Cloud project with the Docs and Drive APIs enabled
and an OAuth client of type "Desktop app". Save its JSON as::

    %USERPROFILE%\\.courtreq\\credentials.json

The first export opens a browser to authorise; the grant is cached in
``token.json`` next to it and reused after that. See ``docs/app.md``.

Nothing here uploads anything until the caller asks for it — the Word path never
touches the network.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

# drive.file limits access to files this app itself created — it cannot read
# anything else in the Drive, which is the right scope for a document generator
SCOPES = ["https://www.googleapis.com/auth/drive.file"]

DOCX_MIME = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
GDOC_MIME = "application/vnd.google-apps.document"

CONFIG_DIR = Path(os.path.expanduser("~")) / ".courtreq"
CREDENTIALS = CONFIG_DIR / "credentials.json"
TOKEN = CONFIG_DIR / "token.json"


class GoogleNotConfigured(RuntimeError):
    """Raised with a Hebrew, actionable message when setup is incomplete."""


def _require_libraries():
    try:
        from google.auth.transport.requests import Request  # noqa: F401
        from google.oauth2.credentials import Credentials  # noqa: F401
        from google_auth_oauthlib.flow import InstalledAppFlow  # noqa: F401
        from googleapiclient.discovery import build  # noqa: F401
        from googleapiclient.http import MediaInMemoryUpload  # noqa: F401
    except ImportError:
        raise GoogleNotConfigured(
            "חסרות ספריות Google. התקן:\n"
            "    pip install google-auth-oauthlib google-api-python-client"
        )


def is_configured() -> bool:
    """True when credentials.json exists — not that the user has authorised yet."""
    return CREDENTIALS.exists()


def is_connected() -> bool:
    """True when a cached grant exists, so no browser step is needed."""
    return TOKEN.exists()


def status() -> Dict[str, Any]:
    """What the UI needs to decide whether to offer the Google Docs button."""
    try:
        _require_libraries()
        libraries = True
        message = ""
    except GoogleNotConfigured as exc:
        libraries = False
        message = str(exc)

    return {
        "libraries": libraries,
        "configured": is_configured(),
        "connected": is_connected(),
        "credentials_path": str(CREDENTIALS),
        "message": message,
    }


def _credentials():
    _require_libraries()
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    if not CREDENTIALS.exists():
        raise GoogleNotConfigured(
            "לא נמצא קובץ הרשאות Google.\n"
            "צור פרויקט ב-Google Cloud, הפעל את Google Drive API, צור מזהה OAuth\n"
            'מסוג "Desktop app", והורד את ה-JSON אל:\n'
            "    %s\n"
            "ההוראות המלאות: docs/app.md" % CREDENTIALS
        )

    creds = None
    if TOKEN.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
        except (ValueError, json.JSONDecodeError):
            creds = None

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        from google.auth.exceptions import RefreshError

        try:
            creds.refresh(Request())
            TOKEN.write_text(creds.to_json(), encoding="utf-8")
            return creds
        except RefreshError:
            # the grant was revoked or expired past refresh — start over
            TOKEN.unlink(missing_ok=True)

    flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS), SCOPES)
    creds = flow.run_local_server(
        port=0,
        prompt="consent",
        authorization_prompt_message="נפתח דפדפן לאישור הגישה ל-Google Drive...",
        success_message="החיבור הושלם. אפשר לסגור את הלשונית ולחזור לאפליקציה.",
    )
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    os.chmod(TOKEN, 0o600)
    return creds


def create_doc(docx_bytes: bytes, name: str,
               folder_id: Optional[str] = None) -> Dict[str, str]:
    """Upload and convert. Returns ``{"id", "url", "name"}``."""
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaInMemoryUpload

    creds = _credentials()
    drive = build("drive", "v3", credentials=creds, cache_discovery=False)

    metadata: Dict[str, Any] = {"name": name, "mimeType": GDOC_MIME}
    if folder_id:
        metadata["parents"] = [folder_id]

    created = drive.files().create(
        body=metadata,
        media_body=MediaInMemoryUpload(docx_bytes, mimetype=DOCX_MIME, resumable=False),
        fields="id,name,webViewLink",
        supportsAllDrives=True,
    ).execute()

    return {
        "id": created["id"],
        "name": created.get("name", name),
        "url": created.get("webViewLink")
        or ("https://docs.google.com/document/d/%s/edit" % created["id"]),
    }


def disconnect() -> bool:
    """Forget the cached grant. The next export asks for authorisation again."""
    if TOKEN.exists():
        TOKEN.unlink()
        return True
    return False
