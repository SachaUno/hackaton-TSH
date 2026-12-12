# Historia : back office du gestionnaire

```bash
python backoffice/server.py
```

Puis ouvrez <http://127.0.0.1:8600>. Python 3.10 ou plus, aucune dépendance, rien à compiler. Le serveur n'écoute que sur ce poste.

## Écrans

| Adresse | Contenu |
| --- | --- |
| `#/` | Ma journée : les familles triées par urgence à gauche (recherche, filtres), la fiche de la première à droite |
| `#/famille/<id>` | Fiche famille : note, action suggérée, saison et chapitres de chaque enfant, composition de la note, abonnement, historique |
| `#/chapitre/<histoire>/<n>` | La lettre à relire, les 6 notes, les itérations, le coût, et l'action à faire en bas |
| `#/familles` | Toutes les familles : ancienneté, enfants, note moyenne, lettres envoyées, coût |
| `#/histoires` | Toutes les histoires : saison, statut, note et tendance |

## Interface

Même système que la maquette CRM « La Fusion » (dépôt `CRM-AIR-FRANCOIS`) : une feuille blanche sur fond sauge, liste et fiche côte à côte, vert sapin, police Hanken Grotesk, icônes Phosphor. Le logo est dans `assets/logo/` (le serveur en sert une copie depuis `static/`).

## Statuts

| Statut | Attend | Action du gestionnaire | Devient |
| --- | --- | --- | --- |
| Lettre à générer | les agents | | Lettre à relire, quand la génération arrive |
| Lettre à relire | le gestionnaire | Valider, ou renvoyer avec un commentaire | À envoyer, ou à générer |
| Lettre à envoyer | le gestionnaire | Marquer envoyée | En attente du choix |
| En attente du choix | la famille | | À relancer après 7 jours |
| À relancer | la famille | Relancer | En attente, puis en pause après 3 relances |
| En pause, Terminée | | | |

Le score d'une histoire est la moyenne pondérée des notes du relecteur sur ses chapitres. L'avis de l'enfant est affiché à part.

## Données

- **Fictives :** les 10 histoires, statuts, dates et relances viennent du brief ; familles, titres, notes et coûts sont inventés (`demo_data.py`). La date du jour est fixée au 12 décembre 2026.
- **Générations :** un fichier `data/stories/<id>/chapters/<n>.json` (chaîne d'agents) ou `app/.factice/…` (écran de démo en mode factice) fait passer l'histoire « à relire ».
- **Actions :** enregistrées dans `backoffice/.state.json`. Supprimez ce fichier pour repartir de zéro.
- **Images :** celles présentes sur le poste (`data/stories/<id>/visual/`, illustrations des résultats). Aucune n'est générée par le back office.

## Démo avec l'écran Streamlit

1. Lancez `python backoffice/server.py`.
2. Envoyez le formulaire de retour de Léo (`/retour?story_id=leo&chapter=3`).
3. Le chapitre 4 apparaît dans le back office, à relire. Validez-le, puis marquez-le envoyé.

## Tests

```bash
python -m pytest tests/test_backoffice.py
```

## Limites

- « Renvoyer » enregistre le commentaire et le statut, mais ne relance pas les agents.
- Pas de création ni de modification de fiche, pas de comptes, pas d'envoi d'e-mail.
