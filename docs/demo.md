# Déroulé de la démo (16 h, 4 min + 3 min de questions)

Scénario principal : Léo, chapitre 4, options 1 et 2. Secours : Nina, chapitre 1.

Les valeurs entre crochets `[…]` sont à remplir à 15 h 15, à partir de l'écran des coûts de la génération de secours. Ne jamais annoncer un chiffre qui n'a pas été mesuré.

## Qui fait quoi

| Rôle | Personne | Pendant la démo |
| -- | -- | -- |
| Présentateur principal | Antoine | Accroche, lettre imprimée, conclusion |
| Pilote de l'écran | Louis-Marie | Lance la génération, commente la boucle et le score |
| Texte | Cédric | Fait lire le chapitre, explique le niveau de lecture |
| Images | Sacha | Montre le héros sur les illustrations, distribue les lettres |

## Avant de monter sur scène (15 h 30 à 15 h 55)

- [ ] Lettres imprimées : Léo ch. 4 option 1, Léo ch. 4 option 2, Nina ch. 1. Un exemplaire par membre du jury, plus un pour nous.
- [ ] Ordinateur branché, sur secteur, mise en veille coupée, notifications coupées.
- [ ] Streamlit ouvert sur l'écran de démo, zoom navigateur à 125 %, histoire Léo ch. 4 préchargée.
- [ ] Un second onglet ouvert sur la génération déjà faite de Léo option 2 (plan B).
- [ ] Un troisième onglet sur le README du dépôt.
- [ ] `.env` présent, clés testées par une génération à 15 h 45.
- [ ] Partage de connexion du téléphone prêt, si le wifi lâche.
- [ ] Chronomètre sur le téléphone de Cédric, qui fait signe à 3 min.

## Déroulé minuté

| Temps | Qui | Ce qu'on dit | Ce qu'on montre |
| -- | -- | -- | -- |
| 0:00 à 0:20 | Antoine | Accroche (voir plus bas) | Rien à l'écran. Il tient la lettre de Léo à la main. |
| 0:20 à 0:40 | Louis-Marie | « Léo a 6 ans, il est en CP. Au chapitre 3, il devait choisir : descendre par la trappe, ou prévenir la Reine. Il a aussi dit que la dernière lettre était trop dure. On lance la suite en direct, avec l'option 2. » | Écran Streamlit : fiche de Léo, résumé, options. Clic sur « Générer » avec l'option 2. |
| 0:40 à 1:30 | Louis-Marie | « Cinq agents travaillent l'un après l'autre : le scénariste, le rédacteur, l'adaptateur de niveau, le dessinateur, puis un relecteur d'une autre famille de modèle, qui note sur 6 critères. Sous 4 de moyenne, ou un critère sous 3, il renvoie le travail au seul agent concerné, avec ses remarques. » | L'agent actif, le numéro d'itération, le score de chaque itération, les remarques du relecteur. |
| 1:30 à 2:10 | Sacha | « Pendant que ça tourne : voici l'option 1, générée ce matin. » Il distribue la lettre option 1 au jury. « C'est le même Léo, mêmes lunettes rouges, même dent en moins, sur chaque image. Le dessinateur part toujours de la même fiche du héros. » | La lettre imprimée. À l'écran, la fiche de Léo à côté des illustrations. |
| 2:10 à 2:50 | Cédric | « Comme Léo a trouvé la dernière lettre trop dure, l'adaptateur a raccourci les phrases. Le parent lit le récit, Léo lit seulement ses répliques, en couleur. » Il lit deux lignes du récit, puis une réplique de Léo. | La lettre, les répliques de Léo dans l'autre police. À l'écran, les mesures : mots par phrase, mots rares. |
| 2:50 à 3:20 | Louis-Marie | « La génération est finie : score `[X,X]/5` en `[N]` itérations. Même situation, choix 2 : Léo et Tom vont voir la Reine, l'histoire part ailleurs, avec le même héros. » | Le chapitre option 2 et ses illustrations, à côté de l'option 1. |
| 3:20 à 3:40 | Louis-Marie | Le chiffre fort (voir plus bas). | Le panneau des coûts : durée, appels, jetons, images, euros. |
| 3:40 à 4:00 | Antoine | « En fin de lettre, un QR code : l'enfant choisit la suite, propose son idée, dit si c'était trop facile ou trop dur. Le chapitre suivant tient compte de tout ça. Le code est dans le dépôt, sous licence MIT, avec un README. Merci. » | Le QR code sur la lettre, puis l'onglet du README. |

Si la génération en direct n'est pas finie à 2:50, on passe au plan B sans attendre (voir plus bas).

## Phrase d'accroche

> « Chaque semaine, Léo, 6 ans, reçoit une lettre dans sa boîte. Le héros de l'histoire, c'est lui. Et c'est lui qui décide de la suite. »

## Le chiffre fort

> « Un chapitre complet, texte et `[K]` illustrations, relu et noté : `[Y] €` et `[Z] secondes`. Pour une lettre par semaine, c'est moins de `[4 × Y] €` par enfant et par mois. »

À mesurer sur la génération de Léo option 1 de 15 h 15 : coût total en euros, durée totale, nombre d'appels et d'itérations. Le chiffre doit sortir du suivi des coûts du bloc C, pas d'une estimation.

## Plan B

| Problème | Ce qu'on fait | Ce qu'on dit |
| -- | -- | -- |
| L'API plante ou répond lentement | Passer à l'onglet de la génération déjà faite de Léo option 2. Montrer ses itérations et son score enregistrés. | « Voici la même génération, lancée à 15 h 15. Les itérations et les coûts sont ceux qu'on a mesurés. » |
| La génération n'est pas finie à 2:50 | Laisser tourner dans un coin de l'écran. Passer à l'onglet de secours. Revenir au résultat en direct pendant les questions, s'il est arrivé. | « Elle tourne encore, voici celle de tout à l'heure. » |
| Le score final reste sous le seuil | Le montrer tel quel. | « Après 3 itérations, le chapitre passe au gestionnaire avec son meilleur score. Rien n'est envoyé à un enfant sans validation. » |
| Streamlit ne démarre pas | Montrer les lettres imprimées et les fichiers JSON de `data/stories/` dans l'éditeur. | Même déroulé, à partir du papier. |
| Rien ne marche avec Léo | Nina, chapitre 1, lettre imprimée d'avance. | « Nina, 9 ans, commence son histoire. Premier chapitre, sans choix précédent. » |
| Plus de réseau | Partage de connexion du téléphone, sinon tout en papier. | — |

## Questions probables du jury

**1. Comment le relecteur garantit-il la qualité, et pourquoi le croire ?**
Il note 6 critères de 1 à 5, avec une remarque par critère : envie de lire et cohérence comptent double, puis respect du choix, niveau de lecture, contenu adapté à l'âge, héros reconnaissable. C'est un modèle d'une autre famille que celui qui écrit, pour éviter qu'un modèle valide son propre style. Le niveau de lecture ne repose pas que sur son avis : il est mesuré par du code (mots par phrase, syllabes par mot, part de mots rares selon Manulex).

**2. Combien ça coûte et en combien de temps ?**
`[Y] €` et `[Z] s` pour un chapitre complet, mesurés et pas estimés. Chaque itération garde son coût en jetons, en images et en appels. Les seuils (score minimum, 3 itérations au plus) sont réglables, ce qui permet d'arbitrer entre qualité et coût.

**3. Comment l'histoire reste-t-elle cohérente d'une semaine à l'autre ?**
Par une bible de l'histoire en JSON : personnages, lieux, objets, fils ouverts, résumé de chaque chapitre. Le scénariste la lit avant d'écrire, et elle est mise à jour à chaque chapitre. Côté images, la fiche du héros sert de référence à chaque illustration, et un contrôle de ressemblance régénère seulement l'image qui diverge.

**4. Comment adaptez-vous le texte au niveau de l'enfant ?**
Par trois moyens : la fiche (Léo déchiffre syllabe par syllabe), son dernier avis (« trop dur » ici) et les mesures de lisibilité. L'adaptateur règle la longueur, le vocabulaire et la part lue par l'enfant. À 6 ans, le parent lit le récit et l'enfant lit ses propres répliques.

**5. Et les données des enfants, la sécurité du contenu ?**
Aucune donnée d'enfant réel dans la démo : Léo et Nina sont des fiches fictives du brief. Aucun secret dans le dépôt, chacun a son `.env`. Le relecteur a un critère « contenu adapté à l'âge », et une génération sous le seuil n'est jamais envoyée : elle passe au gestionnaire.

**Question bonus possible : est-ce réutilisable par G2M ?**
Oui : une simple boucle Python, des fichiers JSON sans base de données, des agents interchangeables, le code sous licence MIT, et la liste des modèles, bibliothèques, polices et images avec leurs licences dans le README.
