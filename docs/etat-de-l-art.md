# État de l'art

Note courte rédigée pendant le hackathon (12 décembre 2026). Elle situe le prototype par rapport à l'existant et justifie quelques choix techniques.

## 1. Services de livres personnalisés

| Service | Ce qu'il fait | Ce qui le distingue de notre prototype |
| --- | --- | --- |
| [Wonderbly](https://en.wikipedia.org/wiki/Wonderbly) (ex-Lost My Name, Londres, 2012) | Livres illustrés personnalisés au prénom de l'enfant, plus de 8 millions vendus, racheté par Penguin Random House en 2025 | Histoires écrites et dessinées à l'avance par des auteurs, personnalisées par assemblage. Un livre unique, pas de suite. |
| [MyKidStory](https://www.livreshebdo.fr/article/mykidstory-lia-pour-creer-des-histoires-personnalisees) (France, 2024) | Livres jeunesse générés par IA (Mistral, GPT, Llama), adaptés à l'âge et à l'apparence de l'enfant, papier ou numérique | Livre unique commandé par le parent. Pas de boucle avec l'enfant. |
| [Lumio Édition](https://www.parisselectbook.com/2026/11/17/livre-personnalise-enfant-lumio-edition/) (France, 2026) | Livre relié de 32 pages, histoire inventée avec l'enfant puis écrite et illustrée avec l'IA, pages vérifiées et refaites si besoin | Livre unique, la photo de l'enfant peut servir de modèle. |

**Notre angle.** Ces services vendent un objet unique, commandé par l'adulte. Le défi G2M vise un **feuilleton hebdomadaire** sur trois mois, où **l'enfant choisit la suite** et donne son avis sur la difficulté. L'enjeu n'est donc pas le livre, mais l'envie de lire la lettre suivante. Nous n'utilisons aucune photo d'enfant : le héros est un personnage dessiné à partir d'une fiche fictive.

## 2. Lisibilité en français pour les 6-12 ans

**Formules classiques.** Kandel et Moles (1958) ont adapté au français la formule de Flesch (longueur des mots et des phrases). Henry (1975) a proposé des formules par niveau scolaire. Ces formules ne comptent que des éléments de surface et prédisent mal la difficulté réelle : dans l'expérience de François et Fairon (2013), la formule de Kandel et Moles n'atteint qu'une corrélation de 0,55 avec le niveau attendu. Les travaux récents combinent beaucoup plus de variables (lexique, syntaxe, cohésion) par apprentissage automatique.

**Manulex.** [Manulex](http://www.manulex.org/fr/download.html) donne la fréquence de près de 48 900 formes de mots dans 54 manuels de lecture du CP au CM2, avec une fréquence par niveau (CP, CE1, CE2-CM2). C'est la référence pour savoir si un mot est familier à un enfant d'un âge donné. [Manulex-Infra](https://inframorph.github.io/infra/index.html) ajoute les correspondances graphèmes-phonèmes, utiles pour juger si un mot est déchiffrable par un lecteur de CP. Les deux sont sous licence Creative Commons **non commerciale** (BY-NC-SA) : un usage commercial par G2M demanderait l'accord des auteurs.

**Ce que nous en retenons.** Le niveau est mesuré par du code, pas seulement par un LLM (`src/storyletter/readability.py`) : mots par phrase, syllabes par mot (pyphen), part des mots rares dans Manulex pour la classe de l'enfant. L'adaptateur (Claude Haiku) ajuste le texte, et le relecteur note le niveau en s'appuyant sur ces mesures. L'avis de l'enfant (« trop facile », « parfait », « trop dur ») sert de vérité terrain d'une semaine à l'autre et fait évoluer la part du texte qu'il lit lui-même.

## 3. Boucles avec un LLM juge

**Le principe.** Un modèle écrit, un autre (ou le même) note selon une grille et renvoie des remarques, et l'écrivain réécrit. C'est l'idée de [Self-Refine](https://arxiv.org/abs/2303.17651) (Madaan et al., 2023), où le même modèle se critique et se corrige, et de l'évaluation par « LLM-as-a-judge » étudiée par [Zheng et al. (2023)](https://arxiv.org/abs/2306.05685) avec MT-Bench.

**Les biais connus.** Le [survey de Gu et al.](https://arxiv.org/abs/2411.15594) recense les biais des juges : position (dans une comparaison), longueur (préférence pour le texte le plus long), style, et **auto-préférence**, un modèle notant mieux les textes qui lui ressemblent ([Panickssery et al., 2024](https://arxiv.org/abs/2404.13076)). Il recommande une grille explicite, une échelle définie, une sortie au format fixe et une validation du juge sur des exemples.

**Nos choix.**
- Le relecteur vient d'une autre famille (OpenAI) que l'écrivain (Claude), pour limiter l'auto-préférence.
- Grille de six critères notés de 1 à 5, sortie JSON, avec un seuil (moyenne 4) et un plancher (aucun critère sous 3) pour qu'un bon score global ne cache pas un défaut grave.
- Chaque remarque vise un agent précis (scénariste, rédacteur, adaptateur, dessinateur) : seuls les agents visés refont leur travail, ce qui réduit le coût d'une itération.
- Trois itérations au plus, pour borner le coût et le temps. Chaque itération est conservée avec son score et son coût, ce qui permet de vérifier que la boucle améliore vraiment le texte.
- Limite assumée : la grille n'est pas encore calibrée sur des notes humaines.

## 4. Cohérence du personnage en génération d'images

**Le problème.** Un modèle de diffusion génère chaque image indépendamment : le héros change de visage, de coiffure ou de vêtements d'une illustration à l'autre, ce qui casse l'identification de l'enfant au personnage.

**Les approches.**
- **Personnalisation par entraînement** : DreamBooth, LoRA, Textual Inversion. Fidèles, mais un entraînement par personnage, trop lent et coûteux pour un héros nouveau chaque semaine.
- **Injection sans entraînement** : IP-Adapter, InstantID injectent l'image de référence dans le modèle. Rapides, mais les identités se mélangent quand plusieurs personnages sont dans la scène ([Wang et al., CharCom, 2025](https://arxiv.org/abs/2510.10135)).
- **Cohérence au sein d'une série** : [ConsiStory](https://arxiv.org/abs/2402.03286) (Tewel et al., 2024) et [StoryDiffusion](https://arxiv.org/abs/2405.01434) (Zhou et al., 2024) partagent l'attention entre les images générées ensemble.
- **Modèles multimodaux avec images de référence** : les modèles récents comme [Nano Banana](https://ai.google.dev/gemini-api/docs/image-generation) acceptent plusieurs images de référence (jusqu'à 14, dont quelques personnages) dans la même requête, sans entraînement.

**Notre choix.** Nano Banana, avec la fiche du héros (une image générée une fois, jamais une photo) envoyée en référence à chaque illustration, et une description textuelle fixe du héros et du style répétée dans chaque prompt. C'est la solution la plus simple à intégrer en une journée. Le jury juge la cohérence sur au moins deux illustrations du même héros.

## 5. Conditions des fournisseurs et mineurs

Un service destiné à des enfants doit respecter des règles en plus du RGPD.

- **Anthropic** autorise les produits pour mineurs via l'API, à condition d'ajouter des garde-fous : vérification de l'âge, modération et filtrage, signalement, information claire qu'il s'agit d'une IA ([guide Anthropic](https://support.claude.com/en/articles/9307344-responsible-use-of-anthropic-s-models-guidelines-for-organizations-serving-minors)).
- **OpenAI** demande des filtres adaptés à l'âge, un suivi avec signalement, et déconseille de traiter des données d'enfants de moins de 13 ans sans rétention zéro ([consignes moins de 18 ans](https://developers.openai.com/api/docs/guides/safety-checks/under-18-api-guidance)).
- **Google Gemini API** : les conditions consultées (version d'octobre 2025) interdisent d'utiliser l'API dans un service « destiné ou susceptible d'être utilisé par des moins de 18 ans ». Dans notre prototype, l'enfant ne parle jamais au modèle : il reçoit une lettre imprimée, et seul un adulte déclenche la génération. Avant une mise en production, il faudra vérifier les conditions en vigueur et, si besoin, passer par Vertex AI ou un autre modèle d'image.
- **Données** : le prototype n'utilise aucune donnée réelle d'enfant. Les services gratuits de l'API Gemini peuvent utiliser les entrées pour entraîner leurs modèles : en production, il faudra un compte payant et ne transmettre que le strict nécessaire (prénom fictif ou pseudonyme, aucune photo).

## Sources

- Lété, B., Sprenger-Charolles, L., & Colé, P. (2004). MANULEX: A grade-level lexical database from French elementary school readers. *Behavior Research Methods, Instruments, & Computers*, 36(1), 156-166. [doi:10.3758/BF03195560](https://doi.org/10.3758/BF03195560)
- Peereman, R., Lété, B., & Sprenger-Charolles, L. (2007). Manulex-Infra. *Behavior Research Methods*, 39, 579-589. [doi:10.3758/BF03193029](https://doi.org/10.3758/BF03193029)
- François, T., & Fairon, C. (2013). Les apports du TAL à la lisibilité du français langue étrangère. *TAL*, 54(1), 171-202. [PDF](https://aclanthology.org/2013.tal-1.6.pdf)
- Madaan, A. et al. (2023). Self-Refine: Iterative Refinement with Self-Feedback. [arXiv:2303.17651](https://arxiv.org/abs/2303.17651)
- Zheng, L. et al. (2023). Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. [arXiv:2306.05685](https://arxiv.org/abs/2306.05685)
- Panickssery, A., Bowman, S., & Feng, S. (2024). LLM Evaluators Recognize and Favor Their Own Generations. [arXiv:2404.13076](https://arxiv.org/abs/2404.13076)
- Gu, J. et al. (2024-2025). A Survey on LLM-as-a-Judge. [arXiv:2411.15594](https://arxiv.org/abs/2411.15594)
- Tewel, Y. et al. (2024). Training-Free Consistent Text-to-Image Generation (ConsiStory). [arXiv:2402.03286](https://arxiv.org/abs/2402.03286)
- Zhou, Y. et al. (2024). StoryDiffusion: Consistent Self-Attention for Long-Range Image and Video Generation. [arXiv:2405.01434](https://arxiv.org/abs/2405.01434)
- Wang, Z. et al. (2025). CharCom: Composable Identity Control for Multi-Character Story Illustration. [arXiv:2510.10135](https://arxiv.org/abs/2510.10135)
- Google. Nano Banana image generation, documentation de l'API Gemini. <https://ai.google.dev/gemini-api/docs/image-generation>
