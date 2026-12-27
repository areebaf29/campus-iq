"""CampusIQ entry point.

`streamlit run app.py` opens the chat; the Evaluation views sit beside it in the
sidebar. Both read the same local result files.
"""
from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="CampusIQ · EDGEWISE", layout="wide")

chat = st.Page("chat.py", title="Chat", default=True)
evaluation = st.Page("pages/2_Evaluation.py", title="Evaluation")

st.navigation([chat, evaluation]).run()
