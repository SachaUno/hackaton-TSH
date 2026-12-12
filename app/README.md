# Écran de démo et formulaire de retour (bloc D)

## Lancer

```bash
pip install -r app/requirements.txt
streamlit run app/demo.py
```

- Écran de démo : http://localhost:8501/?story_id=leo&chapter=4
- Formulaire du QR code : http://localhost:8501/retour?story_id=leo&chapter=4
- QR code d'une lettre : `RETOUR_BASE_URL=http://<ip-du-portable>:8501 python app/qr.py leo 4 qr.png`

Sur projecteur, repliez la barre latérale (`<<`) une fois la génération choisie.

## Modes

- **Rejeu** (sécurité démo) : ▶ rejoue une génération enregistrée, ⏸ met en pause, ⏭ montre l'état final. Vitesse réglable.
- **Direct** : relit le fichier toutes les 0,5 s pendant que la boucle du bloc C l'écrit.

## Génération du chapitre suivant

Le formulaire appelle `generation.lancer_generation()`, seul point d'appel vers le bloc C.

- `GENERATION_MODE=factice` (défaut) : simule la boucle en ~20 s et écrit `app/.factice/stories/<id>/chapitre-NN.json`.
- `GENERATION_MODE=reel` + `GENERATION_CMD="python -m ... --story {story_id} --chapter {chapter} --retour {retour}"` : lance la commande du bloc C en arrière-plan. `{retour}` est le JSON du retour de l'enfant (`choix_id`, `choix_label`, `idee`, `avis`), enregistré dans `app/.retours/`.

## Données lues

Ordre de recherche : `data/stories/<id>/chapitre-NN.json` (ou `DATA_DIR`), puis `app/.factice/`, puis `app/fixtures/` (exemple Léo ch. 4).
Si le format du bloc C diffère, seule `adapter.normalise()` est à modifier. Format attendu aujourd'hui (voir `fixtures/stories/leo/chapitre-04.json`) :

```json
{
  "story_id": "leo", "chapter": 4, "title": "…",
  "hero": {"name": "Léo", "age": 8, "level": "CE2"},
  "child_choice": "…", "status": "running | done",
  "thresholds": {"average": 4, "min": 3, "max_iterations": 3},
  "events": [{"t": 0.0, "agent": "scenariste", "iteration": 1, "message": "…",
              "cost": {"input_tokens": 0, "output_tokens": 0, "images": 0, "calls": 1, "eur": 0.0}}],
  "iterations": [{"n": 1, "scores": {"envie": 3, "choix": 4, "coherence": 2, "niveau": 4, "age": 5, "heros": 4},
                  "remarks": {"envie": "…"}, "agents": ["scenariste", "redacteur"]}],
  "options": [{"id": 1, "label": "…"}, {"id": 2, "label": "…"}]
}
```

Agents reconnus : `scenariste`, `redacteur`, `adaptateur`, `dessinateur`, `relecteur`, `gestionnaire`.
La moyenne est pondérée (envie et cohérence comptent double) ; validé si moyenne ≥ seuil et aucun critère sous le minimum.
