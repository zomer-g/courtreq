# Google Docs

שלושה מסלולים. **באפליקציה** — כפתור **צור Google Docs**, אחרי הגדרה חד-פעמית
המתוארת ב-[app.md](app.md#חיבור-google-docs--הגדרה-חד-פעמית); הוא מריץ את מסלול 1
אוטומטית. מהקוד — שני המסלולים שלהלן.

---

## מסלול 1 — ייבוא ה-`.docx` (מומלץ)

Google Docs מייבא `.docx` בנאמנות גבוהה, כולל כיווניות RTL, גופן David, המספור הרץ,
היישור לשני הצדדים ובלוק החתימה בשמאל.

```bash
python -m courtreq render examples/postpone_agreed.json
```

ואז ב-Drive: העלאה → קליק ימני → **Open with → Google Docs**.

כדי לעבוד עם תבנית קבועה במקום להעלות קובץ בכל פעם:

```bash
python -m courtreq template
```

מעלים פעם אחת את `templates/layout_a_sample.docx` ל-Drive, פותחים כ-Google Doc, ומשם
**File → Make a copy** לכל בקשה חדשה.

**להעלאה אוטומטית** דרך Drive API, עם המרה למסמך Google:

```python
from googleapiclient.http import MediaInMemoryUpload
import courtreq, json

spec = courtreq.load(json.load(open("case.json", encoding="utf-8")))
plan = courtreq.compose(spec)

drive.files().create(
    body={"name": plan.filename[:-5],                    # בלי הסיומת
          "mimeType": "application/vnd.google-apps.document"},
    media_body=MediaInMemoryUpload(
        courtreq.build_docx(spec),
        mimetype="application/vnd.openxmlformats-officedocument"
                 ".wordprocessingml.document"),
    fields="id,webViewLink",
).execute()
```

זה המסלול המומלץ גם לאוטומציה: הוא עובר דרך אותו קובץ שנשלח לבית המשפט, כך שאין שתי
גרסאות של הפורמט.

---

## מסלול 2 — בנייה דרך Docs API

```bash
python -m courtreq gdocs examples/exempt_medical.json -o batch.json
```

או `POST /render/gdocs`. הפלט:

```json
{ "title": "בקשה לפטור מהתייצבות", "requests": [ ... ] }
```

יוצרים מסמך ריק ושולחים את `requests`:

```python
import json, courtreq

payload = courtreq.build_gdocs(spec)
doc = docs.documents().create(body={"title": payload["title"]}).execute()
docs.documents().batchUpdate(
    documentId=doc["documentId"],
    body={"requests": payload["requests"]},
).execute()
```

היקפים (scopes) נדרשים: `https://www.googleapis.com/auth/documents`, ולהעלאה
`https://www.googleapis.com/auth/drive.file`.

### איך ה-payload בנוי

1. `insertText` יחיד באינדקס 1 עם כל גוף המסמך.
2. `updateParagraphStyle` לכל פסקה — `direction: RIGHT_TO_LEFT`, יישור, הזחה, ריווח 1.5.
3. `updateTextStyle` לכל פסקה — David, גודל, הדגשה, קו תחתון.
4. `createParagraphBullets` לכל רצף רציף של סעיפים ממוספרים.

הטקסט מוכנס פעם אחת ובבת אחת מפני שכל `insertText` נוסף היה מזיז את כל האינדקסים
שאחריו. כך כל בקשות העיצוב מתייחסות לטקסט שכבר קיים והאינדקסים יציבים.

### מגבלות מול ה-`.docx`

| | Word | Docs API |
|---|---|---|
| שורת בית המשפט ומספר התיק | טאב לשוליים השמאליים | טאב על רשת ברירת המחדל של Docs |
| בלוק הצדדים | טאב לעמודת הערכים | טאב על רשת ברירת המחדל |
| גיאומטריית עמוד ושוליים | 2.2 ס"מ מוגדרים | ברירת המחדל של Docs |

ל-Docs API אין API לעצירות טאב מותאמות ואין קביעת שוליים ברמת הסעיף. בפועל: הכותרת
ובלוק הצדדים יוצאים קרוב אך לא זהה. אם הפריסה המדויקת חשובה — וברוב הבקשות המוגשות היא
כן — השתמשו במסלול 1.

---

## שאלות שחוזרות

**הטקסט מיושר לשמאל.** הפסקה לא קיבלה `direction: RIGHT_TO_LEFT`. ה-payload שהמנוע
מייצר מגדיר אותו לכל פסקה, כולל הריקות; אם ערכתם ידנית, ודאו שהשדה נשאר ב-`fields`.

**המספור מתחיל מחדש באמצע.** `createParagraphBullets` נשלח לטווח לא רציף. המנוע מאחד
סעיפים סמוכים לרצף אחד — אם הוספתם פסקה בין שני סעיפים, פצלו בהתאם.

**הגופן לא David.** `weightedFontFamily` דורש שהגופן יהיה זמין בחשבון. David הוא גופן
Windows; ב-Google Docs הוא קיים, אך אם הוחלף — הריצו את המסמך דרך מסלול 1, שבו הגופן
מוטמע בקובץ עצמו.
