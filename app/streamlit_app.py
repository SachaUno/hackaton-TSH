"""Écran de démo et formulaire de retour des familles (bloc D, Antoine).

Lancer : uv run streamlit run app/streamlit_app.py
- Formulaire du QR code : <base>/retour?story_id=<id>&chapter=<n> (adresse de
  storyletter.letter.feedback_url, base = RETOUR_BASE_URL), aussi à la racine.
- Écran de démo pour le projecteur : <base>/demo?story_id=<id>&chapter=<n>
"""

import sys
from pathlib import Path

import streamlit as st

APP = Path(__file__).resolve().parent
for chemin in (APP, APP.parent / "src"):  # marche aussi sans `uv sync`
    if str(chemin) not in sys.path:
        sys.path.insert(0, str(chemin))

# Le formulaire est la page d'accueil. Il répond aussi sur /retour, l'adresse imprimée
# dans le QR code de la lettre (storyletter.letter.feedback_url) : page cachée du menu.
pages = [
    st.Page("vues/retour.py", title="Et ensuite ?", icon="✉️", default=True, url_path="accueil"),
    st.Page("vues/demo.py", title="Coulisses (démo)", icon="🔍", url_path="demo"),
]
qr = st.Page("vues/retour_qr.py", title="Et ensuite ?", icon="✉️", url_path="retour")
page = st.navigation(pages + [qr], position="hidden")
with st.sidebar:
    for p in pages:
        st.page_link(p)
page.run()
