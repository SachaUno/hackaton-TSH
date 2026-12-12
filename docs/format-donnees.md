# Format des données : proposition

Proposition du bloc A, à valider avec les blocs B, C et D. Les modèles Pydantic qui font foi sont dans `letter/schemas.py`. Un exemple complet de chapitre est dans `docs/examples/chapter.example.json`.

Les noms de champs sont en anglais. Les textes sont en français.

## Les fichiers d'une histoire

Tout est rangé dans `data/stories/<story_id>/`, par exemple `data/stories/leo/`.

| Fichier | Modèle | Qui l'écrit | Qui le lit |
|---|---|---|---|
| `hero.json` | `HeroSheet` | A ou B, une fois par histoire | Tous |
| `bible.json` | `StoryBible` | A, après chaque chapitre gardé | A, C |
| `chapters/04/request.json` | `ChapterRequest` | D (formulaire du QR code) | A |
| `chapters/04/iteration_1.json`, `iteration_2.json`… | `Chapter` | C, à chaque tour de boucle | C, gestionnaire |
| `chapters/04/chapter.json` | `Chapter` | C, la version gardée | D |
| `images/…` | fichiers PNG | B | D |

## Le chapitre (`Chapter`)

C'est le format qu'on se passe d'un bloc à l'autre.

- `request` : le choix de l'enfant, son idée libre et son avis (`trop_facile`, `parfait`, `trop_dur`).
- `plan` : la sortie du scénariste, c'est-à-dire ce qui se passe, les idées d'illustration et les choix pour la suite.
- `title`, `hook` : le titre et la phrase d'accroche, en gros sur la première page.
- `blocks` : le chapitre, dans l'ordre de lecture. Il y a trois types de blocs :
  - `narration` : lu par le parent ;
  - `dialogue` : une réplique. Si `is_hero` vaut `true`, c'est l'enfant qui la lit, dans une autre police ;
  - `illustration` : une scène à dessiner. Le bloc B lit `scene` et `characters`, et remplit `image_path`.
- `cliffhanger` : la dernière phrase, le suspense.
- `next_choices` : 2 ou 3 choix numérotés, repris par le formulaire du QR code.
- `metrics` : les mesures de lecture calculées par du code (bloc A). Le relecteur s'en sert pour le critère 4.
- `review` : la note du relecteur (bloc C). Chaque critère a une note de 1 à 5, un poids, une remarque et les agents à qui la renvoyer (`target_agents`).
- `costs` : une ligne par appel d'agent, avec les jetons, les images, la durée et le coût en euros.

## La bible (`StoryBible`)

Elle contient ce qu'on ne doit jamais contredire : les personnages, les lieux, les objets (et qui les a), les fils ouverts, et le résumé de chaque chapitre avec le choix qui y a mené.

## Ce que chaque bloc doit savoir

- **B (images)** : lisez les blocs `illustration` et `hero.json`, puis écrivez `image_path`.
- **C (boucle)** : appelez le bloc A avec un `ChapterRequest`, recevez un `Chapter`, remplissez `review` et `costs`. Pour renvoyer le travail, repassez le `Chapter` et sa `review` : le bloc A ne reprend que ce que visent les `target_agents`.
- **D (lettre)** : lisez `chapter.json` et suivez les `blocks` dans l'ordre. Les répliques `is_hero: true` vont dans la police de l'enfant.

## Décisions prises

1. **Fiche du héros** : le bloc A écrit la partie texte de `hero.json`, tirée du brief. Le bloc B ajoute les images de référence dans `reference_images`.
2. **Dossiers des chapitres** : numéro sur deux chiffres, `chapters/04/`.
3. **Coûts** : dans chaque `Chapter`, donc dans chaque fichier d'itération. Le coût d'une génération est la somme de ses itérations.

## Points à trancher ensemble

4. **Appel du bloc A par le bloc C.** Proposition :
   - `write_chapter(story_dir, request) -> Chapter` pour la première version ;
   - `revise_chapter(story_dir, chapter, review) -> Chapter` quand le relecteur renvoie le travail. Seuls les agents cités dans `target_agents` sont relancés.
5. **Nombre d'illustrations par chapitre**, à valider avec le bloc B à cause du coût des images. Proposition pour aujourd'hui : 3 au CP ou si l'avis est « trop dur », 2 par défaut, 1 si l'avis est « trop facile ».
