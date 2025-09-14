# EML → SQLite Parser

**Purpose:** Recursively parse `.eml` (and `.em`) files from a folder and store message metadata, text body, and attachments into a SQLite database.

> ⚠️ Use on data you own or have explicit permission to analyze. Intended for forensic/research workflows.

---

## Features
- Parses RFC‑822/EML messages using Python's stdlib `email` package (modern `policy.default`).
- Extracts: **From, To, Cc, Subject, Date (ISO‑8601, KST +09:00), Message‑ID, Body (plain or HTML→text), Attachment names**.
- Saves **attachments as BLOBs** in a separate table; keeps attachment names (comma‑separated) on the main `emails` row.
- Walks subdirectories; accepts both `.eml` and `.em` extensions.

---

## Database Schema
Two tables are created if they do not exist:

```sql
CREATE TABLE IF NOT EXISTS emails (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sender TEXT,
  recipient TEXT,
  cc TEXT,
  subject TEXT,
  date TEXT,         -- ISO 8601 with timezone +09:00 (KST) when Date header exists
  message_id TEXT,
  body TEXT,         -- plain text; HTML is converted via html2text
  attachments_names TEXT
);

CREATE TABLE IF NOT EXISTS attachments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email_id INTEGER,  -- FK to emails.id
  filename TEXT,
  content BLOB,      -- raw bytes
  FOREIGN KEY (email_id) REFERENCES emails (id)
);
```

> Tip: To prevent duplicate inserts, consider a unique index:
> ```sql
> CREATE UNIQUE INDEX IF NOT EXISTS idx_emails_message_id ON emails(message_id);
> ```

---

## Requirements
- Python 3.9+
- `html2text`

Install:
```bash
pip install html2text
```

---

## Usage
```bash
python parse_eml.py --src "D:\path	o\eml_folder" --db "D:\path	o\emails.db"
```

- `--src`: root folder to scan for `.eml` / `.em` files.
- `--db`: SQLite database file to create or update.

### Output
- A SQLite database at the path you provided.
- Emails in `emails` table; attachments in `attachments` table (linked by `email_id`).

---

## How It Works (Summary)
1. **Walk input folder** and locate `.eml`/`.em` files.
2. **Parse** each file with `BytesParser(policy=policy.default)`.
3. **Normalize body**:
   - Prefer `text/plain`; otherwise convert `text/html` to text using `html2text`.
4. **Normalize date**:
   - Parse `Date` header via `email.utils.parsedate_tz` → epoch → **KST (+09:00)** → ISO‑8601 string.
   - If `Date` missing or unparsable, store empty string.
5. **Extract attachments** via `iter_attachments()`, saving filename + raw bytes.
6. **Insert** one row into `emails`, and 0..N rows into `attachments` per message.

---

## Query Examples
List last 10 messages:
```sql
SELECT date, sender, recipient, subject FROM emails ORDER BY date DESC LIMIT 10;
```
Show attachments for a given email:
```sql
SELECT e.subject, a.filename, length(a.content) AS bytes
FROM emails e
JOIN attachments a ON a.email_id = e.id
WHERE e.id = ?;
```

---

## Notes & Limitations
- **Timezone:** Dates are stored in **KST (+09:00)** regardless of original TZ in the header.
- **Duplicates:** The script prints a message on `sqlite3.IntegrityError`, but **no unique constraint** is defined by default. Add the suggested unique index to enforce de‑duplication by `message_id`.
- **Body conversion:** HTML bodies are converted to text using `html2text`, which may differ from the original visual layout.
- **Large attachments:** Storing BLOBs can expand the DB quickly; consider offloading large attachments to disk and keeping paths in the DB if size becomes an issue.