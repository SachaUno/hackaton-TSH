"""Écran de démo : suivi d'une génération de chapitre, lisible sur projecteur.

Ouvert par app/streamlit_app.py, adresse <base>/demo?story_id=leo&chapter=4.
"""

from __future__ import annotations

import html
import time

import streamlit as st

from adapter import AGENTS, CRITERES, POIDS, Generation, charger, etat_a, lister

st.set_page_config(page_title="Lettre-feuilleton : coulisses", page_icon="📬", layout="wide")

CSS = """
<style>
html, body, [class*="css"] { font-size: 19px; }
.block-container { padding-top: 2.6rem; padding-bottom: 1rem; max-width: 100%; }
[data-testid="stToolbar"] { display: none; }
h3 { font-size: 1.5rem !important; padding: .6rem 0 .4rem !important; }
h1 { font-size: 2.4rem !important; margin: 0 !important; padding: 0 !important; }
.sous-titre { font-size: 1.3rem; color: #444; margin-bottom: .4rem; }
.agents { display: flex; gap: .5rem; flex-wrap: wrap; margin: .2rem 0 .7rem; }
.agent { padding: .4rem .85rem; border-radius: 999px; background: #eceff3; color: #555;
         font-size: 1.1rem; font-weight: 600; border: 3px solid transparent; }
.agent.fait { background: #dcefe1; color: #1d5e2f; }
.agent.actif { background: #1f4fd1; color: #fff; border-color: #0b2a7a;
               box-shadow: 0 0 0 4px #bcd0ff; }
.message { font-size: 1.3rem; background: #fff8e1; border-left: 8px solid #f2b400;
           padding: .5rem 1rem; border-radius: 6px; margin-bottom: .7rem; }
.kpis { display: grid; grid-template-columns: repeat(5, 1fr); gap: .8rem; margin-bottom: .7rem; }
.kpi { background: #f5f7fa; border-radius: 10px; padding: .4rem .9rem; }
.kpi .v { font-size: clamp(1.3rem, 2.2vw, 2.1rem); white-space: nowrap; font-weight: 800; color: #111; line-height: 1.1; }
.kpi .l { font-size: .85rem; color: #555; text-transform: uppercase; letter-spacing: .04em; }
table.scores { border-collapse: collapse; width: 100%; font-size: 1.15rem; }
table.scores th, table.scores td { padding: .25rem .6rem; border-bottom: 1px solid #ddd; }
table.scores th { text-align: center; background: #f0f2f6; }
table.scores td.c { text-align: center; font-weight: 800; font-size: 1.35rem; width: 13%; }
table.scores td.crit { text-align: left; }
td.verdict-ok, td.verdict-ko { white-space: nowrap; font-size: 1.05rem !important; }
.s1, .s2 { background: #ffd6d6; color: #8a0000; }
.s3 { background: #fff0c2; color: #6b4e00; }
.s4, .s5 { background: #d6f2dc; color: #135c26; }
tr.moy td { border-top: 3px solid #333; font-weight: 800; }
.verdict-ok { color: #135c26; font-weight: 800; }
.verdict-ko { color: #8a0000; font-weight: 800; }
.remarque { font-size: 1.1rem; line-height: 1.35; padding: .4rem .8rem; margin-bottom: .4rem; border-radius: 6px;
            background: #f5f7fa; border-left: 6px solid #999; }
.remarque.r1, .remarque.r2 { border-left-color: #d00; }
.remarque.r3 { border-left-color: #e0a800; }
.remarque.r4, .remarque.r5 { border-left-color: #2a9d4b; }
.journal { font-size: 1rem; color: #333; }
.journal div { padding: .15rem 0; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

NOMS = {k: (nom, ico) for k, nom, ico in AGENTS}


def fr(x: float, d: int = 1) -> str:
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


# ---------- Choix de la génération ----------
dispo = lister()
if not dispo:
    st.error("Aucune génération trouvée (data/stories/ ni app/fixtures/).")
    st.stop()

qp = st.query_params
defaut = next(
    (i for i, (s, c, o) in enumerate(dispo)
     if s == (qp.get("story_id") or qp.get("story")) and str(c) == qp.get("chapter")
     and qp.get("origine", o) == o),
    0,
)
with st.sidebar:
    st.header("Démo")
    choix = st.selectbox(
        "Génération",
        dispo,
        index=defaut,
        format_func=lambda x: f"{x[0].capitalize().replace('Leo', 'Léo')}, chapitre {x[1]} ({x[2]})",
    )
    story_id, chapter, origine = choix
    mode = st.radio("Mode", ["Rejeu", "Direct"], horizontal=True, index=1 if choix[2] == "en cours" else 0,
                    help="Rejeu : rejoue une génération enregistrée (sécurité démo). "
                         "Direct : suit le fichier pendant que la boucle tourne.")
    vitesse = st.select_slider("Vitesse du rejeu", [1, 2, 4, 8, 16], value=4)
    c1, c2, c3 = st.columns(3)
    cle = f"{story_id}-{chapter}-{origine}"
    if st.session_state.get("cle") != cle:
        st.session_state.update(cle=cle, t0=None, pause=0.0)
    if c1.button("▶", help="Rejouer depuis le début", use_container_width=True):
        st.session_state.update(t0=time.time(), pause=None, vitesse=vitesse)
    if c2.button("⏸", help="Pause", use_container_width=True) and st.session_state.t0:
        st.session_state.update(pause=(time.time() - st.session_state.t0) * st.session_state.vitesse, t0=None)
    if c3.button("⏭", help="Aller à la fin", use_container_width=True):
        st.session_state.update(t0=None, pause=1e9)
    st.caption("Raccourci : /demo?story_id=leo&chapter=4 (ajoutez &origine=exemple pour le rejeu de secours)")
    st.caption("Le mode Direct suit une génération lancée depuis le formulaire.")


def instant(gen: Generation) -> float:
    if mode == "Direct":
        return 1e9
    ss = st.session_state
    if ss.t0 is not None:
        t = (time.time() - ss.t0) * ss.vitesse
        if t > gen.duree + 1:
            ss.update(t0=None, pause=t)
        return t
    return ss.pause if ss.pause is not None else 0.0


# ---------- Affichage ----------
def bandeau_agents(etat: dict, gen: Generation) -> str:
    actif = etat["actif"]
    faits = {e.agent for e in etat["evenements"] if actif and e.iteration == actif.iteration}
    fini = gen.status == "done" and actif is not None and actif is gen.events[-1]
    puces = []
    for k, nom, ico in AGENTS:
        cls = "agent"
        if actif and k == actif.agent and not fini:
            cls += " actif"
        elif k in faits or fini:
            cls += " fait"
        puces.append(f'<span class="{cls}">{ico} {nom}</span>')
    return '<div class="agents">' + "".join(puces) + "</div>"


def kpis(etat: dict, gen: Generation) -> str:
    c = etat["cout"]
    it = etat["actif"].iteration if etat["actif"] else 0
    jetons = c["input_tokens"] + c["output_tokens"]
    items = [
        (f"{it} / {gen.thresholds['max_iterations']}", "Itération"),
        (f"{fr(c['eur'], 3)} €", "Coût cumulé"),
        (fr(jetons, 0), "Jetons"),
        (str(int(c["images"])), "Images"),
        (str(int(c["calls"])), "Appels"),
    ]
    return '<div class="kpis">' + "".join(
        f'<div class="kpi"><div class="v">{v}</div><div class="l">{l}</div></div>' for v, l in items
    ) + "</div>"


def table_scores(etat: dict, gen: Generation) -> str:
    its = etat["iterations"]
    if not its:
        return "<p style='font-size:1.3rem;color:#666'>En attente de la première note du relecteur…</p>"
    tete = "".join(f"<th>Itér. {it.n}</th>" for it in its)
    lignes = []
    for k, lib in CRITERES:
        w = POIDS.get(k, 1)
        cells = ""
        for it in its:
            v = it.scores.get(k)
            cells += f'<td class="c s{int(v)}">{int(v)}</td>' if v is not None else "<td class='c'>·</td>"
        poids = " <small>(×2)</small>" if w == 2 else ""
        lignes.append(f'<tr><td class="crit">{html.escape(lib)}{poids}</td>{cells}</tr>')
    moy = "".join(f'<td class="c">{fr(it.average)}</td>' for it in its)
    verd = "".join(
        f'<td class="c {"verdict-ok" if it.passed else "verdict-ko"}">'
        f'{"✅ validé" if it.passed else "↩ reprise"}</td>'
        for it in its
    )
    s = gen.thresholds
    return (
        f'<table class="scores"><tr><th style="text-align:left">Critère (note sur 5)</th>{tete}</tr>'
        + "".join(lignes)
        + f'<tr class="moy"><td class="crit">Moyenne pondérée</td>{moy}</tr>'
        + f'<tr><td class="crit">Seuil : moyenne ≥ {fr(s["average"])}, aucun critère &lt; {s["min"]}</td>{verd}</tr>'
        + "</table>"
    )


def remarques(etat: dict) -> str:
    its = etat["iterations"]
    if not its:
        return ""
    it = its[-1]
    if not it.remarks:
        return f"<h3>Itération {it.n}</h3><p style='font-size:1.2rem'>Remarques détaillées à la fin de la génération.</p>"
    ordre = sorted(CRITERES, key=lambda c: it.scores.get(c[0], 5))
    noms = {k: nom for k, nom, _ in AGENTS}
    blocs = []
    for k, lib in ordre:
        if k not in it.remarks:
            continue
        v = int(it.scores.get(k, 0))
        blocs.append(
            f'<div class="remarque r{v}"><b>{html.escape(lib)} : {v}/5</b>'
            + (f' <small>→ {noms.get(it.targets.get(k), "")}</small>' if it.targets.get(k) else "")
            + f'<br>{html.escape(it.remarks[k])}</div>'
        )
    return f"<h3>Remarques du relecteur, itération {it.n}</h3>" + "".join(blocs)


def journal(etat: dict) -> str:
    lignes = []
    for e in reversed(etat["evenements"][-5:]):
        nom, ico = NOMS.get(e.agent, (e.agent, "•"))
        lignes.append(f"<div><b>{ico} {nom}</b> (itér. {e.iteration}) : {html.escape(e.message)}</div>")
    return '<div class="journal">' + "".join(lignes) + "</div>"


@st.fragment(run_every=0.5)
def ecran() -> None:
    gen = charger(story_id, chapter, origine)
    if gen is None:
        st.warning("Fichier en cours d'écriture, nouvelle lecture…")
        return
    t = instant(gen)
    etat = etat_a(gen, t)
    prenom = gen.hero_name
    st.markdown(f"# 📬 {html.escape(prenom)}, chapitre {gen.chapter}")
    morceaux = [html.escape(gen.title)] if gen.title else []
    if gen.child_choice:
        morceaux.append(f"choix de l'enfant : <b>« {html.escape(gen.child_choice)} »</b>")
    if gen.status == "running":
        morceaux.append("<b style='color:#1f4fd1'>génération en cours…</b>")
    st.markdown(f'<div class="sous-titre">{" · ".join(morceaux)}</div>', unsafe_allow_html=True)
    st.markdown(bandeau_agents(etat, gen), unsafe_allow_html=True)
    if etat["actif"]:
        nom, ico = NOMS.get(etat["actif"].agent, (etat["actif"].agent, "•"))
        st.markdown(f'<div class="message">{ico} <b>{nom}</b> : {html.escape(etat["actif"].message)}</div>',
                    unsafe_allow_html=True)
    else:
        st.markdown('<div class="message">Appuyez sur ▶ pour lancer le rejeu.</div>', unsafe_allow_html=True)
    st.markdown(kpis(etat, gen), unsafe_allow_html=True)
    gauche, droite = st.columns([3, 2], gap="large")
    with gauche:
        st.markdown(table_scores(etat, gen), unsafe_allow_html=True)
        st.markdown("<h3>Journal des agents</h3>" + journal(etat), unsafe_allow_html=True)
    with droite:
        st.markdown(remarques(etat), unsafe_allow_html=True)


ecran()
