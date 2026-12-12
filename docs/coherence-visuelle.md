# Cohérence des héros et de l'univers (bloc B)

Images seulement. Avec fal.ai : Nano Banana (standard) dessine les feuilles de référence, Seedream 4.5 les scènes
(avec une clé Gemini seule, Nano Banana fait les deux). La méthode reprend celle de TrueMotion (ancre par personnage, feuille de
référence, liaison « image N = tel personnage », chaînage, réancrage) avec les modèles Gemini.
Avec fal : 0,04 $ par feuille ou par scène, à chaque essai.

## Du texte à l'image

Le scénariste, le rédacteur et l'adaptateur de niveau sont ceux du bloc A (`letter/`), branchés sur la
boucle par `src/storyletter/agents/block_a.py`.

1. Le rédacteur place chaque illustration **dans le texte**, avec sa description et ses personnages.
2. Chaque image est découpée, dessinée et contrôlée d'après **le passage lu juste avant elle**.
3. La lettre imprime l'image à cet endroit précis.
4. Si le texte est réécrit, les images sont re-contrôlées. Seules celles qui ne concordent plus sont
   refaites.
5. Quand on demande le chapitre suivant, le précédent est inscrit dans `bible.json` (rien ne peut en
   disparaître), `story.json` avance, et ses images servent de référence de décor.

## Le principe

Rien n'est redécrit ni redessiné d'un chapitre à l'autre. Chaque histoire a une **bible visuelle**
(`data/stories/<id>/visual/bible.json`) où tout est figé au premier usage.

1. **Style et univers figés** : un bloc de texte par style graphique et par univers, copié dans la
   bible, puis une **planche de style** (paysage vide) jointe à chaque génération.
2. **Casting** : description visuelle en anglais de chaque personnage, lieu et objet (tenue et
   couleurs fixes, un détail signature, silhouettes distinctes). « Mme Dupuis », « Reine Dupuis » et
   « La Reine Dupuis » sont un seul personnage.
3. **Ancre puis feuille** : un portrait en pied est choisi (le meilleur de deux pour le héros),
   puis la feuille face, trois quarts, profil et visage est dérivée de ce portrait, jamais du texte.
4. **Découpage** : chaque illustration devient un plan qui nomme les personnages (ceux du rédacteur,
   4 au plus, héros toujours présent), le lieu, les objets, ce qui doit se voir et ce qui ne doit pas
   apparaître (la couronne disparue, par exemple). Il fixe aussi la mise en scène : où se tient
   chacun, sur quoi, ce qu'il touche et regarde, les tailles relatives.
5. **Génération liée** : chaque image reçoit les feuilles de ce qu'elle montre, la planche de
   style et, pour un même lieu, la dernière image validée (chapitre précédent compris). Cette
   dernière ne sert qu'au décor : l'identité vient toujours des feuilles.
6. **Contrôle** : un modèle de vision compare l'image aux feuilles **et au texte**. La note est le
   point le plus faible : personnage, style, concordance avec le passage, placement et interactions,
   décor et objets, intrus.
   Sous 0,82, l'image seule est refaite, 3 essais au plus, avec la correction demandée ; on garde la
   meilleure.
7. **Retour du relecteur** : seules les images citées (« image 2 ») ou les plus faibles sont
   redessinées.

## Utilisation

Dans `.env` : `ANTHROPIC_API_KEY` (texte), `OPENAI_API_KEY` (relecteur), `FAL_KEY` ou
`GEMINI_API_KEY` (images). Sans une clé, le mode `--stubs` remplace l'agent concerné et le signale.

```bash
uv run python -m storyletter.visual cast leo                 # feuilles de référence, une fois
uv run python -m storyletter.visual chapter leo 4            # illustrer le texte du bloc A
uv run python -m storyletter.pipeline leo 4 --option 1       # la boucle complète
uv run python -m storyletter.visual cast leo --redo Tom      # refaire une feuille
```

`chapter` lit `chapters/04/text_draft.json` et écrit `chapters/04/chapter.json` avec les
`image_path`, ainsi que la lettre à imprimer, `letters/4.html` (à ouvrir dans le navigateur,
puis Ctrl+P).

Regardez les feuilles dans `data/stories/leo/visual/` avant d'illustrer : une feuille ratée se
retrouve dans toutes les images suivantes. Une fois validées, commitez le dossier `visual/` pour
que toute l'équipe dessine avec les mêmes références.

## Réglages (`config.py`)

`FAL_IMAGE_MODEL`, `FAL_SCENE_MODEL`, `IMAGE_MODEL`, `CONSISTENCY_THRESHOLD`, `MAX_IMAGE_ATTEMPTS`,
`CASTING_CANDIDATES`, `IMAGE_SIZE`, `IMAGE_CONCURRENCY`. Le nombre d'images et la part lue par
l'enfant viennent d'`AFFINITY_TABLE`, et remplacent la règle par défaut du bloc A.

Coût des images avec fal, mesuré sur le chapitre 4 de Léo : 0,95 $, fiches comprises et trois essais
par scène. Une saison de 12 chapitres coûte donc au plus environ 11 $. Lancer `chapter` sans `cast` ne dessine que les fiches dont le chapitre se sert.

## Pour les autres blocs

Champs ajoutés à `models.py`, tous facultatifs :

| Modèle | Champs |
|---|---|
| `ChapterPlan` | `summary` |
| `ChapterText` | `cliffhanger`, `illustrations` (scène, personnages, `after_segment`) |
| `Illustration` | `characters`, `passage`, `after_segment` |

- `write_chapter` et `adapt_level` reçoivent aussi `request`, et `illustrate` reçoit `text` (bloc C).
- `Illustration.path` est relatif à la racine du dépôt, et `after_segment` dit après quel paragraphe
  placer l'image (bloc D).
- Pour faire refaire une image précise, le relecteur écrit « image N » dans sa remarque (bloc C).
