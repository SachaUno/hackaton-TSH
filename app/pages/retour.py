"""Formulaire de retour de l'enfant, ouvert par le QR code de la lettre.

Adresse : <BASE_URL>/retour?story_id=leo&chapter=4
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from adapter import charger  # noqa: E402
from generation import lancer_generation, mode  # noqa: E402

st.set_page_config(page_title="Et ensuite ?", page_icon="✉️", layout="centered")
st.markdown(
    """
<style>
html, body, [class*="css"] { font-size: 20px; }
h1 { font-size: 2.2rem !important; }
div[role="radiogroup"] label p { font-size: 1.3rem !important; }
.stButton button, .stFormSubmitButton button { font-size: 1.4rem; padding: .6rem 1.4rem; width: 100%; }
</style>
""",
    unsafe_allow_html=True,
)

qp = st.query_params
story_id = qp.get("story_id", "leo")
try:
    chapter = int(qp.get("chapter", "4"))
except ValueError:
    chapter = 4

gen = charger(story_id, chapter)
prenom = (gen.hero.get("name") if gen else None) or story_id.capitalize()
options = gen.options if gen and gen.options else [
    {"id": 1, "label": "Première idée de la lettre"},
    {"id": 2, "label": "Deuxième idée de la lettre"},
]

st.title(f"✉️ {prenom}, que va-t-il se passer ensuite ?")
st.caption(f"Histoire « {story_id} », après le chapitre {chapter}.")

if st.session_state.get("envoye") == (story_id, chapter):
    r = st.session_state["resultat"]
    st.success(f"Merci {prenom} ! Le chapitre {r['chapitre']} est en cours d'écriture.")
    st.balloons()
    st.page_link("demo.py", label="Voir les coulisses de l'écriture", icon="🔍",
                 query_params={"story_id": story_id, "chapter": r["chapitre"]})
    if mode() == "factice":
        st.caption("Mode factice : la génération est simulée.")
    st.stop()

with st.form("retour"):
    labels = [f"{o.get('id', i + 1)}. {o['label']}" for i, o in enumerate(options)]
    choix = st.radio("Quelle suite choisis-tu ?", labels + ["J'ai une autre idée"], index=None)
    idee = st.text_area("Ton idée (si tu veux)", placeholder="Et si Léo…", max_chars=500)
    avis = st.radio(
        "Ce chapitre était…",
        ["😴 trop facile", "😀 parfait", "🥵 trop dur"],
        index=1,
        horizontal=True,
    )
    envoyer = st.form_submit_button("Envoyer ma lettre ✉️")

if envoyer:
    if choix is None and not idee.strip():
        st.error("Choisis une suite ou écris ton idée.")
        st.stop()
    idx = labels.index(choix) if choix in labels else None
    retour = {
        "choix_id": options[idx].get("id", idx + 1) if idx is not None else None,
        "choix_label": options[idx]["label"] if idx is not None else None,
        "idee": idee.strip() or None,
        "avis": avis.split(" ", 1)[1],
    }
    try:
        resultat = lancer_generation(story_id, chapter, retour)
    except Exception as exc:  # la démo ne doit pas planter devant le jury
        st.error(f"La génération n'a pas pu démarrer : {exc}")
        st.stop()
    st.session_state.update(envoye=(story_id, chapter), resultat=resultat)
    st.rerun()
