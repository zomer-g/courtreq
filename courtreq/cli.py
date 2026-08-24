# -*- coding: utf-8 -*-
"""Command line interface.

    python -m courtreq render  case.json [-o out.docx]
    python -m courtreq preview case.json [--body]
    python -m courtreq gdocs   case.json [-o batch.json]
    python -m courtreq check   case.json
    python -m courtreq types   [request_type]
    python -m courtreq schema
    python -m courtreq template [-o templates/]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import compose, load
from .lexicon import HEARING_KINDS
from .models import (
    CLIENT_ROLES,
    CONSENT_STATUSES,
    REASON_CATEGORIES,
    REQUEST_TYPES,
    Spec,
    SpecError,
    validate,
)
from .recipes import blocks_for

ROOT = Path(__file__).resolve().parent.parent


def _read(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _load_or_exit(path: str) -> Spec:
    try:
        return load(_read(path))
    except SpecError as exc:
        print("הקלט אינו תקין:", file=sys.stderr)
        for err in exc.errors:
            print("  - " + err, file=sys.stderr)
        raise SystemExit(2)


def _warn(spec: Spec) -> None:
    _, warnings = validate(spec)
    for w in warnings:
        print("אזהרה: " + w, file=sys.stderr)


# ---------------------------------------------------------------------------


def cmd_render(args) -> int:
    from .render_docx import render_bytes

    spec = _load_or_exit(args.spec)
    _warn(spec)
    plan = compose(spec)

    target = Path(args.output) if args.output else Path(plan.filename)
    if target.is_dir():
        target = target / plan.filename
    target.write_bytes(render_bytes(plan))
    print(target)
    return 0


def cmd_preview(args) -> int:
    from .render_text import render

    spec = _load_or_exit(args.spec)
    _warn(spec)
    sys.stdout.write(render(compose(spec), body_only=args.body))
    return 0


def cmd_gdocs(args) -> int:
    from .render_gdocs import render_batch_update

    spec = _load_or_exit(args.spec)
    _warn(spec)
    payload = render_batch_update(compose(spec))
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
        print(args.output)
    else:
        sys.stdout.write(text + "\n")
    return 0


def cmd_check(args) -> int:
    spec = Spec.from_dict(_read(args.spec))
    errors, warnings = validate(spec)
    for err in errors:
        print("שגיאה: " + err)
    for w in warnings:
        print("אזהרה: " + w)
    if not errors and not warnings:
        print("תקין.")
    return 1 if errors else 0


def cmd_types(args) -> int:
    if args.request_type:
        if args.request_type not in REQUEST_TYPES:
            print("סוג לא מוכר: " + args.request_type, file=sys.stderr)
            return 2
        print(args.request_type)
        print("  סדר הפסקאות: " + " -> ".join(blocks_for(args.request_type)))
        return 0

    print("סוגי בקשות:")
    for name in REQUEST_TYPES:
        print("  %-22s %s" % (name, " -> ".join(blocks_for(name))))
    print("\nקטגוריות נימוק:  " + ", ".join(REASON_CATEGORIES))
    print("עמדת הצד שכנגד:  " + ", ".join(CONSENT_STATUSES))
    print("תפקיד הלקוח:     " + ", ".join(CLIENT_ROLES))
    print("סוגי דיון:       " + ", ".join(HEARING_KINDS))
    return 0


def cmd_schema(args) -> int:
    path = ROOT / "schema" / "request.schema.json"
    if not path.exists():
        print("schema/request.schema.json חסר", file=sys.stderr)
        return 2
    sys.stdout.write(path.read_text(encoding="utf-8"))
    return 0


def cmd_template(args) -> int:
    from .templates import write_templates

    out = Path(args.output) if args.output else ROOT / "templates"
    for written in write_templates(out):
        print(written)
    return 0


# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="courtreq",
        description="יצירת בקשות לבית משפט ממבנה נתונים אחיד",
    )
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("render", help="ייצוא ל-Word")
    p.add_argument("spec")
    p.add_argument("-o", "--output", help="קובץ או תיקיית יעד")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("preview", help="תצוגת טקסט לפני ייצוא")
    p.add_argument("spec")
    p.add_argument("--body", action="store_true", help="גוף הבקשה בלבד")
    p.set_defaults(func=cmd_preview)

    p = sub.add_parser("gdocs", help="payload ל-Google Docs batchUpdate")
    p.add_argument("spec")
    p.add_argument("-o", "--output")
    p.set_defaults(func=cmd_gdocs)

    p = sub.add_parser("check", help="סאמיציה בלבד")
    p.add_argument("spec")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("types", help="סוגי הבקשות והשדות")
    p.add_argument("request_type", nargs="?")
    p.set_defaults(func=cmd_types)

    p = sub.add_parser("schema", help="הדפסת ה-JSON Schema")
    p.set_defaults(func=cmd_schema)

    p = sub.add_parser("template", help="יצירת קבצי התבנית ל-Word ול-Google Docs")
    p.add_argument("-o", "--output")
    p.set_defaults(func=cmd_template)

    return ap


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
