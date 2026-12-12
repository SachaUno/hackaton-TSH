# Hackathon TSH : la lettre dont l'enfant est le héros

Défi G2M Solutions, hackathon Hypersphere « AI Agents for Good », 12 décembre 2026, The Social Hub Toulouse.

Un workflow d'agents IA qui génère le chapitre suivant d'un feuilleton illustré, texte et illustrations, à partir du choix de l'enfant. Le résultat est une lettre A4 prête à imprimer.

> **Aucune donnée réelle d'enfant.** Les héros (Léo, Nina…) et leurs fiches sont fictifs et viennent du brief du défi. Le projet n'utilise ni photo, ni prénom associé à une personne réelle.

## Le principe

Chaque semaine, l'enfant (du CP au CM2, qui n'aime pas lire) reçoit une lettre A4 imprimée : la suite de son histoire, illustrée, qui se termine par deux ou trois choix. Un QR code en bas de la lettre ouvre un formulaire où l'enfant ou son parent indique son choix, une idée libre et son avis (« trop facile », « parfait », « trop dur »). Ce retour lance la génération du chapitre suivant.

## Lancer le projet

Il faut Python 3.12 et [uv](https://docs.astral.sh/uv/).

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

   | Variable | Sert à |
   | --- | --- |
   | `ANTHROPIC_API_KEY` | scénariste, rédacteur, adaptateur de niveau (Claude) |
   | `OPENAI_API_KEY` | relecteur |
   | `FAL_KEY` | illustrations (fal.ai : Nano Banana Pro et Seedream), utilisée en priorité |
   | `GEMINI_API_KEY` | illustrations (Nano Banana), sans `FAL_KEY` |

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

## Architecture des agents

Une simple boucle Python enchaîne les agents, sans framework d'orchestration (`src/storyletter/pipeline.py`).

```
choix de l'enfant + avis + bible de l'histoire
        │
        ▼
  Scénariste (Claude Sonnet)            ce qui se passe, cliffhanger, choix pour la suite
        │
        ▼
  Rédacteur (Claude Sonnet)             récit lu par le parent, répliques lues par l'enfant
        │
        ▼
  Adaptateur de niveau (Claude Haiku)   texte ajusté au niveau et au dernier avis
        │
        ▼
  Dessinateur (Gemini Nano Banana)      illustrations, fiche du héros en image de référence
        │
        ▼
  Relecteur (OpenAI)                    6 critères notés de 1 à 5, remarques par agent
        │
        ├── sous le seuil et moins de 3 itérations : seuls les agents visés refont leur part
        │
        ▼
  Lettre HTML A4 + QR code  →  impression
```

- **Grille.** Six critères notés de 1 à 5 : envie de lire et cohérence comptent double, puis respect du choix, niveau de lecture, adapté à l'âge, visuel. Le chapitre est accepté si la moyenne pondérée atteint 4 et qu'aucun critère n'est sous 3. Au bout de 3 itérations, le meilleur chapitre est retenu. Tout se règle dans `config.py`.
- **Relecteur d'une autre famille de modèles.** Le relecteur n'est pas un modèle Claude, pour limiter le biais d'un modèle qui note mieux ses propres textes.
- **Correction ciblée.** Chaque remarque du relecteur vise un agent. Seuls les agents visés refont leur travail, le reste est réutilisé.
- **Traçabilité.** Chaque itération est conservée avec son score, les remarques, le temps et le coût.
- **Affinité avec la lecture.** L'avis de l'enfant fait évoluer son affinité (de 1 à 5). Plus elle monte, moins il y a d'illustrations (de 4 à 2, jamais moins de 2) et plus l'enfant lit une grande part du texte (de 10 % à 50 %).
- **Stockage.** Des fichiers JSON dans `data/stories/<id>/`, sans base de données.

## Coût constaté

<!-- TODO fin d'après-midi : remplir avec une génération réelle. -->

| Étape | Modèle | Temps | Coût |
| --- | --- | --- | --- |
| Texte (toutes itérations) | Claude Sonnet / Haiku | à mesurer | à mesurer |
| Relecture | OpenAI | à mesurer | à mesurer |
| Illustrations | Gemini Nano Banana | à mesurer | à mesurer |
| **Chapitre complet** | | **à mesurer** | **à mesurer** |

## Ce qui reste à faire

- Backoffice (`python backoffice/server.py`, voir [son mode d'emploi](backoffice/README.md)) : brancher « Renvoyer » sur les agents, remplacer le jeu fictif par une vraie base de familles.
- Calibrer la grille du relecteur sur des chapitres notés par des adultes (enseignants, parents).
- Garde-fous exigés par les fournisseurs pour un service destiné aux mineurs : filtrage du contenu, modération, signalement, conformité RGPD (voir [l'état de l'art](docs/etat-de-l-art.md#5-conditions-des-fournisseurs-et-mineurs)). Vérifier en particulier les conditions de l'API Gemini, qui excluent les services destinés aux moins de 18 ans.
- Pour un usage commercial : remplacer Manulex (licence non commerciale) par Lexique 3.83, ou obtenir l'accord de ses auteurs.
- Hors périmètre du défi : paiement, impression et envoi postal, comptes utilisateurs, interface enfant à l'écran.

<!-- TODO fin d'après-midi : ajouter ce qui n'a pas été fini dans le code. -->

## Outils, modèles et licences

Vérifié le 12 décembre 2026.

### Modèles d'IA

Identifiants exacts dans `src/storyletter/config.py`.

| Modèle | Rôle | Conditions | Droits sur les sorties |
| --- | --- | --- | --- |
| Claude Sonnet (Anthropic) | scénariste, rédacteur | [Commercial Terms](https://www.anthropic.com/legal/commercial-terms), [Usage Policy](https://www.anthropic.com/aup) | Anthropic cède au client ses droits éventuels sur les sorties |
| Claude Haiku (Anthropic) | adaptateur de niveau | idem | idem |
| Modèle OpenAI | relecteur | [Services Agreement](https://openai.com/policies/services-agreement/), [consignes moins de 18 ans](https://developers.openai.com/api/docs/guides/safety-checks/under-18-api-guidance) | le client possède les sorties (section 4.1) |
| Gemini Nano Banana (Google) | dessinateur | [Gemini API Additional Terms](https://ai.google.dev/gemini/terms) | Google ne revendique pas la propriété ; chaque image porte un filigrane invisible SynthID |
| spaCy `fr_core_news_sm` | découpage en phrases et lemmes | [LGPL-LR](https://huggingface.co/spacy/fr_core_news_sm) | modèle téléchargé, pas inclus dans le dépôt |

### Bibliothèques Python

Liste complète dans `pyproject.toml`.

| Bibliothèque | Usage | Licence |
| --- | --- | --- |
| anthropic | client API Claude | Apache-2.0 |
| openai | client API OpenAI | Apache-2.0 |
| google-genai | client API Gemini | Apache-2.0 |
| pydantic | format de données commun | MIT |
| streamlit | écran de démo et formulaire de retour | Apache-2.0 |
| jinja2 | gabarit HTML de la lettre | BSD-3-Clause |
| qrcode (avec Pillow) | QR code de la lettre | BSD (Pillow : MIT-CMU) |
| spacy | analyse du texte | MIT |
| pyphen | découpage en syllabes | GPL-2.0+ ou LGPL-2.1+ ou MPL-1.1, au choix |
| pandas, xlrd | lecture de Manulex | BSD-3-Clause, BSD |
| python-dotenv | lecture du fichier `.env` | BSD-3-Clause |

### Données

| Ressource | Usage | Licence |
| --- | --- | --- |
| [Manulex](http://www.manulex.org/fr/download.html) (Lété, Sprenger-Charolles et Colé, 2004) | fréquence des mots dans les manuels du CP au CM2 | **CC BY-NC-SA 3.0, usage non commercial.** Téléchargé par `scripts/download_manulex.sh`, pas inclus dans le dépôt. |
| [Lexique 3.83](https://github.com/chrplr/openlexicon) (remplacement possible) | fréquence des mots | CC BY-SA 4.0, selon le dépôt OpenLexicon |
| Fiches des héros | personnages de l'histoire | fictives, issues du brief du défi |

Référence Manulex : Lété, B., Sprenger-Charolles, L., & Colé, P. (2004). MANULEX: A grade-level lexical database from French elementary school readers. *Behavior Research Methods, Instruments, & Computers*, 36(1), 156-166. [doi:10.3758/BF03195560](https://doi.org/10.3758/BF03195560)

### Polices et images

| Ressource | Usage | Licence |
| --- | --- | --- |
| [Andika](https://github.com/silnrsi/font-andika) (SIL), conçue pour les apprentis lecteurs | récit de la lettre | SIL Open Font License 1.1, fichiers et licence dans `assets/fonts/` |
| [Comic Neue](https://comicneue.com/) | répliques lues par l'enfant | SIL Open Font License 1.1, fichiers et licence dans `assets/fonts/` |
| [Hanken Grotesk](https://github.com/marcologous/hanken-grotesk) | interface du backoffice | SIL Open Font License 1.1, fichier et licence dans `assets/fonts/` |
| [Phosphor Icons](https://phosphoricons.com/) | icônes du backoffice | MIT, texte dans `backoffice/static/icons.js` |
| [Source Serif Pro](https://github.com/adobe-fonts/source-serif) (Adobe) | nom dans le logo, converti en tracés | SIL Open Font License 1.1 |
| Illustrations et fiches visuelles des héros | lettre | générées par Gemini Nano Banana ; la lettre porte la mention « Illustré avec l'aide d'une IA » |

## Licence du code

Le code est remis à G2M Solutions sous licence MIT, selon l'accord de participation d'Hypersphere. Les auteurs gardent leurs droits.

## Pour aller plus loin

- [État de l'art](docs/etat-de-l-art.md) : services existants, lisibilité en français, boucles de LLM juge, cohérence du personnage en image, conditions des fournisseurs pour les mineurs.
