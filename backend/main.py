from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import sqlite3
import uuid
import re
import hmac
import secrets

try:
    import fitz
except ImportError:
    fitz = None

try:
    from docx import Document as DocxDocument
except ImportError:
    DocxDocument = None


# =========================================================
# 1. PROJECT CONFIGURATION
# =========================================================

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
UPLOADS = DATA / "uploads"

DATA.mkdir(exist_ok=True)
UPLOADS.mkdir(exist_ok=True)

DB = DATA / "app.db"

app = FastAPI(title="Financial Document Intelligence API", version="2.1.0")

# Explicit origins (wildcard + credentials is invalid in browsers).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8501",
        "http://127.0.0.1:8501",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_PASSWORD_LEN = 128


# =========================================================
# 2. UNITS AND FINANCIAL METRICS
# =========================================================

# Scale words that may follow a number (international + Indian).
UNIT = r"thousand|million|billion|crores?|lakhs?|lacs?|cr|mn|bn|[kmb]"

SCALE_MULT = {
    "k": 1_000,
    "thousand": 1_000,
    "lakh": 100_000,
    "lakhs": 100_000,
    "lac": 100_000,
    "lacs": 100_000,
    "m": 1_000_000,
    "mn": 1_000_000,
    "million": 1_000_000,
    "cr": 10_000_000,
    "crore": 10_000_000,
    "crores": 10_000_000,
    "b": 1_000_000_000,
    "bn": 1_000_000_000,
    "billion": 1_000_000_000,
}

# NOTE: order matters. The first metric whose pattern matches wins,
# so "non-current" entries must come before "current" entries.
METRICS = {
    "revenue": [
        r"\btotal revenues?\b",
        r"\brevenue from operations\b",
        r"\boperating revenues?\b",
        r"\bnet revenues?\b",
        r"^\s*revenues?\s*(?:[:\-]|$)",
        r"\bturnover\b",
        r"^\s*(?:net |total )?sales\s*(?:[:\-]|$)",
    ],
    "cost_of_goods_sold": [
        r"cost of goods sold",
        r"cost of materials consumed",
        r"cost of revenue",
    ],
    "gross_profit": [r"\bgross profit\b(?!\s+margin)"],
    "operating_expenses": [
        r"total operating expenses",
        r"operating expenses",
    ],
    "ebit": [r"\bebit\b", r"operating profit"],
    "net_profit": [
        r"\bnet profit\b",
        r"\bnet income\b",
        r"\bnet earnings\b",
        r"profit for the year",
        r"profit after tax",
        r"\bpat\b",
    ],
    "total_assets": [r"total assets"],
    "non_current_assets": [
        r"total non.current assets",
        r"non.current assets",
    ],
    "current_assets": [
        r"total current assets",
        r"current assets",
    ],
    "total_liabilities": [r"total liabilities(?!\s+and\s+equity)"],
    "non_current_liabilities": [
        r"total non.current liabilities",
        r"non.current liabilities",
    ],
    "current_liabilities": [
        r"total current liabilities",
        r"current liabilities",
    ],
    "total_equity": [
        r"total equity(?!\s+and\s+liabilities)",
        r"total shareholders.? funds",
        r"shareholders.? equity",
    ],
    "short_term_borrowings": [
        r"short.term borrowings",
        r"short term debt",
    ],
    "long_term_borrowings": [
        r"long.term borrowings",
        r"long term debt",
    ],
    "total_borrowings": [
        r"total borrowings",
        r"total debt",
        r"outstanding debt principal",
    ],
    "operating_cash_flow": [
        r"net cash (?:flow )?(?:generated )?(?:from|provided by|used in|\(used in\)).*operating activities",
        r"cash flow from operating activities",
        r"operating cash flow",
    ],
    "investing_cash_flow": [
        r"net cash (?:flow )?(?:generated )?(?:from|provided by|used in|\(used in\)).*investing activities",
        r"cash flow from investing activities",
    ],
    "financing_cash_flow": [
        r"net cash (?:flow )?(?:generated )?(?:from|provided by|used in|\(used in\)).*financing activities",
        r"cash flow from financing activities",
    ],
    "return_on_equity_input": [r"return on equity"],
}


# =========================================================
# 3. DATABASE CONNECTION
# =========================================================

@contextmanager
def db():
    connection = sqlite3.connect(DB, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


# =========================================================
# 4. DATABASE INITIALIZATION
# =========================================================

def init_db():
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")

        c.execute("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'analyst',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS documents(
            id TEXT PRIMARY KEY,
            owner_user_id INTEGER,
            filename TEXT,
            stored_path TEXT,
            sha256 TEXT,
            extracted_text TEXT,
            uploaded_at TEXT,
            status TEXT,
            entity TEXT,
            period TEXT,
            currency TEXT,
            doc_type TEXT
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS pages(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id TEXT,
            page_no INTEGER,
            text TEXT,
            ocr_used INTEGER DEFAULT 0
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS tables_extracted(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id TEXT,
            page_no INTEGER,
            table_no INTEGER,
            title TEXT,
            headers_json TEXT,
            rows_json TEXT
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS facts(
            id TEXT PRIMARY KEY,
            document_id TEXT,
            metric_code TEXT,
            raw_label TEXT,
            raw_value TEXT,
            normalized_value REAL,
            currency TEXT,
            scale TEXT,
            period TEXT,
            unit TEXT,
            source_locator TEXT,
            confidence REAL,
            review_status TEXT DEFAULT 'needs_review'
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS audit_blocks(
            block_index INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            event TEXT,
            document_id TEXT,
            payload TEXT,
            previous_hash TEXT,
            block_hash TEXT
        )
        """)

        # Safe additive migration
        cols = {r["name"] for r in c.execute("PRAGMA table_info(documents)")}

        if "owner_user_id" not in cols:
            c.execute("ALTER TABLE documents ADD COLUMN owner_user_id INTEGER")

        for name, typ in [
            ("entity", "TEXT"),
            ("period", "TEXT"),
            ("currency", "TEXT"),
            ("doc_type", "TEXT"),
        ]:
            if name not in cols:
                c.execute(f"ALTER TABLE documents ADD COLUMN {name} {typ}")

        # Indexes
        c.execute("CREATE INDEX IF NOT EXISTS idx_facts_doc ON facts(document_id)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_pages_doc ON pages(document_id)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_tables_doc ON tables_extracted(document_id)")


init_db()


# =========================================================
# 5. AUDIT LOG / HASH CHAIN
# =========================================================

def audit(event, doc_id, payload):
    with db() as c:
        # Take the write lock first so two writers cannot fork the chain.
        c.execute("BEGIN IMMEDIATE")

        last = c.execute(
            "SELECT block_hash FROM audit_blocks ORDER BY block_index DESC LIMIT 1"
        ).fetchone()

        prev = last["block_hash"] if last else "GENESIS"
        ts = datetime.now(timezone.utc).isoformat()

        body = {
            "timestamp": ts,
            "event": event,
            "document_id": doc_id,
            "payload": payload,
            "previous_hash": prev,
        }

        h = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()

        c.execute(
            """
            INSERT INTO audit_blocks(
                timestamp, event, document_id, payload, previous_hash, block_hash
            ) VALUES(?,?,?,?,?,?)
            """,
            (ts, event, doc_id, json.dumps(payload), prev, h),
        )

    return h


# =========================================================
# 6. PDF EXTRACTION WITH OCR
# =========================================================

def parse_pdf(path):
    if fitz is None:
        raise HTTPException(500, "PyMuPDF missing. Install requirements.txt")

    pages = []
    all_tables = []

    doc = fitz.open(path)

    try:
        for i, p in enumerate(doc):
            txt = p.get_text("text") or ""
            ocr = False

            if len(txt.strip()) < 35:
                try:
                    tp = p.get_textpage_ocr(language="eng", dpi=220, full=True)
                    ocrtxt = p.get_text("text", textpage=tp)

                    if len(ocrtxt.strip()) > len(txt.strip()):
                        txt = ocrtxt
                        ocr = True
                except Exception:
                    pass

            pages.append({"page_no": i + 1, "text": txt, "ocr_used": ocr})

            try:
                found = p.find_tables()

                for j, t in enumerate(found.tables):
                    matrix = t.extract()

                    if matrix:
                        headers = [str(x or "") for x in matrix[0]]
                        rows = [[str(x or "") for x in row] for row in matrix[1:]]

                        all_tables.append({
                            "page_no": i + 1,
                            "table_no": j + 1,
                            "headers": headers,
                            "rows": rows,
                            "title": "",
                        })
            except Exception:
                pass
    finally:
        doc.close()

    return pages, all_tables


# =========================================================
# 7. DOCX EXTRACTION
# =========================================================

def parse_docx(path):
    if DocxDocument is None:
        raise HTTPException(500, "python-docx missing")

    d = DocxDocument(path)
    text = "\n".join(p.text for p in d.paragraphs)

    pages = [{"page_no": 1, "text": text, "ocr_used": False}]
    tables = []

    for i, t in enumerate(d.tables):
        matrix = [[c.text.strip() for c in r.cells] for r in t.rows]

        if matrix:
            tables.append({
                "page_no": 1,
                "table_no": i + 1,
                "headers": matrix[0],
                "rows": matrix[1:],
                "title": f"DOCX table {i + 1}",
            })

    return pages, tables


# =========================================================
# 8. NUMBER NORMALIZATION
# =========================================================

def number_value(s):
    value = str(s or "").strip().replace("−", "-")

    suffix = re.search(rf"({UNIT})\s*\)?$", value, re.I)
    multiplier = 1

    if suffix:
        multiplier = SCALE_MULT[suffix.group(1).lower()]
        value = value[:suffix.start()] + (")" if value.endswith(")") else "")

    negative = value.startswith("(") and value.endswith(")")
    cleaned = re.sub(r"[^0-9.\-]", "", value.replace(",", ""))

    try:
        number = float(cleaned) * multiplier
    except ValueError:
        return None

    return -abs(number) if negative else number


def _numeric_tokens(value):
    pattern = (
        r"(?<![A-Za-z])\(?-?(?:₹|Rs\.?|INR|USD|\$)?"
        r"\s*\d[\d,]*(?:\.\d+)?"
        rf"\s*(?:(?:{UNIT})(?![A-Za-z]))?\)?"
    )

    return [m.strip() for m in re.findall(pattern, str(value or ""), re.I)]


# =========================================================
# 9. PERIOD AND METRIC DETECTION
# =========================================================

def _period_label(value):
    match = re.search(
        r"\b(?:Q[1-4]\s*['’\-]?\s*\d{2,4}|(?:FY\s*)?(?:19|20)\d{2})\b",
        str(value or ""),
        re.I,
    )
    return match.group(0).strip() if match else None


def _metric_for_label(label):
    if re.search(r"\bmargin\b", label, re.I):
        return None

    for metric, patterns in METRICS.items():
        if any(re.search(pattern, label, re.I) for pattern in patterns):
            return metric

    return None


# =========================================================
# 10. FINANCIAL FACT CREATION
# =========================================================

def _fact(doc_id, metric, label, raw, value, currency, period, source):
    scale_match = re.search(rf"({UNIT})\s*\)?$", raw, re.I)

    scale = (
        scale_match.group(1).lower()
        if scale_match
        else "As reported; inspect statement header"
    )

    return {
        "id": str(uuid.uuid4()),
        "document_id": doc_id,
        "metric_code": metric,
        "raw_label": label[:240],
        "raw_value": raw,
        "normalized_value": value,
        "currency": currency or "Not specified",
        "scale": scale,
        "period": period or "Not specified",
        "unit": "currency unless source indicates otherwise",
        "source_locator": json.dumps(source),
        "confidence": 0.72,
        "review_status": "needs_review",
    }


# =========================================================
# 11. FACT EXTRACTION FROM TEXT AND TABLES
# =========================================================

def extract_facts(doc_id, pages, period, currency, tables=None):
    facts = []

    # ---- Facts from page text ----
    for pg in pages:
        lines = [ln.strip() for ln in pg["text"].splitlines() if ln.strip()]

        for index, line in enumerate(lines):
            metric = _metric_for_label(line)

            if not metric:
                continue

            tokens = _numeric_tokens(line)

            meaningful = [
                token for token in tokens
                if re.search(
                    rf"(?:₹|Rs\.?|INR|USD|\$)|(?:{UNIT})\s*\)?$",
                    token,
                    re.I,
                )
                and not _period_label(token)
            ]

            tokens = [token for token in tokens if not _period_label(token)]

            if len(meaningful) == 1:
                raw = meaningful[0]

            elif not meaningful and len(tokens) == 1:
                raw = tokens[0]

            elif (
                not tokens
                and index + 1 < len(lines)
                and not _period_label(lines[index + 1])
            ):
                next_tokens = [
                    token for token in _numeric_tokens(lines[index + 1])
                    if not _period_label(token)
                ]
                raw = next_tokens[0] if len(next_tokens) == 1 else None

            else:
                raw = None

            value = number_value(raw) if raw else None

            if value is not None:
                facts.append(
                    _fact(
                        doc_id, metric, line, raw, value, currency, period,
                        {
                            "page": pg["page_no"],
                            "row_text": line,
                            "line_index": index + 1,
                        },
                    )
                )

    # ---- Facts from tables ----
    for table in tables or []:
        headers = table.get("headers") if isinstance(table.get("headers"), list) else []
        rows = table.get("rows") if isinstance(table.get("rows"), list) else []

        # Columns that hold note references, not amounts.
        note_cols = {
            c for c, h in enumerate(headers)
            if re.search(r"\bnotes?\b", str(h or ""), re.I)
        }

        for row_index, row in enumerate(rows):
            if not isinstance(row, (list, tuple)):
                continue

            label = next(
                (str(cell).strip() for cell in row if str(cell or "").strip()),
                "",
            )

            metric = _metric_for_label(label)

            if not metric:
                label_parts = []

                for cell in row:
                    cell_text = str(cell or "").strip()

                    if not cell_text:
                        continue

                    if (
                        "%" in cell_text
                        or _period_label(cell_text)
                        or _numeric_tokens(cell_text)
                    ):
                        break

                    label_parts.append(cell_text)

                combined_label = " ".join(label_parts)
                metric = _metric_for_label(combined_label)

                if metric:
                    label = combined_label

            if not metric:
                continue

            # Reporting periods by column (from headers and earlier rows)
            periods_by_column = {}

            for prior_row in [headers] + rows[:row_index]:
                if not isinstance(prior_row, (list, tuple)):
                    continue

                for column, cell in enumerate(prior_row):
                    found_period = _period_label(cell)

                    if found_period:
                        periods_by_column[column] = found_period

            known_periods = set(periods_by_column.values())

            # Numeric values in this row
            values = []

            for column, cell in enumerate(row):
                if column in note_cols:
                    continue

                text = str(cell or "").strip()

                if not text or "%" in text:
                    continue

                # A bare year-like cell is only a period label if it matches
                # a period seen in the headers; otherwise it is a real amount.
                if _period_label(text) and text in known_periods:
                    continue

                tokens = _numeric_tokens(text)

                if len(tokens) == 1 and number_value(tokens[0]) is not None:
                    values.append((column, tokens[0]))

            if not values:
                continue

            if len(values) > 1 and len(known_periods) < len(values):
                continue

            for column, raw in values:
                fact_period = period or "Not specified"

                if periods_by_column:
                    fact_period = min(
                        periods_by_column.items(),
                        key=lambda candidate: abs(candidate[0] - column),
                    )[1]

                value = number_value(raw)

                if value is None:
                    continue

                facts.append(
                    _fact(
                        doc_id, metric, label, raw, value, currency, fact_period,
                        {
                            "page": table.get("page_no"),
                            "table": table.get("table_no"),
                            "row_index": row_index + 1,
                            "column_index": column + 1,
                            "row_text": " | ".join(
                                str(cell or "").strip() for cell in row
                            ),
                        },
                    )
                )

    # ---- Remove duplicates ----
    seen = set()
    output = []

    for fact in facts:
        key = (fact["metric_code"], fact["normalized_value"], fact["period"])

        if key not in seen:
            seen.add(key)
            output.append(fact)

    return output


# =========================================================
# 12. DATABASE HELPERS
# =========================================================

FACT_COLUMNS = (
    "id, document_id, metric_code, raw_label, raw_value, normalized_value, "
    "currency, scale, period, unit, source_locator, confidence, review_status"
)


def insert_fact(c, f):
    c.execute(
        f"INSERT INTO facts({FACT_COLUMNS}) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            f["id"],
            f["document_id"],
            f["metric_code"],
            f["raw_label"],
            f["raw_value"],
            f["normalized_value"],
            f["currency"],
            f["scale"],
            f["period"],
            f["unit"],
            f["source_locator"],
            f["confidence"],
            f["review_status"],
        ),
    )


def docrow(doc_id):
    with db() as c:
        r = c.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()

    if not r:
        raise HTTPException(404, "Document not found")

    return dict(r)


def _text_field(payload, key, max_len=500):
    """Return a string field from a JSON body or raise a clean 400."""
    value = payload.get(key) if isinstance(payload, dict) else None

    if value is None:
        return ""

    if not isinstance(value, str):
        raise HTTPException(400, f"{key} must be text")

    if len(value) > max_len:
        raise HTTPException(400, f"{key} is too long")

    return value


# =========================================================
# 13. PASSWORD SECURITY
# =========================================================

def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + "$" + digest.hex()


def password_ok(password, stored):
    try:
        salt, digest = stored.split("$")
        calculated = hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1
        ).hex()
        return hmac.compare_digest(calculated, digest)
    except Exception:
        return False


# =========================================================
# 14. USER REGISTRATION
# =========================================================

@app.post("/api/v1/auth/register")
def register(payload: dict):
    email = _text_field(payload, "email", 254).strip().lower()
    name = _text_field(payload, "name", 120).strip()
    password = _text_field(payload, "password", MAX_PASSWORD_LEN)

    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(400, "Enter a valid email address")

    if not name:
        raise HTTPException(400, "Enter your name")

    if len(password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")

    try:
        with db() as c:
            cur = c.execute(
                "INSERT INTO users(email, name, password_hash, role) VALUES(?,?,?,?)",
                (email, name, password_hash(password), "analyst"),
            )
            uid = cur.lastrowid

        return {"id": uid, "email": email, "name": name, "role": "analyst"}

    except sqlite3.IntegrityError:
        raise HTTPException(409, "That email is already registered")


# =========================================================
# 15. USER LOGIN
# =========================================================

@app.post("/api/v1/auth/login")
def login(payload: dict):
    email = _text_field(payload, "email", 254).strip().lower()
    password = _text_field(payload, "password", MAX_PASSWORD_LEN)

    with db() as c:
        row = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()

    if not row or not password_ok(password, row["password_hash"]):
        raise HTTPException(401, "Wrong email or password")

    return {
        "id": row["id"],
        "email": row["email"],
        "name": row["name"],
        "role": row["role"],
    }


# =========================================================
# 16. HOME AND HEALTH
# =========================================================

@app.get("/")
def home():
    return {
        "message": "Financial Document Intelligence API is running",
        "version": "2.1.0",
    }


@app.get("/health")
def health():
    return {"status": "ok"}


# =========================================================
# 17. DOCUMENT UPLOAD
# =========================================================
# Requires: pip install python-multipart
# Plain `def` (not async) so slow PDF parsing/OCR runs in a worker
# thread instead of blocking the event loop.

@app.post("/api/v1/documents")
def upload_document(
    file: UploadFile = File(...),
    entity: str = Form(""),
    period: str = Form(""),
    currency: str = Form(""),
    doc_type: str = Form("Annual report"),
):
    suffix = Path(file.filename or "").suffix.lower()

    if suffix not in {".pdf", ".docx"}:
        raise HTTPException(400, "Only PDF and DOCX files are supported")

    content = file.file.read()

    if len(content) > 30 * 1024 * 1024:
        raise HTTPException(413, "Maximum upload size is 30 MB")

    if not content:
        raise HTTPException(400, "Uploaded file is empty")

    doc_id = str(uuid.uuid4())

    safe = re.sub(r"[^A-Za-z0-9._-]", "_", file.filename or "document")[:80]

    path = UPLOADS / f"{doc_id}_{safe}"
    path.write_bytes(content)

    digest = hashlib.sha256(content).hexdigest()

    try:
        if suffix == ".pdf":
            pages_data, tables_data = parse_pdf(path)
        else:
            pages_data, tables_data = parse_docx(path)

        full = "\n\n".join(
            f"[Page {p['page_no']}]\n{p['text']}" for p in pages_data
        )

        facts_data = extract_facts(doc_id, pages_data, period, currency, tables_data)

        with db() as c:
            c.execute(
                """
                INSERT INTO documents(
                    id, filename, stored_path, sha256, extracted_text,
                    uploaded_at, status, entity, period, currency, doc_type
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    doc_id,
                    file.filename,
                    str(path),
                    digest,
                    full,
                    datetime.now(timezone.utc).isoformat(),
                    "processed",
                    entity,
                    period,
                    currency,
                    doc_type,
                ),
            )

            for p in pages_data:
                c.execute(
                    "INSERT INTO pages(document_id, page_no, text, ocr_used) VALUES(?,?,?,?)",
                    (doc_id, p["page_no"], p["text"], int(p["ocr_used"])),
                )

            for t in tables_data:
                c.execute(
                    """
                    INSERT INTO tables_extracted(
                        document_id, page_no, table_no, title, headers_json, rows_json
                    ) VALUES(?,?,?,?,?,?)
                    """,
                    (
                        doc_id,
                        t["page_no"],
                        t["table_no"],
                        t["title"],
                        json.dumps(t["headers"]),
                        json.dumps(t["rows"]),
                    ),
                )

            for f in facts_data:
                insert_fact(c, f)

        h = audit(
            "DOCUMENT_PARSED",
            doc_id,
            {
                "filename": file.filename,
                "sha256": digest,
                "pages": len(pages_data),
                "tables": len(tables_data),
                "facts": len(facts_data),
            },
        )

    except HTTPException:
        path.unlink(missing_ok=True)
        raise

    except Exception as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(500, f"Document processing failed: {str(exc)}")

    return {
        "id": doc_id,
        "filename": file.filename,
        "status": "processed",
        "sha256": digest,
        "pages": len(pages_data),
        "tables_extracted": len(tables_data),
        "facts_extracted": len(facts_data),
        "ocr_pages": [p["page_no"] for p in pages_data if p["ocr_used"]],
        "audit_block_hash": h,
        "notice": (
            "Automatically extracted figures require human review. "
            "OCR requires the Tesseract executable installed on the computer."
        ),
    }


# =========================================================
# 18. LIST DOCUMENTS
# =========================================================

@app.get("/api/v1/documents")
def list_documents():
    with db() as c:
        rows = c.execute(
            """
            SELECT
                id, filename, sha256, uploaded_at, status, entity, period,
                currency, doc_type,
                length(extracted_text) AS characters_extracted
            FROM documents
            ORDER BY uploaded_at DESC
            """
        ).fetchall()

    return [dict(r) for r in rows]


# =========================================================
# 19. DOCUMENT DETAILS
# =========================================================

@app.get("/api/v1/documents/{doc_id}")
def detail(doc_id: str):
    d = docrow(doc_id)

    return {
        k: d[k]
        for k in [
            "id", "filename", "sha256", "uploaded_at", "status",
            "entity", "period", "currency", "doc_type", "extracted_text",
        ]
    }


# =========================================================
# 20. DOCUMENT PAGES
# =========================================================

@app.get("/api/v1/documents/{doc_id}/pages")
def pages(doc_id: str):
    docrow(doc_id)

    with db() as c:
        rows = c.execute(
            """
            SELECT page_no, text, ocr_used
            FROM pages
            WHERE document_id=?
            ORDER BY page_no
            """,
            (doc_id,),
        ).fetchall()

    return [dict(r) for r in rows]


# =========================================================
# 21. EXTRACTED TABLES
# =========================================================

@app.get("/api/v1/documents/{doc_id}/tables")
def tables(doc_id: str):
    docrow(doc_id)

    with db() as c:
        rows = c.execute(
            """
            SELECT *
            FROM tables_extracted
            WHERE document_id=?
            ORDER BY page_no, table_no
            """,
            (doc_id,),
        ).fetchall()

    return [
        {
            "id": r["id"],
            "page_no": r["page_no"],
            "table_no": r["table_no"],
            "title": r["title"],
            "headers": json.loads(r["headers_json"]),
            "rows": json.loads(r["rows_json"]),
        }
        for r in rows
    ]


# =========================================================
# 22. BACKFILL TABLE FACTS
# =========================================================

def backfill_table_facts(doc_id):
    document = docrow(doc_id)

    with db() as c:
        page_rows = c.execute(
            "SELECT page_no, text FROM pages WHERE document_id=? ORDER BY page_no",
            (doc_id,),
        ).fetchall()

        table_rows = c.execute(
            """
            SELECT page_no, table_no, headers_json, rows_json
            FROM tables_extracted
            WHERE document_id=?
            ORDER BY page_no, table_no
            """,
            (doc_id,),
        ).fetchall()

        existing_table_fact = c.execute(
            """
            SELECT 1 FROM facts
            WHERE document_id=? AND source_locator LIKE '%"table":%'
            LIMIT 1
            """,
            (doc_id,),
        ).fetchone()

    if not table_rows or existing_table_fact:
        return

    extracted_tables = [
        {
            "page_no": row["page_no"],
            "table_no": row["table_no"],
            "headers": json.loads(row["headers_json"]),
            "rows": json.loads(row["rows_json"]),
        }
        for row in table_rows
    ]

    candidates = extract_facts(
        doc_id,
        [dict(row) for row in page_rows],
        document.get("period"),
        document.get("currency"),
        extracted_tables,
    )

    table_facts = [
        fact for fact in candidates
        if "table" in json.loads(fact["source_locator"])
    ]

    inserted = 0

    with db() as c:
        existing = {
            (row["metric_code"], row["normalized_value"], row["period"])
            for row in c.execute(
                "SELECT metric_code, normalized_value, period FROM facts WHERE document_id=?",
                (doc_id,),
            )
        }

        for fact in table_facts:
            key = (fact["metric_code"], fact["normalized_value"], fact["period"])

            if key in existing:
                continue

            insert_fact(c, fact)
            existing.add(key)
            inserted += 1

    if inserted:
        audit("DOCUMENT_TABLE_FACTS_BACKFILLED", doc_id, {"facts_added": inserted})


# =========================================================
# 23. DOCUMENT FACTS
# =========================================================

@app.get("/api/v1/documents/{doc_id}/facts")
def facts(doc_id: str):
    docrow(doc_id)
    backfill_table_facts(doc_id)

    with db() as c:
        rows = c.execute(
            "SELECT * FROM facts WHERE document_id=? ORDER BY metric_code",
            (doc_id,),
        ).fetchall()

    return [dict(r) for r in rows]


# =========================================================
# 24. FACT REVIEW
# =========================================================

@app.patch("/api/v1/facts/{fact_id}")
def review_fact(fact_id: str, payload: dict):
    with db() as c:
        old = c.execute("SELECT * FROM facts WHERE id=?", (fact_id,)).fetchone()

        if not old:
            raise HTTPException(404, "Fact not found")

        value = payload.get("normalized_value", old["normalized_value"])
        label = payload.get("raw_label", old["raw_label"])

        try:
            value = float(value)
        except (ValueError, TypeError):
            raise HTTPException(400, "normalized_value must be numeric")

        if not isinstance(label, str) or len(label) > 240:
            raise HTTPException(400, "raw_label must be text up to 240 characters")

        # Only demote other reviewed facts for the SAME metric AND period,
        # so FY2025 and FY2024 values can both stay reviewed.
        c.execute(
            """
            UPDATE facts
            SET review_status='needs_review'
            WHERE document_id=?
              AND metric_code=?
              AND period=?
              AND review_status='reviewed'
              AND id!=?
            """,
            (old["document_id"], old["metric_code"], old["period"], fact_id),
        )

        c.execute(
            """
            UPDATE facts
            SET normalized_value=?, raw_label=?, review_status='reviewed'
            WHERE id=?
            """,
            (value, label, fact_id),
        )

    audit(
        "FACT_REVIEWED",
        old["document_id"],
        {
            "fact_id": fact_id,
            "old_value": old["normalized_value"],
            "new_value": value,
        },
    )

    return {"id": fact_id, "normalized_value": value, "review_status": "reviewed"}


# =========================================================
# 25. FINANCIAL RATIO CALCULATION
# =========================================================

def calculate_ratios(x):
    def n(k):
        try:
            return (
                float(str(x[k]).replace(",", ""))
                if x.get(k) not in (None, "")
                else None
            )
        except (ValueError, TypeError):
            return None

    ca = n("current_assets")
    cl = n("current_liabilities")
    debt = n("total_borrowings")

    if (
        debt is None
        and n("short_term_borrowings") is not None
        and n("long_term_borrowings") is not None
    ):
        debt = n("short_term_borrowings") + n("long_term_borrowings")

    eq = n("total_equity")
    gp = n("gross_profit")
    rev = n("revenue")
    np_ = n("net_profit")
    assets = n("total_assets")

    def div(a, b, mult=1):
        return (
            round(a / b * mult, 4)
            if a is not None and b not in (None, 0)
            else None
        )

    return {
        "ratios": {
            "current_ratio": div(ca, cl),
            "debt_to_equity": div(debt, eq),
            "gross_margin_percent": div(gp, rev, 100),
            "net_profit_margin_percent": div(np_, rev, 100),
            "return_on_equity_percent": div(np_, eq, 100),
            "return_on_assets_percent": div(np_, assets, 100),
        },
        "formulas": {
            "current_ratio": "Current assets / Current liabilities",
            "debt_to_equity": "Total borrowings / Total equity",
            "gross_margin_percent": "Gross profit / Revenue × 100",
            "net_profit_margin_percent": "Net profit / Revenue × 100",
            "return_on_equity_percent": "Net profit / Total equity × 100",
            "return_on_assets_percent": "Net profit / Total assets × 100",
        },
        "warning": (
            "Only calculate from reviewed values with compatible "
            "periods, currencies and units. Definitions can vary "
            "by reporting framework."
        ),
    }


# =========================================================
# 26. RATIOS API
# =========================================================

@app.post("/api/v1/ratios")
def ratios(payload: dict):
    values = payload.get("values", {})

    if not isinstance(values, dict):
        raise HTTPException(400, "values must be an object")

    return calculate_ratios(values)


# =========================================================
# 27. FINANCIAL DASHBOARD API
# =========================================================

@app.get("/api/v1/dashboard/{doc_id}")
def dashboard(doc_id: str):
    d = docrow(doc_id)
    backfill_table_facts(doc_id)

    with db() as c:
        all_facts = [
            dict(r)
            for r in c.execute(
                "SELECT * FROM facts WHERE document_id=? ORDER BY rowid",
                (doc_id,),
            )
        ]

    reviewed = [f for f in all_facts if f["review_status"] == "reviewed"]
    pending = [f for f in all_facts if f["review_status"] != "reviewed"]

    by_metric = {}

    for fact in reviewed:
        by_metric.setdefault(fact["metric_code"], []).append(fact)

    kpi_keys = [
        "revenue",
        "net_profit",
        "total_assets",
        "total_liabilities",
        "total_borrowings",
        "operating_cash_flow",
    ]

    kpis = {key: None for key in kpi_keys}
    kpi_status = {}
    verified_values = {}

    tracked_keys = set(
        kpi_keys
        + [
            "current_assets",
            "current_liabilities",
            "total_equity",
            "gross_profit",
            "short_term_borrowings",
            "long_term_borrowings",
        ]
    )

    for key in tracked_keys:
        candidates = by_metric.get(key, [])
        pending_candidates = [f for f in pending if f["metric_code"] == key]

        if len(candidates) > 1:
            kpi_status[key] = "ambiguous"

        elif candidates:
            kpi_status[key] = "verified"
            verified_values[key] = candidates[0]["normalized_value"]

        elif pending_candidates:
            kpi_status[key] = "awaiting_review"

        else:
            kpi_status[key] = "not_extracted"

    for key in kpi_keys:
        if kpi_status.get(key) == "verified":
            kpis[key] = verified_values[key]

    # Derive total borrowings from short + long term if needed
    borrowings_facts = (
        by_metric.get("total_borrowings", [])
        if kpi_status["total_borrowings"] == "verified"
        else []
    )

    if kpi_status["total_borrowings"] not in ("verified", "ambiguous"):
        short_status = kpi_status.get("short_term_borrowings", "not_extracted")
        long_status = kpi_status.get("long_term_borrowings", "not_extracted")

        short_facts = by_metric.get("short_term_borrowings", [])
        long_facts = by_metric.get("long_term_borrowings", [])

        if len(short_facts) == 1 and len(long_facts) == 1:
            short_fact = short_facts[0]
            long_fact = long_facts[0]

            compatible = all(
                short_fact.get(field) == long_fact.get(field)
                for field in ("currency", "period", "scale")
            )

            if compatible:
                kpis["total_borrowings"] = (
                    short_fact["normalized_value"] + long_fact["normalized_value"]
                )
                kpi_status["total_borrowings"] = "verified"
                verified_values["total_borrowings"] = kpis["total_borrowings"]
                borrowings_facts = [short_fact, long_fact]
            else:
                kpi_status["total_borrowings"] = "incompatible_periods"

        elif short_status == "awaiting_review" or long_status == "awaiting_review":
            kpi_status["total_borrowings"] = "awaiting_review"

    # Ratio inputs
    ratio_values = dict(verified_values)

    if kpis["total_borrowings"] is not None:
        ratio_values["total_borrowings"] = kpis["total_borrowings"]

    ratio_inputs = {
        "current_ratio": ("current_assets", "current_liabilities"),
        "debt_to_equity": ("total_borrowings", "total_equity"),
        "gross_margin_percent": ("gross_profit", "revenue"),
    }

    def ratio_facts(metric):
        return (
            borrowings_facts
            if metric == "total_borrowings"
            else by_metric.get(metric, [])
        )

    def compatible_ratio_inputs(metrics):
        facts_list = []

        for metric in metrics:
            candidates = ratio_facts(metric)

            if not candidates or (
                metric != "total_borrowings" and len(candidates) != 1
            ):
                return False

            facts_list.extend(candidates)

        return all(
            fact.get(field) == facts_list[0].get(field)
            for fact in facts_list[1:]
            for field in ("currency", "period", "scale")
        )

    ratio_compatible = {
        key: compatible_ratio_inputs(metrics)
        for key, metrics in ratio_inputs.items()
    }

    for key, metrics in ratio_inputs.items():
        if not ratio_compatible[key]:
            for metric in metrics:
                ratio_values[metric] = None

        if key == "debt_to_equity" and not ratio_compatible[key]:
            ratio_values["short_term_borrowings"] = None
            ratio_values["long_term_borrowings"] = None

    ratio_data = calculate_ratios(ratio_values)

    ratio_status = {}

    for key, metrics in ratio_inputs.items():
        if ratio_data["ratios"][key] is not None:
            ratio_status[key] = "calculated"

        elif any(kpi_status.get(m) == "awaiting_review" for m in metrics):
            ratio_status[key] = "awaiting_review"

        elif (
            all(kpi_status.get(m) == "verified" for m in metrics)
            and not ratio_compatible[key]
        ):
            ratio_status[key] = "incompatible_periods"

        else:
            ratio_status[key] = "not_available"

    has_kpi = (
        any(v is not None for v in kpis.values())
        or any(v is not None for v in ratio_data["ratios"].values())
    )

    relevant_metrics = tracked_keys

    has_pending_kpi = any(f["metric_code"] in relevant_metrics for f in pending)

    status = (
        "ready" if has_kpi
        else "awaiting_review" if has_pending_kpi
        else "no_data"
    )

    return {
        "document": {
            key: d[key] for key in ["id", "filename", "entity", "period", "currency"]
        },
        "reviewed_facts": reviewed,
        "pending_review_count": len(pending),
        "kpis": kpis,
        "kpi_status": {key: kpi_status.get(key, "not_extracted") for key in kpi_keys},
        "ratios": ratio_data["ratios"],
        "ratio_status": ratio_status,
        "ratio_formulas": ratio_data["formulas"],
        "notice": ratio_data["warning"],
        "status": status,
        "status_message": {
            "ready": (
                "Verified financial facts are available. "
                "Review remaining extracted values to complete the dashboard."
            ),
            "awaiting_review": (
                "Extracted financial facts are waiting for review "
                "before they can be used."
            ),
            "no_data": (
                "No supported financial KPI facts were extracted "
                "from this document."
            ),
        }[status],
    }


# =========================================================
# 28. DOCUMENT COMPARISON
# =========================================================

@app.post("/api/v1/compare")
def compare(payload: dict):
    ids = payload.get("document_ids") or []

    if not isinstance(ids, list) or len(ids) < 2:
        raise HTTPException(400, "Select at least two documents to compare")

    result = []

    for did in ids:
        d = docrow(did)

        with db() as c:
            fs = c.execute(
                """
                SELECT metric_code, normalized_value, currency, period, review_status
                FROM facts
                WHERE document_id=? AND review_status='reviewed'
                """,
                (did,),
            ).fetchall()

        result.append({
            "document_id": did,
            "filename": d["filename"],
            "entity": d["entity"],
            "period": d["period"],
            "currency": d["currency"],
            "facts": [dict(x) for x in fs],
        })

    return {
        "comparisons": result,
        "notice": (
            "Only reviewed facts are included; confirm comparable "
            "accounting periods, currencies and scales."
        ),
    }


# =========================================================
# 29. DOCUMENT QUESTION ANSWERING
# =========================================================

STOP_WORDS = {
    "the", "and", "for", "are", "was", "were", "what", "which", "who",
    "whom", "whose", "when", "where", "why", "how", "does", "did", "has",
    "have", "had", "about", "from", "with", "this", "that", "these",
    "those", "report", "state", "states", "stated", "say", "says", "tell",
    "show", "give", "any", "its", "their", "there", "into", "than", "then",
}


@app.post("/api/v1/ask")
def ask(payload: dict):
    did = payload.get("document_id")
    q = _text_field(payload, "question", 1000).strip()

    if not did or not q:
        raise HTTPException(400, "document_id and question required")

    d = docrow(did)

    terms = [
        w.lower()
        for w in re.findall(r"[A-Za-z0-9₹$]+", q)
        if len(w) > 2 and w.lower() not in STOP_WORDS
    ]

    with db() as c:
        rows = c.execute(
            "SELECT page_no, text FROM pages WHERE document_id=?",
            (did,),
        ).fetchall()

    ranked = []

    for r in rows:
        for line in r["text"].splitlines():
            score = sum(line.lower().count(t) for t in terms)

            if score:
                ranked.append({
                    "score": score,
                    "page": r["page_no"],
                    "text": line.strip(),
                })

    ranked.sort(key=lambda z: z["score"], reverse=True)

    ev = [
        {
            "page": x["page"],
            "text": x["text"],
            "citation": f"{d['filename']} · page {x['page']}",
        }
        for x in ranked[:8]
    ]

    audit("DOCUMENT_QUESTION_ASKED", did, {"question": q})

    return {
        "answer": (
            "Relevant source passages are listed below. "
            "This build uses evidence retrieval, not a generative LLM; "
            "it will not invent a figure when evidence is missing."
            if ev
            else "No matching evidence was found in this document. "
                 "No value has been inferred."
        ),
        "evidence": ev,
        "mode": "page-grounded keyword retrieval",
    }


# =========================================================
# 30. AUDIT CHAIN VERIFICATION
# =========================================================

@app.get("/api/v1/audit")
def audit_chain():
    with db() as c:
        blocks = [
            dict(r)
            for r in c.execute("SELECT * FROM audit_blocks ORDER BY block_index")
        ]

    valid = True
    prev = "GENESIS"

    for b in blocks:
        body = {
            "timestamp": b["timestamp"],
            "event": b["event"],
            "document_id": b["document_id"],
            "payload": json.loads(b["payload"]),
            "previous_hash": prev,
        }

        calculated_hash = hashlib.sha256(
            json.dumps(body, sort_keys=True).encode()
        ).hexdigest()

        if b["previous_hash"] != prev or calculated_hash != b["block_hash"]:
            valid = False

        prev = b["block_hash"]

    return {
        "chain_valid": valid,
        "blocks": blocks,
        "note": (
            "Local tamper-evident hash-chain audit, "
            "not a decentralized blockchain."
        ),
    }