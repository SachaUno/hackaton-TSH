# Hackathon TSH : la lettre dont l'enfant est le héros

Défi G2M Solutions, hackathon Hypersphere « AI Agents for Good », 12 décembre 2026, The Social Hub Toulouse.

Un workflow d'agents IA qui génère le chapitre suivant d'un feuilleton illustré, texte et illustrations, à partir du choix de l'enfant. Le résultat est une lettre A4 prête à imprimer.

## Lancer le projet

Il faut [uv](https://docs.astral.sh/uv/).

1. Installez les dépendances :

   ```bash
   uv sync
   uv run python -m spacy download fr_core_news_sm
   ./scripts/download_manulex.sh
   ```

2. Copiez le fichier d'exemple, puis collez vos clés d'API dans `.env` :

   ```bash
   cp .env.example .env
   ```

   Le fichier `.env` est ignoré par git. Ne mettez jamais de clé d'API ni de secret dans le dépôt.

3. Générez un chapitre en ligne de commande :

   ```bash
   uv run python -m storyletter.pipeline leo 4 --option 1 --feedback trop_dur
   ```

4. Ou lancez l'écran de démo :

   ```bash
   uv run streamlit run app/streamlit_app.py
   ```

## Organisation du code

| Chemin | Rôle | Bloc |
|---|---|---|
| `src/storyletter/models.py` | Format de données commun à tous les agents. À ne changer qu'en prévenant toute l'équipe. | tous |
| `src/storyletter/config.py` | Seuils, modèles, prix, règle d'affinité avec la lecture | tous |
| `src/storyletter/agents/scenarist.py`, `writer.py`, `level_adapter.py` | Scénariste, rédacteur, adaptateur de niveau | A |
| `src/storyletter/readability.py` | Mesure du niveau de lecture par du code | A |
| `src/storyletter/agents/illustrator.py` | Fiche du héros et illustrations | B |
| `src/storyletter/agents/reviewer.py`, `pipeline.py`, `costs.py` | Relecteur, boucle, suivi des coûts | C |
| `src/storyletter/letter.py`, `templates/letter.html.j2`, `app/` | Lettre A4, QR code, écran Streamlit | D |
| `data/stories/<id>/` | Une histoire : `story.json`, `chapters/<n>.json`, illustrations | — |
| `schemas/chapter.json` | Schéma JSON généré par `scripts/export_schemas.py` | — |

## Comment marche la boucle

1. Le scénariste décide de ce qui se passe, selon le choix de l'enfant et la bible de l'histoire.
2. Le rédacteur écrit le chapitre à deux voix : le parent lit le récit, l'enfant lit les répliques de son héros.
3. L'adaptateur de niveau ajuste le texte selon le niveau de l'enfant et son dernier avis.
4. Le dessinateur illustre le chapitre avec la fiche du héros comme image de référence.
5. Le relecteur note 6 critères de 1 à 5. Si la moyenne pondérée est sous 4, ou un critère sous 3, le travail retourne aux seuls agents concernés, avec les remarques. Au bout de 3 itérations, le chapitre passe au gestionnaire avec son meilleur score.

L'avis de l'enfant fait évoluer son « affinité avec la lecture » (de 1 à 5). Plus elle monte, moins il y a d'illustrations (de 4 à 2) et plus l'enfant lit une grande part du texte (de 10 % à 50 %).

## Ce qui reste à faire

À compléter en fin de journée.

## Outils, modèles et licences

| Outil | Usage | Licence |
|---|---|---|
| Claude Sonnet et Haiku (Anthropic) | Scénariste, rédacteur, adaptateur de niveau | Conditions d'utilisation Anthropic |
| Modèle OpenAI | Relecteur | Conditions d'utilisation OpenAI |
| Nano Banana (Google Gemini) | Illustrations | Conditions d'utilisation Google |
| Manulex (Lété et al.) | Fréquence des mots par classe | CC BY-NC-SA 3.0, usage non commercial. Téléchargé, pas inclus dans le dépôt. Remplacement possible : Lexique 3.83 (CC BY-SA 4.0) |
| Bibliothèques Python | Voir `pyproject.toml` | Licences des paquets |

À compléter : polices et images utilisées.

Les fiches des héros sont fictives et viennent du brief du défi. Aucune donnée d'enfant réel.
