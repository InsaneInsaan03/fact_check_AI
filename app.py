import streamlit as st
import os
from utils.pdf_extractor import extract_text_from_pdf
from utils.claim_extractor import extract_claims
from utils.verifier import verify_claims
from utils.report import render_report

st.set_page_config(
    page_title="FactShield – AI Fact Checker",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Mono:wght@300;400;500&display=swap');

html, body, [class*="css"] { font-family: 'DM Mono', monospace; background-color: #0c0c0f; color: #e8e6e0; }
.stApp { background-color: #0c0c0f; }
h1,h2,h3 { font-family: 'Syne', sans-serif !important; }

.hero-title { font-family:'Syne',sans-serif; font-size:clamp(2.4rem,5vw,4rem); font-weight:800; color:#f0ede6; line-height:1.05; margin-bottom:0.3rem; }
.hero-sub   { font-size:0.85rem; color:#6b6860; letter-spacing:0.08em; text-transform:uppercase; margin-bottom:2.5rem; }
.badge      { display:inline-block; background:#1a1a20; border:1px solid #2a2a32; border-radius:4px; padding:2px 10px; font-size:0.72rem; letter-spacing:0.1em; text-transform:uppercase; color:#8b8880; margin-bottom:1rem; }

.verdict-verified   { background:#0d2b1a; border-left:3px solid #22c55e; padding:12px 16px; border-radius:0 6px 6px 0; margin-bottom:12px; }
.verdict-inaccurate { background:#2b1f0a; border-left:3px solid #f59e0b; padding:12px 16px; border-radius:0 6px 6px 0; margin-bottom:12px; }
.verdict-false      { background:#2b0d0d; border-left:3px solid #ef4444; padding:12px 16px; border-radius:0 6px 6px 0; margin-bottom:12px; }
.verdict-unverified { background:#1a1a20; border-left:3px solid #6b7280; padding:12px 16px; border-radius:0 6px 6px 0; margin-bottom:12px; }

.claim-text  { font-family:'DM Mono',monospace; font-size:0.88rem; color:#d4d0c8; margin-bottom:6px; font-style:italic; }
.meta-row    { font-size:0.76rem; color:#6b6860; margin-top:4px; }
.source-link { color:#60a5fa !important; font-size:0.75rem; }
.score-pill  { display:inline-block; background:#1e1e26; border:1px solid #2e2e3a; border-radius:99px; padding:1px 10px; font-size:0.72rem; margin-left:8px; }
.summary-box { background:#13131a; border:1px solid #222230; border-radius:10px; padding:1.5rem 2rem; margin-bottom:2rem; }
.stat-number { font-family:'Syne',sans-serif; font-size:2rem; font-weight:800; }
.divider     { border:none; border-top:1px solid #1e1e28; margin:2rem 0; }

.stButton > button {
    background:#f0ede6 !important; color:#0c0c0f !important;
    font-family:'Syne',sans-serif !important; font-weight:700 !important;
    font-size:0.9rem !important; border:none !important;
    border-radius:6px !important; padding:0.6rem 2rem !important;
}
.stButton > button:hover { background:#fff !important; transform:translateY(-1px); }
</style>
""", unsafe_allow_html=True)

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown('<div class="badge">🛡️ Powered by Gemini + Google Search Grounding</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-title">FactShield</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-sub">Upload PDF · Gemini extracts claims · Gemini searches & verifies · Get the truth</div>', unsafe_allow_html=True)

# ── API key check ─────────────────────────────────────────────────────────────
try:
    gemini_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
except Exception:
    gemini_key = os.environ.get("GEMINI_API_KEY", "")

if not gemini_key:
    st.error("**`GEMINI_API_KEY` not set.**\n\nGet a free key at https://aistudio.google.com/app/apikey and add it to your Streamlit secrets.")
    st.code('# .streamlit/secrets.toml\nGEMINI_API_KEY = "AIza..."')
    st.stop()

# ── Upload ────────────────────────────────────────────────────────────────────
col_up, col_info = st.columns([2, 1], gap="large")

with col_up:
    uploaded_file = st.file_uploader("Drop your PDF here", type=["pdf"])

with col_info:
    st.markdown("""
<div style="background:#13131a;border:1px solid #1e1e28;border-radius:10px;
            padding:1.2rem 1.5rem;font-size:0.8rem;color:#8b8880;line-height:2;">
<strong style="color:#d4d0c8;font-family:'Syne',sans-serif;">How it works</strong><br><br>
① PDF text extracted (pdfplumber)<br>
② Gemini identifies checkable claims<br>
③ Gemini searches Google live per claim<br>
④ Gemini judges claim vs search results<br>
⑤ Colour-coded report with corrections
</div>
""", unsafe_allow_html=True)

st.markdown('<hr class="divider">', unsafe_allow_html=True)

# ── Run ───────────────────────────────────────────────────────────────────────
if uploaded_file:
    max_claims = st.slider("Max claims to verify", min_value=3, max_value=20, value=10)

    if st.button("🔍  Analyse & Fact-Check"):

        with st.spinner("Extracting text from PDF…"):
            pdf_text = extract_text_from_pdf(uploaded_file)

        if not pdf_text or len(pdf_text.strip()) < 50:
            st.error("Could not extract readable text. Make sure the PDF is not a scanned image-only file.")
            st.stop()

        with st.spinner("Gemini is identifying factual claims…"):
            try:
                claims = extract_claims(pdf_text, gemini_key, max_claims=max_claims)
            except Exception as e:
                st.error(f"Claim extraction failed: {e}")
                st.stop()

        if not claims:
            st.warning("No verifiable factual claims were found in this document.")
            st.stop()

        st.info(f"Found **{len(claims)} claims**. Gemini is now searching Google and verifying each one…")

        progress = st.progress(0, text="Verifying…")
        try:
            results = verify_claims(claims, gemini_key, progress_bar=progress)
        except Exception as e:
            st.error(f"Verification failed: {e}")
            st.stop()
        progress.empty()

        render_report(results)

else:
    st.markdown("""
<div style="text-align:center;padding:3rem 0;color:#3a3a48;">
  <div style="font-size:3rem;margin-bottom:1rem;">📄</div>
  <div style="font-family:'Syne',sans-serif;font-size:1.1rem;color:#4a4a58;">Upload a PDF to begin</div>
  <div style="font-size:0.78rem;margin-top:0.4rem;">Reports · Marketing decks · Research papers · Articles</div>
</div>
""", unsafe_allow_html=True)
