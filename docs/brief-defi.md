# Le défi G2M Solutions : la lettre dont l'enfant est le héros

Hackathon Hypersphere « AI Agents for Good », samedi 12 décembre 2026, The Social Hub Toulouse.
Défi proposé par G2M Solutions.

> Ce brief est public. Il ne contient aucune information confidentielle ni donnée personnelle.

## Le projet en deux phrases

Un feuilleton illustré, envoyé par courrier ou par mail, dont l'enfant est le héros : une lettre par semaine, à son nom, pendant une saison de trois mois. Il s'adresse aux apprentis lecteurs du CP au CM2 qui n'aiment pas lire, et à leurs parents.

## La problématique

Pour un enfant de 6 à 12 ans qui n'aime pas lire, la lecture est une corvée. Il préfère un écran, et le parent qui l'impose devient le méchant. Les applis aident à lire, mais elles restent sur un écran. Les livres personnalisés sont de beaux objets, mais ils ne créent pas de rendez-vous et ne s'adaptent pas au niveau de l'enfant.

**Comment donner à cet enfant l'envie d'ouvrir une lettre, puis d'en lire un peu plus à chaque fois, sans qu'il touche un écran ?**

## Ce que nous valorisons avant tout

Lisez ceci avant le reste. C'est ce qui départagera les équipes.

1. **Des histoires qu'un enfant a envie de lire.** Pas un texte correct, une histoire qu'on a hâte de continuer. Si un enfant de 7 ans ne réclame pas la lettre suivante, le reste ne compte pas.
2. **La cohérence de l'histoire.** Le chapitre suit le choix de l'enfant et ne contredit pas ce qui précède. Les personnages gardent leur caractère.
3. **La cohérence des visuels.** Le héros reste reconnaissable d'une illustration à l'autre, dans le même style, tout au long de la saison.

Le reste de ce brief décrit le cadre et donne des exemples. **Les exemples sont des pistes, pas des consignes.** Si votre équipe voit une meilleure façon de faire, prenez-la et expliquez pourquoi. C'est comme ça que vous vous démarquerez.

## Une lettre, par exemple

Voici une façon possible de construire une lettre. Vous pouvez la changer.

1. **Une première page lisible en dix secondes** : une phrase d'accroche en gros caractères.
2. **Une lecture à plusieurs voix** : le parent lit le récit, l'enfant lit les répliques de son héros, repérées par une police dédiée. Faites parler l'enfant. L'histoire peut aussi faire parler **plusieurs enfants** : des frères et sœurs, des copains, chacun avec ses répliques à lire.
3. **Le choix de la suite** : l'enfant choisit ce qui arrive ensuite et peut dire si la lettre était « trop facile », « parfaite » ou « trop dure ». Comment ce choix revient au service, c'est à vous de voir. Un QR code est une option parmi d'autres, pas une obligation.
4. **Un message à décoder** : une énigme sur papier occupe l'enfant jusqu'à la lettre suivante.
5. **Une lettre suivante adaptée** : elle suit le choix de l'enfant et ajuste son niveau (longueur, vocabulaire, taille de police, part d'images, part lue par l'enfant).

Le héros ressemble à l'enfant, ses proches deviennent des personnages, et il choisit son univers : médiéval, espace, ninja, aventure, vie quotidienne, ou un autre.

## Le défi : des agents qui écrivent et dessinent la suite (et, en bonus, un backoffice pour les suivre)

Chaque lettre dépend du choix fait à la lettre précédente. Elle ne peut donc pas être préparée à l'avance : son texte et ses illustrations sont générés à la demande par des agents IA, qui se corrigent entre eux jusqu'à atteindre la qualité voulue. La personne qui gère le service doit ensuite voir où en est chaque histoire et vérifier ce que l'IA a produit avant l'envoi.

**En une journée, prototyper un workflow d'agents IA qui génère le chapitre suivant d'une histoire, texte et illustrations, à partir du choix de l'enfant. Des histoires cohérentes, que des enfants ont vraiment envie de lire.**

C'est le cœur du défi, et c'est ce que le jury regardera d'abord.

Le backoffice (partie 2) est un **bonus**. Un vrai backoffice demande du temps, et une journée est courte. Une équipe qui ne fait que la partie 1, mais la fait bien, rend un projet complet. Si vous avez du temps en plus, le backoffice est un bon moyen de vous démarquer.

### Partie 1 : le workflow de génération

**Ce qui entre, par exemple**
- La fiche du héros : prénom, apparence, caractère, proches, niveau de lecture.
- L'univers, le style graphique et le résumé des chapitres précédents.
- Le choix de l'enfant, parmi les options proposées ou sous forme d'idée libre.
- Son avis sur la lettre précédente.

Pour un premier chapitre, il n'y a ni résumé, ni choix, ni avis : le workflow part de la fiche du héros, de son univers et de son style graphique.

**Ce qui sort, au minimum**
- Le texte du chapitre suivant, avec ce que lit le parent et ce que lit l'enfant (ou les enfants).
- Les illustrations du chapitre.
- Les options de choix pour la suite.
- De quoi assurer la continuité à la génération suivante (un résumé, une mémoire, ce que vous voulez).
- Le score final, le nombre d'itérations et le coût de la génération.

**Un découpage en agents possible.** Il est donné à titre indicatif : le nombre d'agents, leur rôle et les outils sont libres.

| Agent | Rôle |
|---|---|
| **Scénariste** | Décide de ce qui se passe dans le chapitre, en respectant le choix de l'enfant et la continuité de l'histoire. |
| **Rédacteur** | Écrit le chapitre à plusieurs voix. |
| **Adaptateur de niveau** | Ajuste la longueur, le vocabulaire et la part lue par l'enfant selon son niveau et son dernier avis. |
| **Dessinateur** | Crée le visuel de référence du héros, puis illustre chaque chapitre. Le héros reste reconnaissable d'une lettre à l'autre, et le style graphique reste le même toute la saison (manga, comic US, BD européenne…). |
| **Relecteur** | Note le chapitre, texte et illustrations, et explique ce qui doit être amélioré. |

**Une génération n'échoue pas : elle boucle jusqu'à un score minimum.**

- Le relecteur note chaque version du chapitre et indique quoi corriger.
- Tant que le score minimum n'est pas atteint, le workflow renvoie le travail aux agents concernés, avec les remarques.
- Le score minimum et le nombre maximal d'itérations sont réglables.
- Chaque itération est conservée avec son score et son coût, pour voir si la boucle converge.
- Si le score n'est pas atteint au bout du nombre maximal d'itérations, le chapitre passe au gestionnaire avec son meilleur score et les remarques. C'est un passage de relais, pas un échec.

**Votre grille de score.** Chaque équipe propose la sienne. Quelques questions possibles :

- L'enfant aurait-il envie de lire la suite ?
- Le chapitre suit-il le choix de l'enfant ?
- Reste-t-il cohérent avec les chapitres précédents ?
- Le niveau de lecture est-il le bon ?
- Le contenu convient-il à l'âge de l'enfant ?
- Le héros ressemble-t-il à sa fiche et à ses illustrations précédentes ?
- Le style graphique est-il respecté ?

### Partie 2 (bonus) : le backoffice

*Facultatif. À faire seulement si la partie 1 tient debout.*

Le backoffice est l'outil du gestionnaire du service. Ni l'enfant ni le parent n'y ont accès. Il sert à trois choses. La forme est libre.

| Besoin | Ce qu'on veut voir |
|---|---|
| **1. Suivre toutes les histoires** | Où en est chaque histoire (enfant, univers, chapitre en cours, statut) et surtout ce qu'elle attend, et de qui : un agent, le gestionnaire ou la famille. |
| **2. Suivre une génération en cours** | L'agent actif, l'itération, le score de chaque itération, les remarques du relecteur, le coût cumulé. |
| **3. Vérifier les contenus nouveaux** | Avant l'envoi, le gestionnaire relit ce que l'IA vient de générer : texte, illustrations, score, remarques. Il valide, ou renvoie en génération avec un commentaire. |

**Le coût d'une génération** doit être visible : durée, nombre d'itérations, nombre d'appels d'IA, coût estimé en euros, par chapitre et en cumul par histoire.

**Des statuts possibles pour une histoire**, à adapter :

1. **Lettre à générer** : le choix est arrivé, ou l'histoire commence.
2. **Lettre à relire** : le texte et les images attendent le gestionnaire.
3. **Lettre à envoyer** : validée, pas encore partie.
4. **En attente du choix** : envoyée, la famille n'a pas encore répondu.
5. **À relancer** : le délai d'attente est dépassé.
6. **En pause** : plusieurs relances sans réponse.
7. **Terminée** : le dernier chapitre a été lu.

### Pour aller plus loin

Une équipe qui a de l'avance peut ajouter une brique de son choix. Quelques idées :

| Piste | Idée |
|---|---|
| **A. Les relances** | Relancer le parent quand aucun choix n'est revenu après un délai, et compter les relances. |
| **B. Le parcours d'un enfant** | Une fiche par enfant : histoires lues, chapitres, historique de ses choix et de ses avis. |
| **C. La mise en page** | Un agent qui assemble texte et illustrations en une lettre de 2 à 3 pages A4 prête à imprimer. |
| **D. Le retour du choix** | Du papier au lancement de la génération : recueillir le choix, l'avis et une idée libre, puis déclencher le workflow. |
| **E. Le message à décoder** | Une énigme adaptée au niveau de l'enfant, dont la solution peut influencer l'histoire. |
| **F. L'arbre de chapitres** | Réutiliser un chapitre validé quand un autre enfant fait le même choix, en ne changeant que les prénoms et les proches. |
| **G. Le modèle économique** | Combien coûte une saison, à quel prix la vendre, à qui. **C'est un bonus** : il ne remplace pas la qualité des histoires. |

## Périmètre

**Dans le périmètre**
- Le workflow d'agents qui génère le texte et les illustrations du chapitre suivant.
- La boucle de relecture avec score minimum.
- En bonus, le backoffice : vue des histoires, suivi d'une génération, vérification des contenus, coût.

**Hors périmètre**
- Paiement, abonnement et facturation.
- Impression, mise sous pli et envoi postal.
- Campagnes marketing et réseaux sociaux.
- Toute interface destinée à l'enfant sur écran.
- Gestion des comptes : un seul gestionnaire suffit.

## Contraintes

- **Aucune donnée d'enfant réel** : ni photo, ni prénom associé à une personne existante. Utilisez les fiches fictives ci-dessous ou inventez-en. Si vous partez d'une photo pour le héros, elle doit être fictive ou générée.
- **Contenu adapté aux 6-12 ans**, en français.
- **Format papier** pour les lettres : lisibles une fois imprimées sur une imprimante domestique.
- **Transparence sur les outils** : listez dans le dépôt les modèles d'IA, bibliothèques, polices et images utilisés, avec leur licence.
- **Pas de clé d'API ni de secret** dans le dépôt.

## Ce qu'on attend à 16 h

- **Une démo de 4 minutes, puis 3 minutes de questions du jury.** Partez d'une des situations de départ ci-dessous (ou de la vôtre), lancez la génération, montrez les itérations et le score, et faites lire le chapitre obtenu. Si vous avez fait le backoffice, montrez-y la validation du chapitre et l'histoire qui change de statut.
- **Deux choix différents pour la même situation**, pour montrer que le choix change vraiment l'histoire.
- **Le même héros dans au moins deux illustrations**, pour montrer qu'il reste reconnaissable.
- **Le coût constaté** d'une génération complète.
- **Le code dans un dépôt**, avec un README qui explique comment le lancer et ce qui reste à faire.

## Ce qui fera la différence

Par ordre d'importance :

1. **L'envie de lire** : un enfant voudrait-il vraiment la lettre suivante ?
2. **La cohérence de l'histoire** : le chapitre suit-il le choix de l'enfant, sans contredire ce qui précède ?
3. **La cohérence des visuels** : est-ce bien le même héros, dans le même style, d'une illustration à l'autre ?
4. **La justesse du niveau** : un enfant de CP peut-il vraiment lire sa part ?
5. **La pertinence du score** : un chapitre bien noté est-il réellement bon, et la boucle améliore-t-elle le résultat ?
6. **Le coût** : combien coûte un chapitre, en temps et en euros, boucles comprises ?
7. **La réutilisabilité** : le prototype peut-il être repris après le hackathon ?

Deux bonus, qui comptent moins que tout ce qui précède : **le backoffice** (voit-on en un coup d'œil où en est chaque histoire et ce qu'elle attend ?) et **le modèle économique**. Un projet sans backoffice n'est pas un projet inachevé.

## Jeu de données fictif

### Fiches héros

| | Héros 1 | Héros 2 | Héros 3 | Héros 4 |
|---|---|---|---|---|
| **Prénom** | Léo | Inès | Sacha | Nina |
| **Âge et classe** | 6 ans, CP | 7 ans, CE1 | 7 ans, CE1 | 9 ans, CM1 |
| **Niveau de lecture** | Déchiffre des mots simples, syllabe par syllabe | Lit des phrases courtes, lentement | Lit couramment, mais se décourage vite | Lit seule des textes courts, bute sur les mots longs |
| **Apparence** | Cheveux bruns bouclés, lunettes rondes rouges, une dent en moins | Cheveux noirs longs en tresse, taches de rousseur, salopette jaune | Cheveux blonds courts, pansement sur le genou, sweat à capuche vert | Cheveux roux mi-longs, bandana bleu, sac à dos trop grand |
| **Caractère** | Prudent, curieux, pose mille questions | Fonceuse, drôle, déteste perdre | Rêveur, inventif, ami des animaux | Téméraire, bavarde, collectionne les cailloux |
| **Univers choisi** | Médiéval | Espace | Ninja | Aventure |
| **Style graphique** | BD européenne | Comic US | Manga | BD européenne |
| **Proches à intégrer** | Sa maîtresse Mme Dupuis, son copain Tom, son chat Moustache | Sa grande sœur Lina, son papi Jo | Sa copine Zoé, son chien Biscuit | Son petit frère Malo, sa mamie Rose |

### Situations de départ pour le workflow

| | Nina, chapitre 1 | Léo, chapitre 4 | Inès, chapitre 7 | Sacha, chapitre 2 |
|---|---|---|---|---|
| **Résumé des chapitres précédents** | Aucun : c'est le premier chapitre. | Le chevalier Léo et son écuyer Tom ont découvert que la couronne de la Reine Dupuis a disparu. Le chat Moustache les a menés jusqu'à une trappe sous la tour du château. | La capitaine Inès et sa copilote Lina ont capté un signal venu d'une planète inconnue. En se posant, elles ont trouvé le vieux vaisseau de Papi Jo, vide, avec un message à moitié effacé. | Le jeune ninja Sacha a reçu un rouleau secret de son maître. La nuit même, quelqu'un a essayé de le voler dans le dojo. Biscuit a aboyé, le voleur s'est enfui. |
| **Options proposées** | Aucune. | 1. Descendre par la trappe. 2. Prévenir la Reine d'abord. | 1. Suivre les traces dans le sable. 2. Réparer la radio du vaisseau. | 1. Suivre la piste avec Biscuit. 2. Ouvrir le rouleau avec Zoé. |
| **Choix de l'enfant** | Aucun : l'histoire part de la fiche du héros et de son univers. | Option 1 | Idée libre : « on demande au robot du vaisseau » | Option 2 |
| **Avis sur la lettre précédente** | Aucun. | Trop dur | Parfait | Trop facile |

### Histoires en cours au 12 décembre 2026, pour le backoffice

Une saison compte 12 chapitres. Ces dix histoires couvrent tous les statuts. Complétez librement pour tester avec plus de volume.

| Enfant | Univers | Chapitre | Statut | Ce qu'elle attend | Dernière lettre envoyée | Relances | Histoires déjà terminées |
|---|---|---|---|---|---|---|---|
| Nina | Aventure | 1 / 12 | Lettre à générer | Les agents | aucune | 0 | 0 |
| Léo | Médiéval | 4 / 12 | Lettre à générer | Les agents | 5 décembre | 0 | 0 |
| Inès | Espace | 7 / 12 | Lettre à générer | Les agents | 4 décembre | 0 | 1 |
| Sacha | Ninja | 2 / 12 | Lettre à générer | Les agents | 5 décembre | 0 | 0 |
| Lou | Médiéval | 9 / 12 | Lettre à relire | Le gestionnaire | 4 décembre | 0 | 1 |
| Adam | Espace | 1 / 12 | Lettre à envoyer | Le gestionnaire | aucune | 0 | 0 |
| Hugo | Aventure | 3 / 12 | En attente du choix | La famille | 9 décembre | 0 | 0 |
| Jade | Ninja | 6 / 12 | À relancer | La famille | 30 novembre | 0 | 0 |
| Noé | Vie quotidienne | 5 / 12 | En pause | La famille | 7 novembre | 3 | 0 |
| Maya | Aventure | 12 / 12 | Terminée | Rien | 2 décembre | 0 | 2 |

## Cadre de participation

Le code original et sa documentation technique sont remis à G2M Solutions sous licence MIT, avec l'accord de chaque contributeur, selon l'accord de participation présenté par Hypersphere. Les auteurs restent titulaires de leurs droits.
