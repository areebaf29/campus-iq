"""Streamlit presentation helpers. No retrieval or model logic lives here.

The visual rules are deliberate: white, near-black and grey, one accent used for
the step numbers and a thin rule under the header. Thin borders and even padding
carry the structure, so there are no shadows, gradients or icons.
"""
from __future__ import annotations

import html

import streamlit as st

BRAND = "EDGEWISE"
PRODUCT = "CampusIQ"
TAGLINE = (
    "Ask your own documents anything. The model runs on this machine, "
    "and nothing you upload leaves it."
)

ACCENT = "#9c4a2f"
INK = "#111111"
MUTED = "#6b6b6b"
HAIRLINE = "#e2e2e2"

CSS = f"""
<style>
  .block-container {{padding-top: 2rem; max-width: 1060px;}}

  .brandbar {{border-bottom: 2px solid {ACCENT}; padding-bottom: .9rem; margin-bottom: 1.4rem;}}
  .brandbar .brand {{display:block; font-size:.68rem; letter-spacing:.24em; text-transform:uppercase;
                     color:#8a8a8a; font-weight:700; margin-bottom:.3rem;}}
  .brandbar .product {{display:block; font-family:Georgia,"Times New Roman",serif; font-size:2.05rem;
                       font-weight:600; color:{INK}; line-height:1.15; letter-spacing:-.01em;}}
  .brandbar .tag {{display:block; margin-top:.4rem; font-size:.9rem; color:{MUTED};
                   white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}}

  .step {{display:flex; align-items:baseline; gap:.55rem; font-family:Georgia,"Times New Roman",serif;
          font-size:1.12rem; font-weight:600; color:{INK};}}
  .step .num {{color:{ACCENT}; font-size:1rem; font-weight:700;}}
  .step-sub {{font-size:.82rem; color:{MUTED}; margin:.25rem 0 .95rem;}}
  .gap {{height:1.05rem;}}

  .notice {{font-size:.82rem; color:{MUTED}; border-left:2px solid {ACCENT}; padding:.1rem 0 .1rem .7rem;
             margin:0 0 .9rem;}}

  .row {{display:flex; margin:0 0 .85rem;}}
  .row.right {{justify-content:flex-end;}}
  .bubble {{border-radius:10px; padding:.62rem .9rem; font-size:.95rem; line-height:1.55;}}
  .bubble-user {{background:#f7ece7; border:1px solid #eedfd7; color:{INK}; max-width:70%;}}
  .bubble-answer {{background:#f5f5f5; border:1px solid #ececec; color:{INK}; max-width:82%;}}
  .bubble-answer .meta {{font-size:.76rem; color:{MUTED}; margin-top:.55rem; padding-top:.45rem;
                         border-top:1px solid #e6e6e6;}}
  .filecard {{display:flex; align-items:center; gap:.6rem; border:1px solid #e6e6e6; background:#fafafa;
              border-radius:8px; padding:.5rem .75rem; font-size:.82rem; color:{INK};
              max-width:420px; margin:0 0 1rem;}}
  .filecard .name {{font-weight:600;}}
  .filecard .fmeta {{color:{MUTED};}}
  .empty {{color:#8a8a8a; font-size:.95rem; text-align:center; padding:10rem 0 0;}}
  .note-line {{font-size:.82rem; color:{MUTED}; margin:.1rem 0 .9rem;}}
  .answer {{font-size:.95rem; line-height:1.6; color:{INK}; margin:0;}}
  .meta {{font-size:.8rem; color:{MUTED}; margin-top:.6rem; padding-top:.55rem;
          border-top:1px solid #f0f0f0;}}
  .meta .sep {{color:#c9c9c9; margin:0 .4rem;}}
  .cite {{font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:.78rem; background:#f4f4f4;
          color:{INK}; padding:.08rem .38rem; border-radius:3px;}}
</style>
"""


def header() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(
        f"""<div class="brandbar">
              <span class="brand">{BRAND}</span>
              <span class="product">{PRODUCT}</span>
              <span class="tag">{TAGLINE}</span>
            </div>""",
        unsafe_allow_html=True,
    )


def gap() -> None:
    st.markdown('<div class="gap"></div>', unsafe_allow_html=True)


def step_heading(number: str, title: str, sub: str = "") -> None:
    st.markdown(
        f'<div class="step"><span class="num">{html.escape(number)}</span>'
        f"<span>{html.escape(title)}</span></div>",
        unsafe_allow_html=True,
    )
    if sub:
        st.markdown(f'<div class="step-sub">{html.escape(sub)}</div>', unsafe_allow_html=True)


def empty_state(text: str) -> None:
    """One short line in the middle of an empty thread."""
    st.markdown(f'<div class="empty">{html.escape(text)}</div>', unsafe_allow_html=True)


def question(text: str) -> None:
    """The user's question, right aligned in a softly tinted bubble."""
    st.markdown(
        f'<div class="row right"><div class="bubble bubble-user">{html.escape(text)}</div></div>',
        unsafe_allow_html=True,
    )


def file_card(name: str, pages: int, chunks: int) -> None:
    """The attached document, as a small file row at the top of the thread."""
    st.markdown(
        f'<div class="filecard"><span class="name">{html.escape(name)}</span>'
        f'<span class="fmeta">{pages} pages · {chunks} chunks</span></div>',
        unsafe_allow_html=True,
    )


def note(text: str) -> None:
    """A short grey line in the thread, used for document state, not for answers."""
    st.markdown(f'<div class="note-line">{html.escape(text)}</div>', unsafe_allow_html=True)


def notice(text: str) -> None:
    """One short line, used only when something the user needs is missing."""
    st.markdown(f'<div class="notice">{html.escape(text)}</div>', unsafe_allow_html=True)


def render_answer(result) -> None:
    """The answer in a light grey bubble, with the citation and timings inside its foot."""
    parts: list[str] = []
    if result.abstained:
        parts.append("no answer given: evidence not sufficient")
    elif result.citations.valid_pages:
        pages = ", ".join(f"p.{p}" for p in result.citations.valid_pages)
        parts.append(f"cited {pages}")
    parts.append(f"{result.latency_seconds:.2f} s")
    parts.append(f"{result.peak_memory_mb:.0f} MB peak")
    parts.append(f"retrieval score {result.top_score:.3f}")
    meta = '<span class="sep">·</span>'.join(html.escape(p) for p in parts)
    st.markdown(
        f'<div class="row"><div class="bubble bubble-answer">'
        f'<div class="answer">{html.escape(result.answer)}</div>'
        f'<div class="meta">{meta}</div></div></div>',
        unsafe_allow_html=True,
    )

    if result.citations.invalid_pages:
        note(
            "This answer cited page(s) that were not in the retrieved evidence: "
            + ", ".join(str(p) for p in result.citations.invalid_pages)
        )

    with st.expander(f"Supporting passages ({len(result.retrieved)})", expanded=False):
        for index, item in enumerate(result.retrieved, start=1):
            st.markdown(
                f"**S{index} · page {item.chunk.page} · similarity {item.score:.3f}**"
            )
            st.caption(item.chunk.text[:1200] + ("..." if len(item.chunk.text) > 1200 else ""))
