# FinSight AI — Financial Document Intelligence

A single-folder Windows-friendly MVP using **FastAPI + Streamlit + SQLite**.
It includes local account registration/login and combines document upload/management, PDF/DOCX parsing, financial fact extraction,
manual review, deterministic ratio calculations, period comparison, evidence lookup,
charts and a local tamper-evident audit hash chain.

## Included modules

1. **Overview** — document inventory and processing status.
2. **Upload & Process** — PDF/DOCX upload with entity, period, currency and document type.
3. **Extraction Review** — extracted financial facts, source page/row evidence, correction and review status.
4. **Financial Analysis** — reviewed KPI cards, ratios and charts.
5. **Period Comparison** — compare reviewed facts across multiple reports.
6. **Document Assistant** — keyword retrieval of page-grounded evidence.
7. **Blockchain Audit** — verify the local SHA-256 hash chain.

## Windows 11 setup

Use Python 3.11 or newer. Open this folder in VS Code, then run:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Terminal 1:

```powershell
uvicorn backend.main:app --reload
```

Terminal 2:

```powershell
.venv\Scripts\Activate.ps1
streamlit run frontend/app.py
```

Open `http://localhost:8501`. API docs: `http://127.0.0.1:8000/docs`.

After dependencies are installed, `start_windows.bat` can start both services.

## Data and safety notes

- SQLite database and uploaded files are stored under `backend/data/`.
- Extracted values are heuristic candidates. Verify them against the source before relying on them.
- Scale, currency and accounting definitions must be checked by a human; the parser does not reliably infer every statement header or unit.
- Scanned-PDF OCR requires Tesseract OCR installed and available on PATH. OCR failure is not silently treated as successful extraction.
- Current Document Assistant is keyword evidence retrieval, **not** a full LLM-powered RAG assistant.
- Audit is a local hash-chain integrity mechanism, **not** a decentralized blockchain network.
- Authentication: local registration/login is included. This is an internship prototype; per-user document authorization, rate limiting, encryption at rest, admin controls and cloud deployment are not production-ready. Do not use confidential production financial documents.
- The system is decision support/education only; it does not provide investment, lending, audit or accounting advice.

## Tests

```powershell
python -m pytest -q
```
