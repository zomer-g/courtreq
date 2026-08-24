#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Copy a prepared .lnk onto the real desktop.

    python tools/install_shortcut.py <staged.lnk> [name.lnk]

Exists because Windows PowerShell 5.1 talks to WScript.Shell through ANSI: it
cannot save a shortcut into a desktop whose path contains Hebrew, and this
desktop is OneDrive-redirected to ``…\\OneDrive\\שולחן העבודה``. So the .lnk is
built in an ASCII path and moved here, where the file APIs are wide-character.

``%USERPROFILE%\\Desktop`` is *not* a safe answer — it often still exists after
redirection while no longer being the desktop the user sees. The registry value
is the authority.
"""

import os
import shutil
import sys
import winreg
from pathlib import Path

DEFAULT_NAME = "בקשות לבית משפט.lnk"


def desktop_path() -> Path:
    """The desktop Explorer actually shows, redirection included."""
    key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
            raw, kind = winreg.QueryValueEx(handle, "Desktop")
        if kind == winreg.REG_EXPAND_SZ:
            raw = os.path.expandvars(raw)
        candidate = Path(raw)
        if candidate.is_dir():
            return candidate
    except OSError:
        pass

    fallback = Path(os.path.expanduser("~")) / "Desktop"
    if fallback.is_dir():
        return fallback
    raise SystemExit("לא נמצאה תיקיית שולחן העבודה")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if not 2 <= len(sys.argv) <= 3:
        print(__doc__, file=sys.stderr)
        return 2

    staged = Path(sys.argv[1])
    if not staged.is_file():
        print("לא נמצא קובץ הקיצור: %s" % staged, file=sys.stderr)
        return 2

    target = desktop_path() / (sys.argv[2] if len(sys.argv) == 3 else DEFAULT_NAME)
    shutil.copy2(staged, target)
    print(target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
