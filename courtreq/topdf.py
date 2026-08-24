# -*- coding: utf-8 -*-
"""Convert a generated .docx to PDF.

There is no pure-Python PDF path on this machine (no win32com, docx2pdf or
LibreOffice), but Word itself is installed — the same Word that opens the
filings. So the conversion drives Word through a short PowerShell COM script:
open the .docx, SaveAs PDF (wdFormatPDF = 17), quit. The PDF is therefore the
exact print of the document, not a second rendering.

It is best-effort: if Word is missing or busy, :class:`PdfError` carries a plain
Hebrew message for the UI, and the .docx download is always available anyway.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

# param() must be the first statement in a PowerShell script.
_PS_SCRIPT = """param([string]$src, [string]$dst)
$ErrorActionPreference = "Stop"
$word = $null
try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $doc = $word.Documents.Open($src, $false, $true)
    $doc.SaveAs([ref]$dst, [ref]17)
    $doc.Close($false)
} finally {
    if ($word) { $word.Quit() }
}
"""


class PdfError(RuntimeError):
    """Raised with a Hebrew, user-facing message when the conversion fails."""


def to_pdf(docx_bytes: bytes, timeout: int = 120) -> bytes:
    """Return the PDF rendering of ``docx_bytes``. Requires Word on the machine."""
    work = Path(tempfile.mkdtemp(prefix="courtreq-pdf-"))
    src = work / "document.docx"
    dst = work / "document.pdf"
    script = work / "convert.ps1"
    try:
        src.write_bytes(docx_bytes)
        # BOM so Windows PowerShell reads it as UTF-8 (the script is ASCII, but
        # this keeps it safe if the block ever gains Hebrew)
        script.write_text(_PS_SCRIPT, encoding="utf-8-sig")

        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive",
                 "-ExecutionPolicy", "Bypass", "-File", str(script),
                 "-src", str(src), "-dst", str(dst)],
                capture_output=True, text=True, timeout=timeout,
            )
        except FileNotFoundError:
            raise PdfError("להמרת PDF נדרש Windows עם Word מותקן.")
        except subprocess.TimeoutExpired:
            raise PdfError("המרת ה-PDF ארכה זמן רב מדי. נסה שוב, או הורד כ-Word.")

        if not dst.exists():
            detail = (proc.stderr or "").strip().splitlines()
            hint = detail[-1] if detail else "ההמרה נכשלה"
            raise PdfError("לא ניתן ליצור PDF (ודא ש-Word מותקן). פרטים: " + hint)

        return dst.read_bytes()
    finally:
        for path in (src, dst, script):
            try:
                path.unlink()
            except OSError:
                pass
        try:
            work.rmdir()
        except OSError:
            pass
