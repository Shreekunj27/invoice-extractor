# 🧾 Invoice-to-JSON Data Extractor & Validator

An Accounts Payable automation tool that parses invoices locally (PDF, PNG, JPG, TXT, or pasted text), extracts structured fields into a strict Pydantic JSON schema using Gemini, runs deterministic rule-based validation to flag arithmetic/date/missing-field errors, and provides a side-by-side human-in-the-loop review UI with inline editing and CSV export.

**Live App:** [https://invoice-extractor-56vppeau74fxhaqx7pjpn6.streamlit.app](https://invoice-extractor-56vppeau74fxhaqx7pjpn6.streamlit.app)

---

## Key Results (Measured Benchmark)

Evaluated via `python scripts/evaluate.py` on **15 varied sample invoices** across **5 distinct layouts** (including 4 deliberately rigged total mismatches and 1 missing-field edge case):

* **Overall Field-Level Accuracy:** **100.0%** (90 / 90 fields across 5 layouts)
* **Rule-Based Validator Recall (Rigged Errors):** **5 / 5 (100.0%)** caught
* **Clean Invoice Pass Rate:** **10 / 10 (100.0%)** valid (0 false positives)

| Layout | Format | Fields Correct | Accuracy |
| :--- | :---: | :---: | :---: |
| Corporate Classic | PDF | 18 / 18 | 100.0% |
| Minimalist Modern | PDF | 18 / 18 | 100.0% |
| Thermal POS Receipt | PNG | 18 / 18 | 100.0% |
| Freelancer Bill | PNG | 18 / 18 | 100.0% |
| Plain-Text / Email | TXT | 18 / 18 | 100.0% |

| Field | vendor | invoice_number | date | line_items | tax | total |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Accuracy** | 100.0% (15/15) | 100.0% (15/15) | 100.0% (15/15) | 100.0% (15/15) | 100.0% (15/15) | 100.0% (15/15) |

---

## Architecture & Engineering Decisions

```text
Upload (PDF/PNG/JPG/TXT) or Paste Text
        │
        ▼
[1] Local Parser (src/parser.py)
    • Enforces 5 MB file limit, extension allowlist, Pillow image integrity check, 20k char cap
    • Extracts PDF text locally via pypdf before any API call
        │
        ▼
[2] Structured LLM Extractor (src/extractor.py + src/schemas.py)
    • Gemini (`gemini-3.5-flash-lite`) with `temperature=0.0` and strict Pydantic `response_schema`
    • Explicitly forbidden from recalculating totals or inventing missing fields
        │
        ▼
[3] Deterministic Rule-Based Validator (src/validator.py)
    • Independently verifies `sum(line_items) + tax == total` (±0.01 float tolerance)
    • Validates ISO date (`YYYY-MM-DD`), line-item math, missing fields, and assigns High/Medium/Low confidence
        │
        ▼
[4] Side-by-Side Review UI (app.py)
    • Original document beside extracted fields, mismatch alerts, inline editing with instant re-validation, and CSV export
```

### Why This Tech Stack?
* **Python 3.10+:** Native ecosystem for GenAI SDKs, PDF/image parsing, `pandas` CSV export, and required for Pydantic v2.
* **Pydantic v2 (`schemas.py`):** Enforces typed JSON contracts at runtime so malformed LLM responses never reach downstream validation or export.
* **Separation of Concerns (LLM vs. Deterministic Code):** LLMs excel at unstructured document parsing but are unreliable at arithmetic. Isolating math and date checks inside pure Python (`validator.py`) guarantees 100% deterministic error flagging.
* **Streamlit (`app.py`):** Fastest path to a responsive side-by-side review interface with interactive table editing (`st.data_editor`) and one-click CSV downloads.

---

## Security & Safety Controls
* **Secret Isolation:** API keys are stored in `.env` (locally) and `st.secrets` (Streamlit Cloud). `.env` and `.streamlit/secrets.toml` are excluded via `.gitignore`; `.env.example` provides a safe template.
* **Input Guardrails:** `src/parser.py` enforces a 5 MB upload cap, strict file-extension allowlist, Pillow image verification, and text length truncation.
* **Prompt-Injection Defense:** Untrusted document text is delimited inside explicit `--- BEGIN INVOICE ---` boundaries with a system instruction to ignore embedded commands.

---

## Local Setup & Commands

```bash
# 1. Clone and enter repo
git clone https://github.com/Shreekunj27/invoice-extractor.git
cd invoice-extractor

# 2. Create virtual environment and install dependencies
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Configure environment variables
cp .env.example .env
# Add your GEMINI_API_KEY inside .env

# 4. (Optional) Regenerate 15 sample invoices & run benchmark
python scripts/generate_samples.py
python scripts/evaluate.py

# 5. Launch the web app
streamlit run app.py
```
