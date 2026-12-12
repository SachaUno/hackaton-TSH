"""Formulaire de retour de l'enfant, ouvert par le QR code de la lettre.

Adresse : <base>?story_id=<id>&chapter=<n>, n = chapitre de la lettre qu'on vient de lire.
L'envoi lance la génération du chapitre n + 1 (generation.lancer_generation).
"""

from __future__ import annotations

import streamlit as st

from adapter import hero_name, options_apres
from generation import lancer_generation, mode

st.markdown(
    """
<style>
html, body, [class*="css"] { font-size: 20px; }
h1 { font-size: 2.1rem !important; }
div[role="radiogroup"] label p { font-size: 1.3rem !important; }
.stFormSubmitButton button { font-size: 1.4rem; padding: .6rem 1.4rem; width: 100%; }
</style>
""",
    unsafe_allow_html=True,
)

AVIS = {"😴 trop facile": "trop_facile", "😀 parfait": "parfait", "🥵 trop dur": "trop_dur"}

qp = st.query_params
story_id = qp.get("story_id") or qp.get("story") or "leo"
try:
    chapter = int(qp.get("chapter", "4"))
except ValueError:
    chapter = 4

prenom = hero_name(story_id)
options = options_apres(story_id, chapter) or ["Première idée de la lettre", "Deuxième idée de la lettre"]

st.title(f"✉️ {prenom}, que va-t-il se passer ensuite ?")
st.caption(f"Après le chapitre {chapter}.")

if st.session_state.get("envoye") == (story_id, chapter):
    r = st.session_state["resultat"]
    st.success(f"Merci {prenom} ! Le chapitre {r['chapitre']} est en cours d'écriture.")
    st.page_link("vues/demo.py", label="Voir les coulisses de l'écriture", icon="🔍",
                 query_params={"story_id": story_id, "chapter": r["chapitre"]})
    if mode() == "factice":
        st.caption("Mode factice : la génération est simulée, sans appel d'IA.")
    st.stop()

with st.form("retour"):
    libelles = [f"{i}. {o}" for i, o in enumerate(options, start=1)]
    choix = st.radio("Quelle suite choisis-tu ?", libelles + ["J'ai une autre idée"], index=None)
    idee = st.text_area("Ton idée (si tu veux)", placeholder=f"Et si {prenom}…", max_chars=500)
    avis = st.radio("Ce chapitre était…", list(AVIS), index=1, horizontal=True)
    envoyer = st.form_submit_button("Envoyer ma lettre ✉️")

if envoyer:
    if choix is None and not idee.strip():
        st.error("Choisis une suite ou écris ton idée.")
        st.stop()
    option_index = libelles.index(choix) + 1 if choix in libelles else None
    try:
        resultat = lancer_generation(story_id, chapter + 1, option_index, idee.strip() or None, AVIS[avis])
    except Exception as exc:  # la démo ne doit pas planter devant le jury
        st.error(f"La génération n'a pas pu démarrer : {exc}")
        st.stop()
    st.session_state.update(envoye=(story_id, chapter), resultat=resultat)
    st.rerun()
