# 🛡️ FactShield — Gemini-Powered PDF Fact Checker

Verify factual claims in any PDF using **Gemini 3.5 Flash's extensive internal knowledge base**.  
Uses smart batch-processing to verify multiple claims in a single API call, bypassing harsh rate limits.

---

## Architecture

```
PDF Upload
    │
    ▼
[pdfplumber] → plain text
    │
    ▼
[Gemini 3.5 Flash]
 → extracts verifiable claims (JSON list)
    │
    ▼  (Batched Request)
[Gemini 3.5 Flash]
 → verifies all claims at once using internal knowledge
 → judges claim vs reality
 → returns: verdict + confidence + explanation + correction
    │
    ▼
[Streamlit UI]
 → colour-coded cards, filter by verdict, CSV export
```

### Why this architecture is highly optimized

With **Batch Verification**, FactShield:
- Packages all extracted claims into a single massive prompt.
- Sends 1 API call instead of 20 (avoids `429 Too Many Requests`).
- Maximizes the generous context window of Gemini 3.5 Flash.
- Includes a smart fallback to process claims individually if the batch fails.

Result: Lightning fast verifications, zero rate-limit errors, and seamless operation on the free tier.

---

## Verdicts

| | Verdict | Meaning |
|---|---|---|
| ✅ | Verified | Internal knowledge confirms the claim |
| ⚠️ | Inaccurate | Partially right but outdated / wrong number — correction provided |
| ❌ | False | Knowledge contradicts the claim — correction provided |
| ❓ | Unverifiable | Not enough credible evidence found |

---

## Project Structure

```
factcheck-v3/
├── app.py                        # Streamlit entry point
├── requirements.txt              # Only 3 dependencies
├── .env.example
├── .gitignore
├── sample_trap_document.txt
├── .streamlit/
│   ├── config.toml
│   └── secrets.toml.example
└── utils/
    ├── __init__.py
    ├── pdf_extractor.py          # pdfplumber → text
    ├── claim_extractor.py        # Gemini → claims list
    ├── verifier.py               # Gemini 3.5 Flash Batch Verifier
    └── report.py                 # Streamlit UI
```

---

## Local Setup

```bash
git clone https://github.com/YOUR_USERNAME/factcheck-v3.git
cd factcheck-v3

python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# Edit secrets.toml → add your Gemini key

streamlit run app.py
```

### Get a free Gemini API key

1. Visit https://aistudio.google.com/app/apikey
2. Sign in with Google → "Create API key"
3. Free tier: **15 requests/min**, 1 million tokens/day — no credit card needed

---

## Deploy to Streamlit Cloud

```bash
git init && git add . && git commit -m "init"
git remote add origin https://github.com/YOU/factcheck-v3.git
git push -u origin main
```

1. Go to https://share.streamlit.io → **New app**
2. Select repo / branch `main` / file `app.py`
3. **Advanced settings → Secrets:**
```toml
GEMINI_API_KEY = "AIza..."
```
4. Click **Deploy** → live in ~60 seconds

---

## Dependencies

| Package | Purpose |
|---|---|
| `streamlit` | Web UI + deployment |
| `google-generativeai` | Gemini API |
| `pdfplumber` | PDF text extraction |

**Total: 3 packages. 1 API key. $0 cost.**

---

## Testing with the Trap Document

Convert `sample_trap_document.txt` to PDF (paste into Google Docs → Download as PDF).

Expected results:

| Claim | Expected |
|---|---|
| "AI market worth $500 billion in 2023" | ❌ False |
| "Elon Musk remains CEO of OpenAI" | ❌ False |
| "Claude is made by Google DeepMind" | ❌ False |
| "Sam Altman fired November **2024**" | ⚠️ Inaccurate (was 2023) |
| "iPhone first released in 2007" | ✅ Verified |
| "GPT-4 released March 2023" | ✅ Verified |

---

## Rate Limits (Free Tier)

Gemini 3.5 Flash free tier: 15 requests/min.  
Because FactShield uses **Batch Verification**, a 20-claim document uses just **2 API calls** (1 to extract, 1 to verify), bypassing the 15 RPM limit entirely!
