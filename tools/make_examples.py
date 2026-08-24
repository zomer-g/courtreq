#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Write examples/*.json — one per request type, each reproducing a real filing.

Run from the project root:

    python tools/make_examples.py

Keeping these in a generator rather than twelve hand-edited JSON files means the
shared ``case`` blocks stay identical across examples, which is the point the
examples are meant to demonstrate.
"""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "examples"

OFFICE = {
    "name": "טליה גרידיש",
    "gender": "f",
    "license": "27517",
    "address": "מרח' דרך מאיר וייסגל 2, פארק המדע רחובות",
    "phone": "052-3307111",
    "fax": "0773179346",
}

STATE = {"label": "המשיבה", "name": "מדינת ישראל"}


def case(court, city, dtype, number, client, gender, **kw):
    block = {
        "court": {"name": court, "city_line": city},
        "docket": {"type": dtype, "number": number},
        "client": {"name": client, "gender": gender, "role": "applicant"},
        "counsel": dict(OFFICE),
        "opponent": dict(STATE),
    }
    if kw.get("judge"):
        block["court"]["judge"] = kw["judge"]
    if kw.get("opponent_counsel"):
        block["opponent"]["counsel"] = kw["opponent_counsel"]
    if kw.get("defendant_index"):
        block["client"]["defendant_index"] = kw["defendant_index"]
    if kw.get("co_parties"):
        block["co_parties"] = kw["co_parties"]
    return block


def dafna(number="11111-01-25", dtype='ת"פ', **kw):
    return case("בבית המשפט השלום", "ברמלה/ראשון לציון", dtype, number,
                "מרים לוי", "f", **kw)


def yaniv(number="33333-03-22", dtype='ת"פ', **kw):
    kw.setdefault("judge", "א. לביא")
    kw.setdefault("opponent_counsel", "רבקה אבן")
    return case("בבית המשפט השלום", "בפתח תקווה", dtype, number,
                "דוד כהן", "m", **kw)


def walid(number="22222-02-20", dtype='ת"פ', **kw):
    kw.setdefault("judge", "נ. אלמן")
    kw.setdefault("opponent_counsel", "משה סגל")
    kw.setdefault("defendant_index", "נאשם 2")
    return case("בבית המשפט השלום", "בבאר שבע", dtype, number,
                "סאמי חורי", "m", **kw)


def orl(number="55555-05-21", dtype='ת"פ', **kw):
    return case("בבית המשפט השלום", "בתל אביב – יפו", dtype, number,
                "יוסי אברהם", "m", **kw)


EXAMPLES = {}

# ---------------------------------------------------------------- postponement
EXAMPLES["postpone_agreed"] = {
    "_source": "דוד כהן / 33333-03-22 בקשה בהסכמה לדחיית דיון 19102025.docx",
    "case": yaniv(),
    "request": {
        "type": "postpone_hearing",
        "filing_date": "19.10.2025",
        "modifiers": {"urgent": True, "agreed": True},
        "hearing": {"date": "20.10.2025", "kind": "טיעונים לעונש"},
        "reason": {"category": "community_court"},
        "consent": {"status": "agreed", "counsel_name": "אבי בר"},
        "proposed_dates": [
            {"date": "1.12.2025", "from_time": "11:30"},
            {"date": "8.12.2025", "from_time": "11:30"},
            {"date": "24.12.2025", "from_time": "11:30"},
        ],
    },
}

EXAMPLES["postpone_probation_report"] = {
    "_source": "דוד כהן / 44444-04-24 בקשה לדחיית דיון 06032025.docx",
    "case": yaniv(number="44444-04-24", dtype='ג"פ', judge=None),
    "request": {
        "type": "postpone_hearing",
        "filing_date": "6.3.2025",
        "modifiers": {"urgent": True},
        "title_override": "בקשה דחופה לדחיית דיון – בהתאם לתסקיר שירות מבחן",
        "hearing": {"date": "10.3.2025", "time": "12:30", "kind": "טיעונים לעונש"},
        "background": [{"ref": "hearing"}],
        "reason": {
            "category": "probation_report",
            "details": "אתמול, 5.3.2025, הוגש תסקיר שירות מבחן. המלצת שירות המבחן היא על "
                       "דחיית הדיון בארבעה חודשים נוספים, לצורך בדיקה מעמיקה של היתכנות "
                       "העברת המבקש לבית המשפט הקהילתי בכפר סבא",
        },
        "postponement_length": "ארבעה חודשים",
        "extra_paragraphs": [
            "נוכח הנסיבות הייחודיות, אשר פורטו בהרחבה בתסקיר שירות המבחן, סבור המבקש כי "
            "נכון לקבל המלצת שירות מבחן זו, ולדחות את מועד הדיון. במהלך זמן זה, תבוא הח\"מ "
            "בדברים עם המשיבה, ובמקביל ניתן יהיה לקבל החלטה מושכלת יותר בדבר העברת המבקש "
            "לבית המשפט הקהילתי.",
        ],
    },
}

EXAMPLES["postpone_counsel_abroad"] = {
    "_source": "מרים לוי / בקשה לדחות דיון 11111-01-25 29032026.docx",
    "case": dafna(co_parties=[
        {"label": "נאשמת 1", "counsel": "ניר אלון"},
        {"label": "נאשמת 2", "counsel": "חיים גל"},
        {"label": "נאשמת 4", "counsel": "יצחק שרון"},
    ]),
    "request": {
        "type": "postpone_hearing",
        "filing_date": "29.3.2026",
        "title_override": "תיאום מועד בהמשך לבקשה לדחיית דיון בתיאום כלל הסניגורים",
        "hearing": {"date": "30.4.2026", "time": "12:00"},
        "prior_decision": {"date": "24.3.2026", "summary": "דחיית הדיון ליום 30.4.2026"},
        "background": [
            {"date": "24.3.2026",
             "text": "הורה בית המשפט כי לנוכח מצב החירום, הדיון בעניינן של כלל הנאשמות "
                     "נדחה ליום 30.4.2026 בשעה 12:00"},
        ],
        "reason": {"category": "counsel_abroad"},
        "extra_paragraphs": [
            "כמו כן, לעו\"ד חיים גל, ב\"כ הנאשמת 2, נקבעו זה מכבר שני דיונים במועד זה "
            "(תיק מספר 77777-07-25 הקבוע בפני כב' בית המשפט ברמלה ותיק מספר "
            "88888-08-25 הקבוע לשעה 13:00 לטיעונים לעונש בפני כב' בית המשפט בפתח תקווה).",
            "עוד לציין כי עו\"ד ניר אלון, ב\"כ נאשמת 1, מחתן את בנו ביום זה, ועל כן גם "
            "עבורו קיים קושי להתייצב במועד שנקבע.",
        ],
        "co_counsel_consents": [
            {"name": "חיים גל", "role": 'ב"כ הנאשמת 2', "status": "coordinated"},
        ],
        "coordinated_with_all_counsel": True,
        "proposed_dates": [{"date": "17.6.2026"}, {"date": "22.6.2026"}],
    },
}

EXAMPLES["postpone_medical_amended"] = {
    "_source": "מרים לוי / בקשה לדחות דיון גישור 66666-06-26 06072026.docx",
    "case": dafna(number="66666-06-26", dtype='ג"פ'),
    "request": {
        "type": "postpone_hearing",
        "filing_date": "6.7.2026",
        "modifiers": {"amended": True},
        "hearing": {"date": "7.7.2026", "kind": "גישור"},
        "background": [
            {"date": "23.3.2025", "text": "הוגש כתב האישום בתיק שבנדון"},
            {"ref": "hearing"},
        ],
        "reason": {
            "category": "medical",
            "details": "ברקע, סובלת המבקשת מבעיות לבביות, והופנתה זה מכבר מספר פעמים "
                       "לבירורים קרדיולוגיים. בימים אלה חלה החמרה, והמבקשת סובלת מלחצים "
                       "בחזה ונימולים ביד ימין. בעקבות זאת, פנתה לרופא המטפל, וזה הפנה "
                       "למוקד חירום לצורך השלמת צילום חזה, טרופונין וא.ק.ג. נכון לרגעים "
                       "אלה, מצויה המבקשת במוקד רפואה דחופה",
            "attachment": "אישור מיום 6.7.2026",
        },
        "consent": {"status": "discretion", "counsel_name": "סמי נסים"},
        "co_counsel_consents": [
            {"name": "חיים גל", "role": 'ב"כ הנאשמת הנוספת', "status": "agreed"},
        ],
    },
}

# --------------------------------------------------------------- cancellation
EXAMPLES["cancel_community_court"] = {
    "_source": "יוסי אברהם / בקשה לביטול דיון 55555-05-21 08102024.docx",
    "case": orl(),
    "request": {
        "type": "cancel_hearing",
        "filing_date": "8.10.2024",
        "modifiers": {"agreed": True},
        "title_override": "בקשה בהסכמה לדחיית הדיון הקבוע בשל העברת התיק לבית המשפט הקהילתי",
        "hearing": {"date": "9.10.2024"},
        "background": [
            {"text": "בתיק הנוכחי נדחו הדיונים מעת לעת, לצורך השלמת בדיקת התאמת המבקש "
                     "לבית המשפט הקהילתי בתיק זה ובתיקים נוספים"},
            {"text": "בשיחת עדכון מיום 8.10.2024 עם עו\"ד אדוה ויצמן, המייצגת את המבקש "
                     "בפני בית המשפט הקהילתי, עלה כי ביום 15.10.2024 עתיד להתקיים הדיון "
                     "הקרוב בתיק בפני בית המשפט הקהילתי, ובמסגרת דיון זה צפוי לידון גם "
                     "עניינו של התיק שבפנינו"},
        ],
        "reason": {"category": "community_court",
                   "details": "בשל הצורך להשלים את בירור הפרטים בהליך הקהילתי, ובכלל זה "
                              "חוות דעת של גורמי הרווחה והגורמים המקצועיים"},
        "consent": {"status": "agreed", "counsel_name": None,
                    "quote": "הסכמה לדחייה של שבוע לאחר הדיון כאמור בבית המשפט הקהילתי"},
        "proposed_dates": [
            {"date": "4.12.2024"}, {"date": "11.12.2024"},
            {"date": "18.12.2024"}, {"date": "25.12.2024"},
        ],
    },
}

# ------------------------------------------------------------- time and scope
EXAMPLES["change_hearing_time"] = {
    "_source": "מרים לוי / בקשה לשינוי שעת דיון 11111-01-25 26062026.docx",
    "case": dafna(),
    "request": {
        "type": "change_hearing_time",
        "filing_date": "26.6.2026",
        "modifiers": {"agreed": True},
        "hearing": {"date": "28.6.2026", "time": "8:30", "new_time": "10:00"},
        "background": [{"ref": "hearing"}],
        "reason": {"category": "counsel_personal"},
        "consent": {"status": "agreed"},
    },
}

EXAMPLES["obviate_hearing"] = {
    "_source": "מרים לוי / בקשה לייתור הדיון 11111-01-25 27032025.docx",
    "case": dafna(),
    "request": {
        "type": "obviate_hearing",
        "filing_date": "27.3.2025",
        "hearing": {"date": "30.3.2025"},
        "background": [
            {"date": "23.3.2025", "text": "הוגש כתב האישום בתיק שבנדון"},
            {"text": "יחד עם כתב האישום הוגשה בקשה לקביעת תנאי שחרור בערובה לפי סעיפים "
                     "21 ו-48 לחסד\"פ"},
            {"text": "בשים לב לכך שהתנאים שנקבעו קודם לכן פקעו זה מכבר, ביקשה המאשימה "
                     "להורות על איסור עבודה מסוג זה, קרי עבודה הכרוכה בהשגחה וטיפול בקטינים"},
            {"ref": "hearing"},
        ],
        "reason": {
            "category": "custom",
            "details": "מבלי להביע עמדה לגוף הראיות וטענות המאשימה, הרי שהמבקשת ממילא "
                       "חדלה מכל עבודה הכרוכה בהשגחה וטיפול בקטינים, ולפיכך מסכימה "
                       "להגבלות אלה שביקשה המאשימה, ללא כל צורך בדיון",
        },
        "extra_paragraphs": [
            "יצוין כי ביום 30.3.2025 בשעה 10:00 נקבע תור למרפאה אונקולוגית עבור יוסף "
            "לוי, בן זוגה של המבקשת, אותו היא סועדת בימים אלה.",
        ],
    },
}

EXAMPLES["propose_date"] = {
    "_source": "מרים לוי / מועד מוצע 66666-06-26 07072026.docx",
    "case": dafna(number="66666-06-26", dtype='ג"פ'),
    "request": {
        "type": "propose_date",
        "filing_date": "7.7.2026",
        "hearing": {"kind": "גישור"},
        "prior_decision": {"summary": "דחיית דיון הגישור"},
        "coordinated_with_all_counsel": True,
        "consent": {"status": "coordinated", "counsel_name": None},
        "co_counsel_consents": [{"name": "חיים גל", "role": 'ב"כ נאשמת 2',
                                 "status": "coordinated"}],
        "proposed_dates": [{"date": "9.9.2026", "from_time": "12:00"}],
    },
}

# --------------------------------------------------------------- procedural
EXAMPLES["re_summon"] = {
    "_source": "דוד כהן / 33333-03-22 בקשה לזימון מחדש 06052026.docx",
    "case": yaniv(),
    "request": {
        "type": "re_summon",
        "filing_date": "6.5.2026",
        "title_override": "בקשה לזימון מחדש לבדיקת התאמה אצל הממונה על עבודות השירות",
        "subject": "ממונה על עבודות השירות",
        "background": [
            {"text": "הממונה על עבודות השירות זימן את המבקש ליום 29.4.2026"},
            {"text": "בצר למבקש, ובשל טעות בתום לב, לא התייצב במועד שנקבע"},
            {"text": "מיד לאחר שהבין זאת פנה למפקח וביקש לבחון אפשרות לזמנו מחדש. לצערו, "
                     "נמסר לו כי לא ניתן לזמנו מחדש אלא בהוראת בית המשפט"},
        ],
        "reason": {"category": "custom"},
    },
}

EXAMPLES["extension_of_time"] = {
    "_source": "סאמי חורי / בקשה לארכה לתגובה להתנגדות לתיקון כתב האישום "
               "22222-02-20 10092024.docx",
    "case": walid(),
    "request": {
        "type": "extension_of_time",
        "filing_date": "10.9.2024",
        "retroactive": True,
        "duration": "יום אחד בלבד",
        "deadline": "10.9.2024",
        "subject": "לתגובה לבקשה לתיקון כתב אישום",
        "title_override": "בקשה לארכה בדיעבד ותגובה לבקשה לתיקון כתב אישום",
        "background": [
            {"date": "27.8.2024",
             "text": "בעיצומו של שלב ההוכחות בתיק שבנדון, הגישה המאשימה בקשה לתיקון כתב "
                     "אישום בדרך של צירוף עד תביעה, מר סאלם אבו קרניאת"},
            {"text": "באותו היום הורה בית המשפט על הגשת תגובות לבקשה עד ליום 9.9.2024"},
        ],
        "reason": {"category": "custom", "details": ""},
        "extra_paragraphs": [
            "הנאשם מתנגד לתיקון כתב האישום, היות והסכמתו להגשת הראיות התבססה על ההנחה "
            "כי מר סאלם אינו עד תביעה בתיק.",
            "ראוי לציין כי אנו בשלב סופי של פרשת התביעה, נקודת זמן שאין זה סביר לבקש "
            "ולתקן את כתב האישום, בוודאי בסוגיות מהותיות של הוספת עדי תביעה.",
        ],
    },
}

EXAMPLES["upload_protocol"] = {
    "_source": "סאמי חורי / בקשה להעלאת פרוטוקול ומוצגים לנט המשפט 22222-02-20 07122023.docx",
    "case": walid(),
    "request": {
        "type": "upload_protocol",
        "filing_date": "7.12.2023",
        "title_override": "בקשה להעלות מוצגים לנט המשפט",
        "subject": "המוצגים אשר ממתינים לסריקה מיום 7.11.2023",
        "background": [
            {"date": "7.11.2023",
             "text": "התנהל דיון הוכחות בתיק שבנדון, במסגרתו הועלו לנט המשפט מספר רב של "
                     "מוצגים, אלא שאלה אינם זמינים ומצויים בסטטוס מסמך \"ממתין לסריקה\""},
        ],
        "extra_paragraphs": [
            "לפיכך יתבקש בית המשפט הנכבד להורות על השלמת הסריקה והפיכת המוצגים לזמינים "
            "לצדדים בנט המשפט.",
        ],
    },
}

EXAMPLES["procedural_order"] = {
    "_source": "סאמי חורי / 22222-02-20 בקשה לקביעת הסדר דיוני 24012026.docx",
    "case": walid(),
    "request": {
        "type": "procedural_order",
        "filing_date": "25.1.2026",
        "title_override": "בקשה מטעם נאשם 2",
        "relief": "חקירתו של המבקש (נאשם 2) ביום 4.2.2026 חלף יום 28.1.2026",
        "background": [
            {"date": "28.1.2026",
             "text": "צפויה להתחיל פרשת ההגנה וחקירת הנאשמים בתיק"},
            {"text": "בשים לב למשך חקירת נאשם 1, וככל ותסתיים טרם סוף יום ההוכחות הקבוע "
                     "ליום 28.1.2026, צפויה הייתה להתחיל חקירת המבקש"},
        ],
        "reason": {
            "category": "counsel_clash",
            "clashing_cases": [
                {"docket": 'ת"פ 12121-02-25', "court": "בית המשפט השלום בירושלים",
                 "kind": "גישור"},
            ],
            "details": "יובהר כי מדובר בצעיר בשנות העשרים לחייו אשר נמצא מאז מרץ 2025 "
                       "בתנאים מגבילים, חלקם מאחורי סורג ובריח, ולפיכך יש חשיבות גדולה "
                       "בקידום התיק. מועד דיון הגישור נדחה זה מכבר ויש קושי של ממש "
                       "בדחייתו הנוספת",
        },
        "extra_paragraphs": [
            "לפיכך מבוקש לקיים את חקירתו של המבקש ביום 4.2.2026.",
            "יובהר כי על מנת להימנע מאפשרות של ביטול הדיון, וכדי לא לפגוע ברצף שמיעת "
            "הראיות בתיק, יתייצב נציג משרדה של הח\"מ, כמו גם הנאשם, גם לדיון הקבוע "
            "ליום 28.1.2026.",
        ],
    },
}


def main():
    OUT.mkdir(exist_ok=True)
    for name, data in EXAMPLES.items():
        data.setdefault("render", {"layout": "A"})
        path = OUT / (name + ".json")
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print("wrote", path.name)


if __name__ == "__main__":
    main()
