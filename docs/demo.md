# Déroulé de la démo (16 h, 4 min + 3 min de questions)

Scénario : Léo, chapitre 4, options 1 et 2. **Pas de génération en direct** : un chapitre complet prend 11 à 12 minutes. On rejoue en accéléré, dans l'écran de démo, les vrais runs faits sur le Mac. Secours : rejeu de l'exemple préparé (`/demo?story_id=leo&chapter=4&origine=exemple`). Pas de scénario Nina.

`main` est gelé à 15 h : après, on ne touche plus au code, seulement à ce document si besoin.

## Chiffres mesurés (Léo ch. 4, avis « trop dur », sur le Mac)

| Run | Score | Itérations | Coût | Durée | Appels | Lettre |
| -- | -- | -- | -- | -- | -- | -- |
| Option 1 (descendre par la trappe) | 4,12 / 5 | 1 (validé du premier coup) | 1,45 € | 748 s (12 min 28) | 35 | 3 pages |
| Option 2 (prévenir la Reine) | 4,75 / 5 | 1 (validé du premier coup) | 1,42 € | 642 s (10 min 42) | 34 | 4 pages |

Les deux options ont été validées dès la première itération : en réel, le relecteur n'a rien renvoyé. Pour montrer la boucle de correction, on utilise le rejeu de l'exemple, présenté comme un exemple. Ce sont les seuls chiffres à annoncer. Ceux du rejeu de secours (`origine=exemple`) ne sont pas mesurés.

## Qui fait quoi

| Rôle | Personne | Pendant la démo |
| -- | -- | -- |
| Présentateur principal | Antoine | Accroche, lettre imprimée, conclusion |
| Pilote de l'écran | Corinne | Lance le rejeu, commente la boucle et le score |
| Texte | Cédric | Fait lire le chapitre, explique le niveau de lecture |
| Images | Sacha | Montre le héros sur les illustrations, distribue les lettres |

## Avant de monter sur scène (15 h 30 à 15 h 55)

- [ ] Lettres imprimées : Léo ch. 4 option 1 et Léo ch. 4 option 2. Un exemplaire par membre du jury, plus un pour nous.
- [ ] Ordinateur branché, sur secteur, mise en veille coupée, notifications coupées.
- [ ] Streamlit ouvert sur l'écran de démo, zoom navigateur à 125 %, génération Léo ch. 4 (données) choisie, mode « Rejeu », vitesse ×16 : le run de l'option 2 dure alors 40 s environ.
- [ ] Les deux runs sont sauvegardés sur le Mac. L'app lit un seul fichier par chapitre : pour changer d'option, lancer `~/Desktop/demo-leo-option.sh 1` ou `2` dans un terminal, puis recharger `/demo`. Laisser l'option 2 chargée avant de monter sur scène.
- [ ] Un second onglet ouvert sur le rejeu de l'exemple : `<adresse Streamlit>/demo?story_id=leo&chapter=4&origine=exemple`, vitesse ×16. Il sert à montrer la boucle de correction. Le tester une fois à 15 h 45.
- [ ] Un troisième onglet sur le README du dépôt.
- [ ] Partage de connexion du téléphone prêt, si le wifi lâche.
- [ ] Chronomètre sur le téléphone de Cédric, qui fait signe à 3 min.

## Specs du chapitre de démo (Léo, chapitre 4)

Tout est calculé par le code, à partir de la fiche de Léo (`data/stories/leo/story.json`) et de sa demande (`data/stories/leo/chapters/04/request.json`). Léo a 6 ans, il est en CP, il « déchiffre des mots simples, syllabe par syllabe ». Son goût pour la lecture vaut 2 sur 5, et son avis sur la lettre précédente est « trop dur ».

| Paramètre | Valeur pour Léo ch. 4 | Règle dans le code | Pourquoi |
| -- | -- | -- | -- |
| Goût pour la lecture | 2, puis 1 après « trop dur » | `config.next_affinity`, `src/storyletter/config.py:70` | L'avis de l'enfant modifie la lettre suivante. |
| Illustrations | **4** | `AFFINITY_TABLE[1]`, `config.py:62`, appliquée dans `pipeline.py:80-82` | Un enfant qui peine à lire s'appuie sur l'image pour comprendre. Le minimum de 2 vient du brief : le même héros sur au moins 2 illustrations. |
| Part lue par l'enfant | **10 %** des mots | même table | À 6 ans, le parent lit le récit. Léo ne lit que ses propres répliques. |
| Longueur du chapitre | **200 à 320 mots** | cible CP de 250 à 400 mots, × 0,8 après « trop dur », `letter/agents.py:23-38` | Le chapitre doit se lire en une séance. « Trop dur » donne des phrases plus simples, mais pas moins d'histoire : le code interdit de descendre sous le minimum. |
| Phrases du récit (lues par le parent) | **10 mots au plus** | `letter/agents.py:64` | Une idée par phrase, pour que l'enfant suive à l'oreille. |
| Répliques de Léo (lues par lui) | **4 mots au plus** | 5 mots au CP, moins 1 après « trop dur », `agents.py:37` | Un lecteur qui déchiffre syllabe par syllabe tient une réplique courte, avec des mots courants. |
| Mots rares | mesurés avec Manulex | fréquence < 10 par million, `letter/metrics.py:22` | Manulex est une liste de fréquence des mots tirée des manuels scolaires du CP au CM2 (Lété, Sprenger-Charolles et Colé, 2004). |
| Relecture | moyenne pondérée ≥ 4/5, aucun critère < 3, **3 itérations au plus** | `config.py:11-21` | Envie de lire et cohérence comptent double : ce sont les deux premiers critères du jury. |
| Mise en page | A4, police Andika 15 pt, interligne 1,5, 2 à 3 pages | `templates/letter.html.j2` | Andika est une police dessinée pour les apprentis lecteurs. Le bloc D fixe au moins 14 pt. |

Les seuils de longueur et de répliques sont des choix de l'équipe, pas une norme officielle. Pendant la génération, le code les mesure et le relecteur les vérifie.

### Mesuré sur le texte de Léo ch. 4 (bloc A seul, 12/12 vers 12 h 30)

205 mots, 5,4 mots par phrase, 1,2 syllabe par mot, 12 % des mots lus par Léo, 3,1 mots par réplique. Coût du texte : 0,035 € pour 3 appels et 40 s. Ce brouillon contient 3 illustrations, et non 4, parce qu'il a été produit sans la boucle (voir plus bas). La part des mots rares n'a pas été mesurée, car Manulex n'était pas téléchargé.

### À régler avant la démo

- Deux règles donnent le nombre d'illustrations. La boucle utilise `AFFINITY_TABLE` (4 images pour Léo). `letter/agents.py:44` sert de repli et en donne 3. Proposition : supprimer le repli et ne garder que la table, pour que la démo et le brouillon disent la même chose.
- Avec l'avis « parfait », le goût pour la lecture monte de 1 (`AFFINITY_DELTA`), donc il y aura moins d'images au chapitre suivant. Pourtant, la consigne de l'adaptateur dit « on garde le même niveau ». Proposition : 0 pour « parfait », +1 seulement pour « trop facile ».
- Lancer `scripts/download_manulex.sh` sur la machine de démo, sinon la mesure des mots rares reste vide.
- Vérifier les prix dans `config.py` (ils sont marqués « TO VERIFY ») avant d'annoncer un coût.

## Déroulé minuté (version technique, 12/12 vers 15 h 40)

Le jury veut une démo technique : comment ça marche, le parcours de l'équipe, les problèmes rencontrés. Chaque intervenant montre une partie de la machine, puis raconte **un problème et comment on l'a résolu**.

| Temps | Qui | Ce qu'on dit | Ce qu'on montre |
| -- | -- | -- | -- |
| 0:00 à 0:20 | Antoine | « Chaque semaine, Léo, 6 ans, reçoit une lettre dans sa boîte. Le héros, c'est lui, et c'est lui qui décide de la suite. Derrière cette lettre, il y a 5 agents et aucun humain. On vous montre comment ça marche. » | La lettre à la main. |
| 0:20 à 0:50 | Antoine | **Architecture.** « La fiche de l'enfant, la bible de l'histoire et son dernier avis entrent dans une boucle Python. Un scénariste et un rédacteur (Claude Sonnet 5.5) écrivent, un adaptateur de niveau (Haiku 5.5) ajuste, un dessinateur produit les images sur fal.ai, et un relecteur d'une autre famille de modèle (GPT-5.5) note le tout. Pas de base de données : des fichiers JSON. En sortie, une lettre A4 avec un QR code ; l'avis de l'enfant nourrit le chapitre suivant. » | Onglet README, section « Architecture des agents ». |
| 0:50 à 1:40 | Corinne | **La boucle.** Rejeu ×16 de l'option 2. « Une génération prend 11 minutes, on rejoue en accéléré un vrai run de cet après-midi. Le relecteur note 6 critères, envie de lire et cohérence comptent double. Ici : 4,75 sur 5, validé du premier coup. » **Problème** : « Nos deux vrais runs ont été validés du premier coup, la boucle ne se voyait pas. Voici un exemple enregistré : sous 4 de moyenne, le relecteur renvoie le travail au seul agent fautif, avec ses remarques. » | Rejeu option 2 (agent actif, score, remarques), puis l'onglet `&origine=exemple` (3,4 puis 4,0 puis 4,6). Ne pas lire ses coûts. |
| 1:40 à 2:20 | Cédric | **Le texte.** « Léo a dit "trop dur". Le code en tire des règles : 200 à 320 mots, phrases de 10 mots au plus, répliques de Léo de 4 mots au plus. » **Problème** : « Le modèle ne respecte pas les longueurs demandées. Donc on ne lui fait pas confiance : le code mesure mots par phrase, syllabes et mots rares avec Manulex, une liste de fréquence tirée des manuels du CP au CM2, et le relecteur reçoit ces mesures. » Puis : « Notre premier livrable, à midi, a été un format de données commun : il a permis aux 4 blocs d'avancer en parallèle. » | La lettre, répliques de Léo en couleur. À l'écran, les mesures de lisibilité. |
| 2:20 à 3:00 | Sacha | **Les images.** « Le héros est dessiné une fois, sur une fiche. Chaque scène part de cette fiche, et un juge (Gemini Flash) vérifie la ressemblance : sous 0,82, l'image est redessinée, 3 fois au plus. » **Problèmes** : « Au début, les illustrations sortaient comme des fiches de référence, pas comme des scènes. Puis les corps étaient incohérents, des jambes sous une trappe. Depuis 15 h, le découpage dit où se tient chaque personnage et ce qu'il touche, et le juge note le placement. Côté coût : fiches dessinées une seule fois et versionnées, scènes sur un modèle 4 fois moins cher. » | La fiche de Léo à côté des illustrations (essais try1, try2, try3). Puis les nouvelles illustrations du chapitre 4 (`data/stories/leo/illustrations/ch4/mise_en_scene/`, en lettre : `demo-assets/leo-ch4/lettre-leo-ch4-nouvelles-images.html`). Distribue la lettre option 1. |
| 3:00 à 3:30 | Corinne | **Les coûts.** « Le suivi des coûts est intégré à la boucle. Un chapitre complet, texte, images et relecture : 1,45 € et 12 minutes, 35 appels. C'était avant le passage aux modèles d'image moins chers : les images sont le premier poste, c'est là qu'on a gagné. » | Le panneau des coûts : durée, appels, jetons, images, euros. |
| 3:30 à 3:50 | Antoine | **Le parcours.** « 6 personnes, 4 blocs codés en parallèle avec des agents de code, une vingtaine de pull requests dans la journée, une intégration à midi sur le contrat commun. Ce qu'on referait autrement : mesurer les coûts réels plus tôt. » | La liste des PR fusionnées sur GitHub, ou le README. |
| 3:50 à 4:00 | Antoine | « Et la boucle se ferme ici. » Il scanne le QR code de la lettre : le formulaire s'ouvre. « L'enfant choisit la suite, propose son idée, dit si c'était trop dur. Le code est sous licence MIT. Merci. » | Le téléphone, formulaire `/retour`. |

Cédric fait signe à 3:00. Si le rejeu n'est pas fini à 1:40, cliquer sur ⏭.

## Lettres à imprimer et QR code (Mac d'Antoine)

Imprimer **`demo-assets/leo-ch4/lettre-leo-ch4-option1.html`** et **`option2.html`** (cette branche) : mêmes vrais runs que le rejeu, **sans mention d'IA**, QR vers `http://192.168.9.92:8501/retour?story_id=leo&chapter=4`. Ouvrir dans Chrome, Ctrl+P (Cmd+P), A4, « Graphiques d'arrière-plan » coché. **Ne plus imprimer les anciens PDF** : ils portent encore la mention d'IA.

1. Vérifier l'IP du Mac : `ipconfig getifaddr en0` doit donner `192.168.9.92`. Sinon, régénérer : `uv run python -m storyletter.letter leo 4 --result demo-assets/leo-ch4/option1/chapters/4.json --base-url http://<IP>:8501 --out /tmp/l1` (idem option 2), puis imprimer `/tmp/l1/4.html`.
2. Lancer l'écran sur le réseau : `uv run streamlit run app/streamlit_app.py --server.address 0.0.0.0` (le `0.0.0.0` est indispensable).
3. Accepter la fenêtre du pare-feu de macOS (connexions entrantes pour Python).
4. Avant 15 h 45, depuis un téléphone sur le même wifi : scanner le QR imprimé, le formulaire doit s'ouvrir.
5. Si le wifi isole les appareils : Mac sur le partage de connexion du téléphone, régénérer avec la nouvelle IP (étape 1), réimprimer.
6. Après `git pull` (Sacha a fusionné à 15 h 18), vérifier que `/demo` rejoue toujours le chapitre 4.

Les lettres reprennent les illustrations des vrais runs, pour rester cohérentes avec le rejeu et les chiffres annoncés. Les nouvelles illustrations de Sacha (chapitre 4 option 1, « Le noir sous la tour », 0,91 € sans relecteur) se montrent à l'écran, comme la dernière amélioration.

## Phrase d'accroche

> « Chaque semaine, Léo, 6 ans, reçoit une lettre dans sa boîte. Le héros de l'histoire, c'est lui. Et c'est lui qui décide de la suite. »

## Le chiffre fort

> « Un chapitre complet, texte et illustrations, relu et noté : 1,45 € et 12 minutes, sans personne derrière. Pour une lettre par semaine, c'est moins de 6 € par enfant et par mois. »

Mesuré sur le run de l'option 1 (1,45 €, 748 s, 35 appels). 4 lettres × 1,45 € = 5,80 € par mois. Le coût vient du suivi des coûts du bloc C, avec les prix de `config.py`.

## Plan B

| Problème | Ce qu'on fait | Ce qu'on dit |
| -- | -- | -- |
| Le rejeu du vrai run ne s'affiche pas (fichier manquant ou écrasé) | Passer à l'onglet du rejeu de secours (`origine=exemple`). Il rejoue Léo ch. 4 : 3 itérations, scores 3,4 puis 4,0 puis 4,6, avec les remarques du relecteur. | « Voici la boucle sur un exemple enregistré. » Ne pas annoncer ses coûts ni sa durée : c'est un exemple préparé, avec des illustrations dessinées à la main. Garder les chiffres mesurés du tableau du haut. |
| Le jury veut voir l'option 1 à l'écran | `~/Desktop/demo-leo-option.sh 1` dans un terminal, puis recharger `/demo`. | « Même situation, l'autre choix. » |
| Le jury demande un lancement en direct | Lancer la génération, puis revenir à la démo. | « Elle prend 11 minutes. On vous montre le résultat pendant les questions s'il est arrivé. » |
| Streamlit ne démarre pas | Montrer les lettres imprimées et les fichiers JSON de `data/stories/` dans l'éditeur. | Même déroulé, à partir du papier. |
| Plus de réseau | Partage de connexion du téléphone, sinon tout en papier. | — |

## Questions probables du jury

**1. Comment le relecteur garantit-il la qualité, et pourquoi le croire ?**
Il note 6 critères de 1 à 5, avec une remarque par critère : envie de lire et cohérence comptent double, puis respect du choix, niveau de lecture, contenu adapté à l'âge, héros reconnaissable. C'est un modèle d'une autre famille que celui qui écrit, pour éviter qu'un modèle valide son propre style. Le niveau de lecture ne repose pas que sur son avis : il est mesuré par du code (mots par phrase, syllabes par mot, part de mots rares selon Manulex).

**2. Combien ça coûte et en combien de temps ?**
1,45 € et 12 min 28 pour l'option 1 (35 appels), 1,42 € et 10 min 42 pour l'option 2 (34 appels), mesurés et pas estimés. Le temps n'est pas un problème : la lettre part une fois par semaine. Chaque itération garde son coût en jetons, en images et en appels. Les seuils (score minimum, 3 itérations au plus) sont réglables, ce qui permet d'arbitrer entre qualité et coût.

**3. Comment l'histoire reste-t-elle cohérente d'une semaine à l'autre ?**
Par une bible de l'histoire en JSON : personnages, lieux, objets, fils ouverts, résumé de chaque chapitre. Le scénariste la lit avant d'écrire, et elle est mise à jour à chaque chapitre. Côté images, la fiche du héros sert de référence à chaque illustration, et un contrôle de ressemblance régénère seulement l'image qui diverge.

**4. Comment adaptez-vous le texte au niveau de l'enfant ?**
Par trois moyens : la fiche (Léo déchiffre syllabe par syllabe), son dernier avis (« trop dur » ici) et les mesures de lisibilité. L'adaptateur règle la longueur, le vocabulaire et la part lue par l'enfant. À 6 ans, le parent lit le récit et l'enfant lit ses propres répliques.

**5. Et les données des enfants, la sécurité du contenu ?**
Aucune donnée d'enfant réel dans la démo : Léo est une fiche fictive du brief. Aucun secret dans le dépôt, chacun a son `.env`. Le relecteur a un critère « contenu adapté à l'âge », et une génération sous le seuil n'est jamais envoyée : elle passe au gestionnaire.

**6. Pourquoi un relecteur d'une autre famille de modèle ?**
Pour qu'un modèle ne valide pas son propre style. Et le niveau de lecture est mesuré par du code, pas seulement jugé.

**7. Qu'est-ce qui a été le plus dur ?**
L'intégration de 4 blocs écrits en parallèle (conflits sur `config.py` et le README), et la cohérence des images : fiches prises pour des scènes, corps mal placés, noms de fichiers accentués refusés par fal.

**Question bonus possible : est-ce réutilisable par G2M ?**
Oui : une simple boucle Python, des fichiers JSON sans base de données, des agents interchangeables, le code sous licence MIT, et la liste des modèles, bibliothèques, polices et images avec leurs licences dans le README.
