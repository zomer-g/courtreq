#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Generate schema/request.schema.json from the model vocabularies.

Generated rather than hand-written so the enums can never drift from
``courtreq.models``. Re-run after adding a request type or reason category:

    python tools/make_schema.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from courtreq.lexicon import HEARING_KINDS  # noqa: E402
from courtreq.models import (  # noqa: E402
    CLIENT_ROLES,
    CONSENT_STATUSES,
    GENDERS,
    REASON_CATEGORIES,
    REQUEST_TYPES,
)


def s(desc, **kw):
    out = {"type": ["string", "null"], "description": desc}
    out.update(kw)
    return out


SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://github.com/zomer/courtreq/schema/request.schema.json",
    "title": "courtreq filing request",
    "description": "מבנה הנתונים האחיד ליצירת בקשה לבית משפט",
    "type": "object",
    "required": ["case", "request"],
    "additionalProperties": True,
    "properties": {
        "_source": s("הערה חופשית — מאיזה מסמך שוחזרה הדוגמה"),
        "case": {
            "type": "object",
            "description": "פרטי התיק — קבועים, נשמרים פעם אחת לכל לקוח",
            "required": ["court", "docket", "client", "counsel"],
            "properties": {
                "court": {
                    "type": "object",
                    "required": ["name"],
                    "properties": {
                        "name": s('שם בית המשפט, למשל "בבית המשפט השלום"', type="string"),
                        "city_line": s('שורת העיר, למשל "ברמלה/ראשון לציון"'),
                        "judge": s("שם השופט/ת, אם ידוע"),
                    },
                },
                "docket": {
                    "type": "object",
                    "required": ["type", "number"],
                    "properties": {
                        "type": s('סוג התיק: ת"פ / ג"פ / ה"ת / ת"א', type="string"),
                        "number": s("מספר התיק", type="string"),
                    },
                },
                "client": {
                    "type": "object",
                    "required": ["name"],
                    "properties": {
                        "name": s("שם הלקוח", type="string"),
                        "gender": {
                            "enum": list(GENDERS),
                            "default": "m",
                            "description": "מגדר — קובע את כל ההטיות בגוף הבקשה",
                        },
                        "role": {
                            "enum": list(CLIENT_ROLES),
                            "default": "applicant",
                            "description": "תפקיד הלקוח בתיק",
                        },
                        "id_number": s('ת"ז'),
                        "defendant_index": s('סימון בכתב האישום, למשל "נאשם 2"'),
                    },
                },
                "counsel": {
                    "type": "object",
                    "required": ["name"],
                    "properties": {
                        "name": s("שם עורך הדין החתום", type="string"),
                        "gender": {
                            "enum": list(GENDERS),
                            "default": "f",
                            "description": 'מגדר עורך הדין — מטה את ההתייחסויות ל"החמ"',
                        },
                        "license": s("מספר רישיון (מ.ר.)"),
                        "address": s("כתובת המשרד"),
                        "phone": s("טלפון"),
                        "fax": s("פקס"),
                        "email": s('דוא"ל'),
                    },
                },
                "opponent": {
                    "type": "object",
                    "properties": {
                        "label": s('תווית הצד שכנגד, ברירת מחדל "המשיבה"'),
                        "name": s('שם הצד שכנגד, ברירת מחדל "מדינת ישראל"'),
                        "counsel": s('ב"כ הצד שכנגד'),
                        "counsel_gender": {"enum": ["m", "f"], "default": "m"},
                    },
                },
                "co_parties": {
                    "type": "array",
                    "description": "נאשמים נוספים בתיק",
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": s('למשל "נאשמת 2"', type="string"),
                            "name": s("שם"),
                            "counsel": s('ב"כ'),
                            "counsel_gender": {"enum": ["m", "f"], "default": "m"},
                        },
                    },
                },
            },
        },
        "request": {
            "type": "object",
            "description": "השדות הייחודיים לבקשה הספציפית",
            "required": ["type"],
            "properties": {
                "type": {
                    "enum": list(REQUEST_TYPES),
                    "description": "סוג הבקשה — קובע את הכותרת, הפתיחה וסדר הפסקאות",
                },
                "modifiers": {
                    "type": "object",
                    "description": "משנים את הכותרת ואת פסקת הפתיחה בלבד",
                    "properties": {
                        "urgent": {"type": "boolean", "default": False,
                                   "description": 'מוסיף "דחופה" לכותרת'},
                        "agreed": {"type": "boolean", "default": False,
                                   "description": 'מוסיף "בהסכמה" לכותרת'},
                        "amended": {"type": "boolean", "default": False,
                                    "description": 'מוסיף "מתוקנת" לכותרת'},
                        "plural": {"type": "boolean", "default": False,
                                   "description": "דחיית דיונים ברבים"},
                    },
                },
                "title_override": s("כותרת מלאה במקום זו הנגזרת אוטומטית"),
                "opening_override": s("פסקת פתיחה מלאה במקום זו הנגזרת אוטומטית"),
                "hearing": {
                    "type": "object",
                    "properties": {
                        "date": s("מועד הדיון הקבוע"),
                        "time": s("שעת הדיון הקבוע"),
                        "kind": s("סוג הדיון", examples=list(HEARING_KINDS)),
                        "new_time": s("השעה המבוקשת — ל-change_hearing_time"),
                    },
                },
                "prior_decision": {
                    "type": "object",
                    "description": 'החלטה קודמת שהבקשה באה בהמשך לה ("בהמשך להחלטת...")',
                    "properties": {
                        "date": s("תאריך ההחלטה"),
                        "summary": s("תמצית ההחלטה"),
                    },
                },
                "background": {
                    "type": "array",
                    "description": "רקע עובדתי כרונולוגי — כל פריט הופך לסעיף ממוספר",
                    "items": {
                        "oneOf": [
                            {"type": "string"},
                            {
                                "type": "object",
                                "properties": {
                                    "date": s('תאריך — נכתב כ"ביום X"'),
                                    "text": s("תוכן הפסקה"),
                                    "ref": {
                                        "enum": ["hearing"],
                                        "description": "מרחיב למשפט התקן על קביעת הדיון, "
                                                       "במקומו בכרונולוגיה",
                                    },
                                },
                            },
                        ]
                    },
                },
                "reason": {
                    "type": "object",
                    "properties": {
                        "category": {
                            "enum": list(REASON_CATEGORIES),
                            "default": "custom",
                            "description": "קטגוריית הנימוק — קובעת את נוסח ברירת המחדל",
                        },
                        "details": s("נוסח הנימוק. גובר על נוסח ברירת המחדל של הקטגוריה"),
                        "attachment": s('אסמכתא — תיווסף בסוגריים כ"מצ"ב X"'),
                        "clashing_cases": {
                            "type": "array",
                            "description": "דיונים מקבילים — ל-counsel_clash",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "court": s("בית המשפט"),
                                    "docket": s("מספר התיק"),
                                    "parties": s("שמות הצדדים"),
                                    "kind": s("סוג הדיון"),
                                    "time": s("שעה"),
                                },
                            },
                        },
                    },
                },
                "consent": {
                    "type": "object",
                    "description": "עמדת הצד שכנגד",
                    "properties": {
                        "status": {"enum": list(CONSENT_STATUSES), "default": "none"},
                        "counsel_name": s('שם ב"כ הצד שכנגד'),
                        "counsel_gender": {"enum": ["m", "f"], "default": "m"},
                        "party_label": s("תווית הצד, אם שונה מברירת המחדל"),
                        "quote": s("ציטוט מדויק של עמדת הצד שכנגד"),
                    },
                },
                "co_counsel_consents": {
                    "type": "array",
                    "description": "עמדות בכ של נאשמים נוספים",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": s("שם עורך הדין", type="string"),
                            "gender": {"enum": ["m", "f"], "default": "m"},
                            "role": s('תפקידו, למשל \'ב"כ הנאשמת 2\''),
                            "status": {"enum": list(CONSENT_STATUSES), "default": "agreed"},
                        },
                    },
                },
                "proposed_dates": {
                    "type": "array",
                    "description": "מועדים חלופיים מוצעים",
                    "items": {
                        "oneOf": [
                            {"type": "string"},
                            {
                                "type": "object",
                                "required": ["date"],
                                "properties": {
                                    "date": {"type": "string"},
                                    "from_time": s('"החל משעה X"'),
                                    "at_time": s('"בשעה X"'),
                                    "note": s("הערה בסוגריים"),
                                },
                            },
                        ]
                    },
                },
                "postponement_length": s('אורך הדחייה המבוקשת, למשל "כחודש ימים"'),
                "coordinated_with_all_counsel": {
                    "type": "boolean",
                    "default": False,
                    "description": "מוסיף משפט שהמועדים תואמו עם כלל הסניגורים",
                },
                "relief": s("הסעד המבוקש — ל-procedural_order ו-free_form"),
                "subject": s("נושא הבקשה: מטרת הארכה / הגורם המזמן / מה להעלות לנט המשפט"),
                "deadline": s("עד לאיזה תאריך מבוקשת הארכה"),
                "duration": s('אורך הארכה, למשל "יום אחד בלבד"'),
                "retroactive": {"type": "boolean", "default": False,
                                "description": "ארכה בדיעבד"},
                "extra_paragraphs": {
                    "type": "array",
                    "description": "פסקאות חופשיות — נוספות לפני הפסקה המבצעת",
                    "items": {"type": "string"},
                },
                "attachments": {
                    "type": "array",
                    "description": 'נספחים — נכתבים בשורת "מצ"ב" נפרדת',
                    "items": {"type": "string"},
                },
                "filing_date": s("תאריך ההגשה — קובע את חותמת התאריך בשם הקובץ"),
            },
        },
        "render": {
            "type": "object",
            "properties": {
                "layout": {"enum": ["A"], "default": "A",
                           "description": "פריסת הכותרת. כרגע קיימת פריסה A בלבד"},
                "numbered_dates": {"type": "boolean", "default": True,
                                   "description": "האם המועדים המוצעים ממוספרים"},
                "bold_opening": {"type": "boolean", "default": True,
                                 "description": "האם פסקת הפתיחה מודגשת"},
            },
        },
    },
}


def main():
    out = ROOT / "schema"
    out.mkdir(exist_ok=True)
    path = out / "request.schema.json"
    path.write_text(
        json.dumps(SCHEMA, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("wrote", path)


if __name__ == "__main__":
    main()
