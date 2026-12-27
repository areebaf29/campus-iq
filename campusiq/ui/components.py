"""Streamlit presentation helpers. No retrieval or model logic lives here."""
from __future__ import annotations

import streamlit as st

BRAND = "EDGEWISE"
PRODUCT = "CampusIQ"

CSS = """
<style>
  .block-container {padding-top: 2.2rem; max-width: 1080px;}
  .brandbar {display:flex; align-items:baseline; gap:.6rem; border-bottom:1px solid #e2e2e2; padding-bottom:.6rem; margin-bottom:1.1rem;}
  .brandbar .brand {font-size:.78rem; letter-spacing:.22em; color:#6b6b6b; font-weight:700;}
  .brandbar .product {font-family:Georgia,serif; font-size:1.6rem; font-weight:600; color:#111111;}
  .brandbar .tag {margin-left:auto; font-size:.8rem; color:#6b6b6b;}
  .pill {display:inline-block; padding:.15rem .55rem; border-radius:999px; font-size:.72rem; font-weight:600;}
  .pill-on {background:#f4ece8; color:#9c4a2f;}
  .pill-off {background:#f2f2f2; color:#6b6b6b;}
  .cite {font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:.78rem; background:#f4f4f4;
         color:#111111; padding:.08rem .38rem; border-radius:4px; margin-left:.25rem;}
  .evidence-head {font-size:.78rem; text-transform:uppercase; letter-spacing:.12em; color:#6b6b6b;}
  .metricline {font-size:.8rem; color:#6b6b6b;}
</style>
"""


def header() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(
        f"""<div class="brandbar">
              <span class="brand">{BRAND}</span>
              <span class="product">{PRODUCT}</span>
              <span class="tag">Private document intelligence, running on this machine</span>
            </div>""",
        unsafe_allow_html=True,
    )


def status_pill(label: str, ok: bool) -> str:
    css = "pill-on" if ok else "pill-off"
    text = "online" if ok else "unavailable"
    return f'<span class="pill {css}">{label}: {text}</span>'


def render_answer(result) -> None:
    """Answer, citations and the passages behind them."""
    st.markdown(f"**Answer**")
    st.write(result.answer)

    if result.abstained:
        st.info(f"Abstained from answering. Reason: {result.abstain_reason}.")
    elif result.citations.valid_pages:
        pages = ", ".join(f"p.{p}" for p in result.citations.valid_pages)
        st.markdown(f"**Sources used:** {pages}")
    if result.citations.invalid_pages:
        st.warning(
            "The answer cited page(s) that were not in the retrieved evidence: "
            + ", ".join(str(p) for p in result.citations.invalid_pages)
        )

    with st.expander(f"Supporting passages ({len(result.retrieved)})", expanded=False):
        for index, item in enumerate(result.retrieved, start=1):
            st.markdown(f"**S{index} · page {item.chunk.page} · similarity {item.score:.3f}**")
            st.caption(item.chunk.text[:1200] + ("..." if len(item.chunk.text) > 1200 else ""))

    st.markdown(
        f'<div class="metricline">response {result.latency_seconds:.2f}s · '
        f"peak memory {result.peak_memory_mb:.0f} MB · "
        f"runtime {result.runtime} · top retrieval score {result.top_score:.3f}</div>",
        unsafe_allow_html=True,
    )
