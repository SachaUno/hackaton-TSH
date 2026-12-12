# Hackathon TSH : la lettre dont l'enfant est le héros

Défi G2M Solutions, hackathon Hypersphere « AI Agents for Good », 12 décembre 2026, The Social Hub Toulouse.

Un workflow d'agents IA qui génère le chapitre suivant d'un feuilleton illustré, texte et illustrations, à partir du choix de l'enfant.

> **Aucune donnée réelle d'enfant.** Les héros (Léo, Nina…) et leurs fiches sont fictifs. Le projet n'utilise ni photo, ni prénom associé à une personne réelle.

## Le principe

Chaque semaine, l'enfant reçoit une lettre A4 imprimée : la suite de son histoire, illustrée, qui se termine par deux ou trois choix. Un QR code en bas de la lettre ouvre un petit formulaire où l'enfant (ou son parent) indique son choix, une idée libre et son avis sur la difficulté. Ce retour lance la génération du chapitre suivant.

Public visé : enfants du CP au CM2 (6 à 12 ans) qui n'aiment pas lire.

## Lancer le projet

Prérequis : Python 3.11 ou plus récent, et une clé d'API pour Anthropic, OpenAI et Google Gemini.

1. Installez les dépendances dans un environnement virtuel :

   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows : .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. Copiez le fichier d'exemple, puis collez vos clés dans `.env` :

   ```bash
   cp .env.example .env
   ```

   | Variable | Sert à |
   | --- | --- |
   | `ANTHROPIC_API_KEY` | agents d'écriture (Claude) |
   | `OPENAI_API_KEY` | agent relecteur |
   | `GEMINI_API_KEY` | illustrations (Nano Banana) |

   Le fichier `.env` est ignoré par git. Ne mettez jamais de clé d'API ni de secret dans le dépôt.

3. Lancez l'écran de démo :

   ```bash
   streamlit run app.py
   ```

<!-- TODO fin d'après-midi : vérifier les noms de fichiers et commandes ci-dessus avec le code réel. -->

## Architecture des agents

Une simple boucle Python enchaîne les agents, sans framework d'orchestration.

```
choix de l'enfant + fiche du héros + chapitres précédents
        │
        ▼
  Scénariste (Claude Sonnet)      plan du chapitre, cliffhanger, 2-3 choix
        │
        ▼
  Rédacteur (Claude Sonnet)       texte du chapitre, répliques du héros
        │
        ▼
  Adaptateur de niveau (Claude Haiku)   vocabulaire et phrases au niveau de l'enfant
        │
        ▼
  Relecteur (OpenAI)              note la grille, écrit ses remarques
        │
        ├── score insuffisant et moins de 3 itérations → retour au rédacteur avec les remarques
        │
        ▼
  Dessinateur (Gemini Nano Banana)      illustrations, fiche du héros en image de référence
        │
        ▼
  Lettre HTML A4 + QR code  →  impression
```

- **Relecteur d'une autre famille de modèles.** Le relecteur n'est pas un modèle Claude, pour limiter le biais d'un modèle qui note mieux ses propres textes.
- **Grille de notation.** Six critères notés de 1 à 5. L'envie de lire la suite et la cohérence avec le choix de l'enfant comptent double. Le chapitre est accepté si la moyenne pondérée atteint 4 et qu'aucun critère n'est sous 3. Le seuil et le nombre maximal d'itérations (3 par défaut) sont réglables.
- **Traçabilité.** Chaque itération est conservée avec son score, les remarques du relecteur, le temps et le coût.
- **Cohérence visuelle.** La fiche du héros (une image de référence générée, jamais une photo) est envoyée à chaque illustration.
- **Stockage.** Des fichiers JSON dans `data/stories/<id>/`, sans base de données.

<!-- TODO fin d'après-midi : aligner noms de modules, critères exacts et coût mesuré avec le code. -->

## Coût constaté

| Étape | Modèle | Temps | Coût |
| --- | --- | --- | --- |
| Texte (toutes itérations) | Claude Sonnet / Haiku | à mesurer | à mesurer |
| Relecture | OpenAI | à mesurer | à mesurer |
| Illustrations | Gemini Nano Banana | à mesurer | à mesurer |
| **Chapitre complet** | | **à mesurer** | **à mesurer** |

## Ce qui reste à faire

- Backoffice pour suivre les histoires (bonus du défi, non traité : l'écran Streamlit sert de démo).
- Règle exacte qui réduit la part d'illustrations quand l'enfant aime lire.
- Mesure automatique du niveau de lecture (longueur des phrases, fréquence des mots dans Manulex) pour compléter la note du relecteur.
- Calibrer la grille du relecteur sur des chapitres notés par des adultes (enseignants, parents).
- Garde-fous exigés par les fournisseurs pour un service destiné aux mineurs : filtrage du contenu, modération, signalement, conformité RGPD (voir [l'état de l'art](docs/etat-de-l-art.md#conditions-des-fournisseurs-et-mineurs)). Vérifier en particulier les conditions de l'API Gemini, qui excluent les applications destinées aux moins de 18 ans.
- Hors périmètre du défi : paiement, impression et envoi postal, comptes utilisateurs, interface enfant à l'écran.

## Outils, modèles et licences

Vérifié le 12 décembre 2026. Les versions sont celles publiées sur PyPI à cette date.

### Modèles d'IA

| Modèle | Rôle | Conditions | Droits sur les sorties |
| --- | --- | --- | --- |
| Claude Sonnet (Anthropic) | scénariste, rédacteur | [Commercial Terms](https://www.anthropic.com/legal/commercial-terms) et [Usage Policy](https://www.anthropic.com/aup) | Anthropic cède au client ses droits éventuels sur les sorties |
| Claude Haiku (Anthropic) | adaptateur de niveau | idem | idem |
| Modèle OpenAI | relecteur | [Services Agreement](https://openai.com/policies/services-agreement/), [consignes moins de 18 ans](https://developers.openai.com/api/docs/guides/safety-checks/under-18-api-guidance) | le client possède les sorties (section 4.1) |
| Gemini Nano Banana (Google) | dessinateur | [Gemini API Additional Terms](https://ai.google.dev/gemini/terms) | Google ne revendique pas la propriété ; chaque image porte un filigrane invisible SynthID |

Les illustrations sont générées par IA, et la lettre porte la mention « illustré avec l'aide d'une IA ».

### Bibliothèques

| Bibliothèque | Usage | Licence |
| --- | --- | --- |
| [anthropic](https://pypi.org/project/anthropic/) | client API Claude | Apache-2.0 |
| [openai](https://pypi.org/project/openai/) | client API OpenAI | Apache-2.0 |
| [google-genai](https://pypi.org/project/google-genai/) | client API Gemini | Apache-2.0 |
| [Streamlit](https://github.com/streamlit/streamlit) | écran de démo et formulaire de retour | Apache-2.0 |
| [Jinja2](https://github.com/pallets/jinja) | gabarit HTML de la lettre | BSD-3-Clause |
| [qrcode](https://github.com/lincolnloop/python-qrcode) | QR code de la lettre | BSD |
| [python-dotenv](https://github.com/theskumar/python-dotenv) | lecture du fichier `.env` | BSD-3-Clause |

<!-- TODO fin d'après-midi : compléter depuis requirements.txt. -->

### Données

| Ressource | Usage | Licence |
| --- | --- | --- |
| [Manulex](http://www.manulex.org/fr/download.html) (Lété, Sprenger-Charolles et Colé, 2004) | fréquence des mots dans les manuels du CP au CM2, pour le niveau de lecture | **CC BY-NC-SA 3.0, usage non commercial.** Un usage commercial demande l'autorisation des auteurs. |

Référence : Lété, B., Sprenger-Charolles, L., & Colé, P. (2004). MANULEX: A grade-level lexical database from French elementary school readers. *Behavior Research Methods, Instruments, & Computers*, 36(1), 156-166. [doi:10.3758/BF03195560](https://doi.org/10.3758/BF03195560)

### Polices et images

| Ressource | Usage | Licence |
| --- | --- | --- |
| Police de la lettre : à confirmer (candidate : [Andika](https://github.com/silnrsi/font-andika), conçue pour les apprentis lecteurs) | récit | SIL Open Font License 1.1 |
| Illustrations | lettre | générées par Gemini Nano Banana, voir ci-dessus |
| Fiches des héros | images de référence | fictives, générées par IA |

<!-- TODO fin d'après-midi : polices réellement utilisées dans le gabarit de la lettre. -->

## Licence du code

Le code est remis à G2M Solutions sous licence MIT, selon l'accord de participation d'Hypersphere. Les auteurs gardent leurs droits.

## Pour aller plus loin

- [État de l'art](docs/etat-de-l-art.md) : services existants, lisibilité en français, boucles de LLM-juge, cohérence de personnage en image.
