# -*- coding: utf-8 -*-
"""Start the local app and open the browser.

Saved as .pyw so Windows launches it without a console window — the desktop
shortcut points here. Kill it from the tray icon of the Python process, or just
close the browser tab and let it idle; it holds no state.

    python run.pyw [--port 8931] [--console]
"""

import argparse
import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

LOG = Path(os.path.expanduser("~")) / ".courtreq" / "app.log"

MISSING_LIBRARIES = """חסרות ספריות. הרץ בתיקיית הפרויקט:

    pip install -r requirements.txt

%s"""


def _attach_streams():
    """pythonw.exe gives the process no stdout or stderr.

    Anything that writes to them — uvicorn's logger, a traceback — then raises
    and the app dies silently on double-click. Point both at a log file so
    failures leave a trace.
    """
    if sys.stdout is not None and sys.stderr is not None:
        return
    LOG.parent.mkdir(parents=True, exist_ok=True)
    stream = open(LOG, "a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


DEFAULT_PORT = 8931


def port_is_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        return probe.connect_ex(("127.0.0.1", port)) != 0


def courtreq_on(port):
    """True only if *this* app answers there.

    A plain "is the port open" check is not enough: 8787, the obvious choice,
    is workerd's default, and treating any listener as our own made the
    launcher open a browser at someone else's server and exit.
    """
    import json
    import urllib.request

    try:
        with urllib.request.urlopen(
            "http://127.0.0.1:%d/health" % port, timeout=1.5
        ) as response:
            return json.load(response).get("status") == "ok"
    except Exception:
        return False


def choose_port(preferred):
    """The preferred port, or the next free one if something else holds it."""
    if port_is_free(preferred):
        return preferred, False
    if courtreq_on(preferred):
        return preferred, True          # our own instance — just focus it
    for offset in range(1, 20):
        candidate = preferred + offset
        if port_is_free(candidate):
            return candidate, False
    raise SystemExit("no free port near %d" % preferred)


def main():
    _attach_streams()
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--console", action="store_true",
                        help="keep uvicorn's log visible")
    args = parser.parse_args()

    port, running = choose_port(args.port)
    url = "http://127.0.0.1:%d/app/" % port

    if running:
        # a second double-click should focus the open app, not fail to bind
        webbrowser.open(url)
        return 0

    try:
        import uvicorn
        from courtreq.api import app
    except ImportError as exc:
        _fatal(MISSING_LIBRARIES % exc)
        return 2

    threading.Thread(
        target=lambda: (time.sleep(1.2), webbrowser.open(url)),
        daemon=True,
    ).start()

    uvicorn.run(app, host="127.0.0.1", port=port,
                log_level="info" if args.console else "warning")
    return 0


def _fatal(message):
    try:
        import tkinter
        from tkinter import messagebox

        root = tkinter.Tk()
        root.withdraw()
        messagebox.showerror("courtreq", message)
        root.destroy()
    except Exception:
        print(message, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
