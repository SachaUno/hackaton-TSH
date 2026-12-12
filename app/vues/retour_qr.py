"""Même formulaire, servi sur /retour : l'adresse imprimée dans le QR code de la lettre
(storyletter.letter.feedback_url). Streamlit ne sert la page d'accueil qu'à la racine."""

from pathlib import Path

_src = Path(__file__).with_name("retour.py")
exec(compile(_src.read_text(encoding="utf-8"), str(_src), "exec"))
