# API

```bash
uvicorn courtreq.api:app --port 8931
```

תיעוד אינטראקטיבי: <http://localhost:8931/docs>.

כל ה-endpoints מקבלים את אותו מבנה נתונים בגוף הבקשה — זה שמתואר ב-[fields.md](fields.md).
אין מצבים ואין sessions; כל קריאה עומדת בפני עצמה.

---

## `POST /render/docx`

מחזיר את הבקשה כקובץ Word.

```bash
curl -X POST http://localhost:8931/render/docx \
  -H 'Content-Type: application/json' \
  --data-binary @examples/postpone_agreed.json \
  -OJ
```

`Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document`
`Content-Disposition: attachment; filename*=UTF-8''<שם מקודד>` — השם בעברית, לפי מוסכמת
המשרד: `<כותרת> <מספר תיק> <DDMMYYYY>.docx`. ב-`curl` השתמשו ב-`-OJ` כדי לקבל אותו.

הפלט זהה בית-בית לפלט של `python -m courtreq render` על אותו קלט.

## `POST /render/text`

```bash
curl -X POST 'http://localhost:8931/render/text?body_only=true' \
  -H 'Content-Type: application/json' -d @examples/exempt_medical.json
```

`body_only=true` משמיט את הכותרת, בלוק הצדדים והחתימה ומשאיר את הכותרת, הפתיחה
והסעיפים. שימושי לבדיקת הנוסח לפני ייצוא.

## `POST /render/gdocs`

```json
{
  "title": "בקשה לפטור מהתייצבות",
  "requests": [
    { "insertText": { "location": { "index": 1 }, "text": "..." } },
    { "updateParagraphStyle": { "range": {...}, "paragraphStyle": {...}, "fields": "..." } },
    { "createParagraphBullets": { "range": {...}, "bulletPreset": "NUMBERED_DECIMAL_ALPHA_ROMAN" } }
  ]
}
```

שולחים את `requests` ל-`documents.batchUpdate` על מסמך ריק. ראו
[google-docs.md](google-docs.md).

## `POST /validate`

בודק בלי לייצר. מחזיר תמיד 200 — קראו את `valid`.

```json
{
  "valid": false,
  "errors":   ["case.docket.number חסר — מספר התיק."],
  "warnings": ["request.proposed_dates ריק — בקשת דחייה בלי מועדים חלופיים מקשה על בית המשפט."]
}
```

## `GET /request-types`

הטקסונומיה, סדר הפסקאות לכל סוג, ורשימות ה-enum. שימושי לבניית טופס בצד הלקוח.

```json
{
  "request_types": [
    { "name": "postpone_hearing",
      "blocks": ["background", "reason", "extra", "co_counsel",
                 "coordination", "consent", "therefore", "dates", "attachments"] }
  ],
  "reason_categories": ["medical", "medical_family", "..."],
  "consent_statuses":  ["none", "agreed", "opposed", "discretion", "not_obtained", "coordinated"],
  "client_roles":      ["applicant", "respondent", "defendant"],
  "genders":           ["m", "f", "mp", "fp"],
  "hearing_kinds":     ["הקראה", "הוכחות", "טיעונים לעונש", "גישור", "..."]
}
```

## `GET /schema`, `GET /examples`, `GET /examples/{name}`, `GET /health`

ה-JSON Schema, רשימת הדוגמאות, דוגמה בודדת, ובדיקת חיים.

## `/app/*` — האפליקציה המקומית

| Endpoint | תיאור |
|---|---|
| `POST /app/compose` | `{"text": "<טקסט שטוח>", "type": null}` → `spec`, `document`, `filename`, `problems`, `errors`, `warnings`. לא נכשל לעולם — השגיאות בגוף |
| `POST /app/docx` | `spec` → `.docx` |
| `POST /app/gdoc` | `spec` → `{"id", "name", "url"}` של מסמך Google חדש |
| `GET /app/contract` | חוזה הקלט המלא: תבנית הטקסט, הערכים הסגורים, השדות, נקודות הקצה |
| `GET /app/example/{name}` | דוגמה בפורמט הטקסט |
| `POST /app/google/disconnect` | שכחת ההרשאה ל-Google |

`/app/compose` הוא נקודת הכניסה למערכת חיצונית: טקסט נכנס, `spec` יוצא, ואותו `spec`
נשלח ל-`/app/docx` או `/app/gdoc`. ראו [app.md](app.md).

---

## שגיאות

קלט לא תקין מוחזר כ-**422**:

```json
{
  "detail": {
    "errors":   ["case.client.name חסר — שם הלקוח."],
    "warnings": []
  }
}
```

אזהרות לעולם אינן חוסמות — הן חוזרות ב-`/validate` ונכתבות ל-stderr ב-CLI.

---

## שימוש כספרייה

מי שמריץ פייתון באותו תהליך לא צריך את ה-HTTP:

```python
import json, courtreq

spec = courtreq.load(json.load(open("case.json", encoding="utf-8")))

print(courtreq.preview(spec, body_only=True))     # טקסט
open("out.docx", "wb").write(courtreq.build_docx(spec))
payload = courtreq.build_gdocs(spec)

plan = courtreq.compose(spec)                     # שם הקובץ המומלץ
print(plan.filename)
```

`courtreq.load` זורק `SpecError` עם `.errors` כשיש שגיאות. לבדיקה בלי חריגה:

```python
from courtreq.models import Spec, validate
errors, warnings = validate(Spec.from_dict(payload))
```

---

## פריסה

השירות חסר-מצב ולא כותב לדיסק, כך שאפשר להריץ אותו מאחורי כל reverse proxy.
שימו לב לשניים:

- **אין אימות.** אם הוא נחשף מחוץ למחשב המקומי, יש להוסיף שכבת הרשאה — הבקשות מכילות
  שמות לקוחות ומספרי תיקים.
- **`GET /examples`** מגיש את תיקיית `examples/` שבריפו. בפריסה ציבורית כדאי להסיר את
  שני ה-endpoints האלה.
