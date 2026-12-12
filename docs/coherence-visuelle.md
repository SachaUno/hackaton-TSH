# Cohérence des héros et de l'univers (bloc B)

Images seulement. Avec fal.ai : Nano Banana Pro dessine les feuilles de référence, Seedream 4.5 les scènes
(avec une clé Gemini seule, Nano Banana Pro fait les deux). La méthode reprend celle de TrueMotion (ancre par personnage, feuille de
référence, liaison « image N = tel personnage », chaînage, réancrage) avec les modèles Gemini.
Avec fal : 0,15 $ par feuille, 0,04 $ par scène.

## Le principe

Rien n'est redécrit ni redessiné d'un chapitre à l'autre. Chaque histoire a une **bible visuelle**
(`data/stories/<id>/visual/bible.json`) où tout est figé au premier usage.

1. **Style et univers figés** : un bloc de texte par style graphique et par univers, copié dans la
   bible, puis une **planche de style** (paysage vide) jointe à chaque génération.
2. **Casting** : description visuelle en anglais de chaque personnage, lieu et objet (tenue et
   couleurs fixes, un détail signature, silhouettes distinctes). « Mme Dupuis » et « Reine Dupuis »
   deviennent un seul personnage.
3. **Ancre puis feuille** : un portrait en pied est choisi (le meilleur de deux pour le héros),
   puis la feuille face, trois quarts, profil et visage est dérivée de ce portrait, jamais du texte.
4. **Découpage** : les moments du scénariste deviennent des plans qui nomment les personnages
   (4 au plus, héros toujours présent), le lieu et les objets.
5. **Génération liée** : chaque image reçoit les feuilles de ce qu'elle montre, la planche de
   style et, pour un même lieu, la dernière image validée (chapitre précédent compris). Cette
   dernière ne sert qu'au décor : l'identité vient toujours des feuilles.
6. **Contrôle** : un modèle de vision compare l'image aux feuilles. La note est le point le plus
   faible (personnage, style, intrus, texte). Sous 0,82, l'image seule est refaite, 3 essais au
   plus, avec la correction demandée ; on garde la meilleure.
7. **Retour du relecteur** : seules les images citées (« image 2 ») ou les plus faibles sont
   redessinées.

## Utilisation

Ajoutez `FAL_KEY` (fal.ai) ou `GEMINI_API_KEY` dans `.env`, puis :

```bash
uv run python -m storyletter.visual cast leo
uv run python -m storyletter.visual cast leo --redo Tom
uv run python -m storyletter.visual draw leo "Léo ouvre la trappe" "Léo et Tom descendent l'escalier"
```

Regardez les feuilles dans `data/stories/leo/visual/` avant d'illustrer : une feuille ratée se
retrouve dans toutes les images suivantes. Une fois validées, commitez le dossier `visual/` pour
que toute l'équipe dessine avec les mêmes références.

## Réglages (`config.py`)

`FAL_IMAGE_MODEL`, `FAL_SCENE_MODEL`, `IMAGE_MODEL`, `CONSISTENCY_THRESHOLD`, `MAX_IMAGE_ATTEMPTS`, `CASTING_CANDIDATES`,
`IMAGE_SIZE`, `IMAGE_CONCURRENCY`.

Coût estimé avec fal, non mesuré sur un chapitre complet : environ 6 $ par saison de 12 chapitres
(feuilles 3,50 $, scènes 2 $, contrôles 0,70 $), retouches comprises.

## Pour les autres blocs

- Les signatures de `illustrator.make_reference_sheet` et `illustrator.illustrate` sont inchangées,
  `models.py` aussi.
- `Illustration.path` est relatif à la racine du dépôt (bloc D).
- Pour faire refaire une image précise, le relecteur écrit « image N » dans sa remarque (bloc C).
