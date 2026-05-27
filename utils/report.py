import streamlit as st
import csv, io

VERDICT_EMOJI = {"Verified": "✅", "Inaccurate": "⚠️", "False": "❌", "Unverifiable": "❓"}
VERDICT_CSS   = {"Verified": "verdict-verified", "Inaccurate": "verdict-inaccurate", "False": "verdict-false", "Unverifiable": "verdict-unverified"}
VERDICT_COLOR = {"Verified": "#22c55e", "Inaccurate": "#f59e0b", "False": "#ef4444", "Unverifiable": "#6b7280"}


def _summary(results):
    counts = {"Verified": 0, "Inaccurate": 0, "False": 0, "Unverifiable": 0}
    for r in results:
        counts[r.get("verdict", "Unverifiable")] += 1
    total = len(results)

    st.markdown('<div class="summary-box">', unsafe_allow_html=True)
    st.markdown('<div style="font-family:\'Syne\',sans-serif;font-size:1rem;font-weight:700;color:#f0ede6;margin-bottom:1.2rem;">REPORT SUMMARY</div>', unsafe_allow_html=True)

    for col, label in zip(st.columns(4), ["Verified", "Inaccurate", "False", "Unverifiable"]):
        with col:
            pct = round(counts[label] / total * 100) if total else 0
            st.markdown(f"""
<div style="text-align:center;">
  <div class="stat-number" style="color:{VERDICT_COLOR[label]};">{counts[label]}</div>
  <div style="font-size:0.72rem;color:#6b6860;text-transform:uppercase;letter-spacing:0.08em;margin-top:2px;">{VERDICT_EMOJI[label]} {label}</div>
  <div style="font-size:0.68rem;color:#3a3a48;margin-top:2px;">{pct}% of claims</div>
</div>""", unsafe_allow_html=True)

    st.markdown("</div>", unsafe_allow_html=True)


def render_report(results: list[dict]):
    if not results:
        st.warning("No results to display.")
        return

    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    st.markdown('<div style="font-family:\'Syne\',sans-serif;font-size:1.4rem;font-weight:700;color:#f0ede6;margin-bottom:1.5rem;">Fact-Check Report</div>', unsafe_allow_html=True)

    _summary(results)

    selected = st.radio(
        "Filter",
        ["All", "✅ Verified", "⚠️ Inaccurate", "❌ False", "❓ Unverifiable"],
        horizontal=True, label_visibility="collapsed",
    )
    fmap = {"All": None, "✅ Verified": "Verified", "⚠️ Inaccurate": "Inaccurate", "❌ False": "False", "❓ Unverifiable": "Unverifiable"}
    active = fmap[selected]

    st.markdown('<hr class="divider">', unsafe_allow_html=True)

    shown = 0
    for i, r in enumerate(results):
        verdict = r.get("verdict", "Unverifiable")
        if active and verdict != active:
            continue
        shown += 1

        css   = VERDICT_CSS.get(verdict, "verdict-unverified")
        emoji = VERDICT_EMOJI.get(verdict, "❓")
        color = VERDICT_COLOR.get(verdict, "#6b7280")

        st.markdown(f"""
<div class="{css}">
  <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">
    <span style="font-size:1.1rem;">{emoji}</span>
    <span style="font-family:'Syne',sans-serif;font-weight:700;color:{color};font-size:0.85rem;text-transform:uppercase;letter-spacing:0.06em;">{verdict}</span>
    <span class="score-pill">Confidence: {r.get('confidence', 0)}%</span>
    <span style="color:#3a3a48;font-size:0.72rem;margin-left:auto;">#{i+1}</span>
  </div>
  <div class="claim-text">"{r.get('claim', '')}"</div>
  <div style="font-size:0.82rem;color:#b0aca4;margin-top:8px;line-height:1.6;">{r.get('explanation', '')}</div>
""", unsafe_allow_html=True)

        if r.get("corrected_fact"):
            st.markdown(f"""
  <div style="background:#0d1f2d;border:1px solid #1a3a52;border-radius:4px;padding:8px 12px;margin-top:8px;font-size:0.8rem;color:#7dd3fc;">
    <strong style="color:#93c5fd;">✏️ Correction:</strong> {r['corrected_fact']}
  </div>""", unsafe_allow_html=True)

        sources = r.get("sources", [])
        if sources:
            links = " &nbsp;·&nbsp; ".join(
                f'<a class="source-link" href="{s}" target="_blank">{s[:60]}{"…" if len(s)>60 else ""}</a>'
                for s in sources
            )
            st.markdown(f'<div class="meta-row" style="margin-top:10px;">🔗 {links}</div>', unsafe_allow_html=True)

        st.markdown("</div>", unsafe_allow_html=True)

    if shown == 0:
        st.info("No claims match this filter.")

    st.markdown('<hr class="divider">', unsafe_allow_html=True)

    # CSV download
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["claim", "verdict", "confidence", "explanation", "corrected_fact", "sources"])
    w.writeheader()
    for r in results:
        w.writerow({
            "claim": r.get("claim", ""),
            "verdict": r.get("verdict", ""),
            "confidence": r.get("confidence", ""),
            "explanation": r.get("explanation", ""),
            "corrected_fact": r.get("corrected_fact") or "",
            "sources": " | ".join(r.get("sources", [])),
        })
    st.download_button("⬇️  Download report as CSV", data=buf.getvalue(), file_name="factcheck_report.csv", mime="text/csv")
