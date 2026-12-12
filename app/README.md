# Écran de démo et formulaire de retour (bloc D)

## Lancer

```bash
uv run streamlit run app/streamlit_app.py
```

- Formulaire du QR code : `http://<hôte>:8501/retour?story_id=leo&chapter=4` (aussi à la racine). C'est l'adresse que produit `storyletter.letter.feedback_url()` : réglez `RETOUR_BASE_URL=http://<ip-du-portable>:8501` avant d'imprimer la lettre.
- Écran de démo (projecteur) : `http://<hôte>:8501/demo?story_id=leo&chapter=4`. Ajoutez `&origine=exemple` pour le rejeu de secours (exemple livré avec l'app, jamais écrasé). Repliez la barre latérale (`<<`) une fois la génération choisie.

## Écran de démo

- **Rejeu** (sécurité démo) : ▶ rejoue une génération enregistrée, ⏸ pause, ⏭ état final, vitesse réglable. La chronologie est rebâtie à partir des durées des appels (`CostEntry.duration_s`).
- **Direct** : suit une génération lancée depuis le formulaire, relue toutes les 0,5 s. Les 6 notes de chaque itération s'affichent dès que la boucle a enregistré l'itération.

## Génération du chapitre suivant

Le formulaire appelle `generation.lancer_generation()`, seul point d'appel vers le bloc C. Elle tourne en arrière-plan et écrit sa progression (les `on_event` de la boucle) dans `app/.runs/<id>-<n>.json`.

- `GENERATION_MODE=factice` (défaut) : rejoue l'exemple Léo ch. 4 en ~20 s, sans appel d'IA, et écrit le résultat dans `app/.factice/`.
- `GENERATION_MODE=reel` : appelle `storyletter.pipeline.generate()`. Le résultat va dans `data/stories/<id>/chapters/<n>.json`. `GENERATION_STUBS` choisit les remplaçants du bloc C : `fallback` (défaut, remplace les agents pas encore écrits), `real`, ou `offline` (aucun appel d'IA).

## Données lues

`GenerationResult` de `storyletter.models`, cherché dans `data/stories/<id>/chapters/<n>.json`, puis `app/.factice/`, puis `app/fixtures/` (exemple Léo ch. 4 en 3 itérations, même texte que l'exemple de la lettre). Le prénom vient de `story.json`. Toute la conversion est dans `adapter.py`.
