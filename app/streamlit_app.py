"""Écran de démo et formulaire de retour des familles (bloc D, Antoine).

Lancer : uv run streamlit run app/streamlit_app.py
- Formulaire du QR code (page d'accueil) : <base>?story_id=<id>&chapter=<n>
  (même adresse que storyletter.letter.feedback_url, base = FEEDBACK_BASE_URL).
- Écran de démo pour le projecteur : <base>/demo?story_id=<id>&chapter=<n>
"""

import sys
from pathlib import Path

import streamlit as st

APP = Path(__file__).resolve().parent
for chemin in (APP, APP.parent / "src"):  # marche aussi sans `uv sync`
    if str(chemin) not in sys.path:
        sys.path.insert(0, str(chemin))

pages = [
    st.Page("vues/retour.py", title="Et ensuite ?", icon="✉️", default=True),
    st.Page("vues/demo.py", title="Coulisses (démo)", icon="🔍", url_path="demo"),
]
st.navigation(pages, position="sidebar").run()
