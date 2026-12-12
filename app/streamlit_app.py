"""Demo screen and family feedback form (block D, Antoine).

Run: uv run streamlit run app/streamlit_app.py
Pages planned:
- Generation: pick a story, choice and feedback, run storyletter.pipeline.generate(on_event=...),
  show active agent, iteration, score per iteration, reviewer remarks, cumulative cost.
- Feedback form (opened by the QR code): ?story=<id>&chapter=<n> -> options, free idea, feedback.
"""

import streamlit as st

st.set_page_config(page_title="Lettre-feuilleton", layout="wide")
st.title("Lettre-feuilleton : génération du chapitre suivant")
st.info("À construire (bloc D).")
