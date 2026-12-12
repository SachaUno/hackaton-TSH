"""Jeu de données fictif du back office.

Les dix histoires, leurs statuts, dates d'envoi et relances viennent du brief du
défi. Les familles, dates d'abonnement, titres, notes et coûts sont inventés.
Aucune donnée réelle : adresses en example.org.

Une note se lit sur six chiffres, dans l'ordre de CRITERIA.
"""

from __future__ import annotations

TODAY = "2026-12-12"
SEASON_LENGTH = 12

CRITERIA = [
    ("envie_de_lire", "Envie de lire la suite", 2),
    ("respect_du_choix", "Respect du choix de l'enfant", 1),
    ("coherence", "Cohérence avec l'histoire", 2),
    ("niveau_de_lecture", "Niveau de lecture", 1),
    ("adapte_a_l_age", "Contenu adapté à l'âge", 1),
    ("visuel", "Héros reconnaissable, style respecté", 1),
]

FAMILIES = [
    {"id": "delorme", "name": "Delorme", "parent": "Camille Delorme", "city": "Toulouse", "since": "2026-10-10"},
    {"id": "vasseur", "name": "Vasseur", "parent": "Julien Vasseur", "city": "Colomiers", "since": "2026-12-08"},
    {"id": "aubert", "name": "Aubert", "parent": "Sophie Aubert", "city": "Muret", "since": "2026-07-20"},
    {"id": "chevallier", "name": "Chevallier", "parent": "Marc Chevallier", "city": "Blagnac", "since": "2026-10-31"},
    {"id": "perrin", "name": "Perrin", "parent": "Nadia Perrin", "city": "Albi", "since": "2026-07-06"},
    {"id": "lemaire", "name": "Lemaire", "parent": "Thomas Lemaire", "city": "Montauban", "since": "2026-11-20"},
    {"id": "garnier", "name": "Garnier", "parent": "Élise Garnier", "city": "Balma", "since": "2026-10-20"},
    {"id": "rousseau", "name": "Rousseau", "parent": "Karim Rousseau", "city": "Tournefeuille", "since": "2026-09-28"},
    {"id": "marchand", "name": "Marchand", "parent": "Claire Marchand", "city": "Castres", "since": "2026-03-02"},
]


def _ch(title, marks, rounds=1, feedback=None, choice=None):
    return {"title": title, "marks": marks, "rounds": rounds, "feedback": feedback, "choice": choice}


def _story(sid, family, name, age, school, universe, style, status, chapter, last_sent,
           chapters, reminders=0, past=(), traits=""):
    return {
        "id": sid, "family": family, "name": name, "age": age, "school": school,
        "universe": universe, "style": style, "status": status, "chapter": chapter,
        "last_sent": last_sent, "reminders": reminders, "past": list(past),
        "traits": traits, "chapters": chapters,
    }


STORIES = [
    _story("leo", "delorme", "Léo", 6, "CP", "Médiéval", "BD européenne", "a_generer", 4, "2026-12-05",
           traits="Prudent, curieux, pose mille questions",
           chapters=[
               _ch("La couronne a disparu", "544454", feedback="parfait"),
               _ch("L'enquête au château", "444554", 2, "parfait", "Chercher dans la salle du trône"),
               _ch("La trappe sous la tour", "545344", 2, "trop_dur", "Chercher Moustache près de la tour"),
           ]),
    _story("nina", "vasseur", "Nina", 9, "CM1", "Aventure", "BD européenne", "a_generer", 1, None,
           traits="Téméraire, bavarde, collectionne les cailloux", chapters=[]),
    _story("adam", "vasseur", "Adam", 6, "CP", "Espace", "Comic US", "a_envoyer", 1, None,
           traits="Calme, adore les robots", chapters=[_ch("Le robot qui éternue", "544454", 2)]),
    _story("ines", "aubert", "Inès", 7, "CE1", "Espace", "Comic US", "a_generer", 7, "2026-12-04",
           traits="Fonceuse, drôle, déteste perdre",
           past=[{"universe": "Médiéval", "ended": "2026-10-23"}],
           chapters=[
               _ch("Le signal inconnu", "444444", feedback="parfait"),
               _ch("Cap sur la planète grise", "454444", feedback="trop_facile", choice="Répondre au signal"),
               _ch("Atterrissage mouvementé", "545444", 2, "parfait", "Se poser près de la montagne"),
               _ch("Les traces dans le sable", "454454", feedback="parfait", choice="Explorer à pied"),
               _ch("Le vaisseau de Papi Jo", "554454", 2, "parfait", "Suivre la lumière"),
               _ch("Le message effacé", "555454", feedback="parfait", choice="Entrer dans le vaisseau"),
           ]),
    _story("sacha", "chevallier", "Sacha", 7, "CE1", "Ninja", "Manga", "a_generer", 2, "2026-12-05",
           traits="Rêveur, inventif, ami des animaux",
           chapters=[_ch("Le rouleau secret", "544444", 2, "trop_facile")]),
    _story("lou", "perrin", "Lou", 8, "CE2", "Médiéval", "BD européenne", "a_relire", 9, "2026-12-04",
           traits="Têtue, généreuse, parle aux chevaux",
           past=[{"universe": "Vie quotidienne", "ended": "2026-10-16"}],
           chapters=[
               _ch("Le cheval sans cavalier", "545454", feedback="parfait"),
               _ch("La forge endormie", "444454", 2, "parfait", "Suivre le cheval"),
               _ch("Le forgeron inquiet", "444444", feedback="parfait", choice="Entrer dans la forge"),
               _ch("La clé en deux morceaux", "455444", 2, "trop_facile", "Écouter le forgeron"),
               _ch("Le pont qui grince", "544444", feedback="parfait", choice="Chercher la deuxième moitié"),
               _ch("La gardienne du pont", "434444", 3, "trop_dur", "Traverser quand même"),
               _ch("L'énigme de la gardienne", "344444", 3, "parfait", "Répondre à l'énigme"),
               _ch("La porte de la vieille écurie", "444544", 2, "parfait", "Utiliser la clé"),
               _ch("Le poulain dans la nuit", "444344", 3, None, "Entrer avec une lanterne"),
           ]),
    _story("hugo", "lemaire", "Hugo", 8, "CE2", "Aventure", "BD européenne", "en_attente", 3, "2026-12-09",
           traits="Joueur, un peu peureux, fort en cartes",
           chapters=[
               _ch("La carte dans le grenier", "544454", feedback="parfait"),
               _ch("Le bateau de la rivière", "444444", 2, "parfait", "Partir vers le moulin"),
               _ch("Le gardien du moulin", "545454", 1, None, "Monter dans la barque"),
           ]),
    _story("jade", "garnier", "Jade", 10, "CM2", "Ninja", "Manga", "en_attente", 6, "2026-11-30",
           traits="Précise, discrète, ne renonce jamais",
           chapters=[
               _ch("L'épreuve du silence", "444454", feedback="parfait"),
               _ch("Le maître disparu", "454444", feedback="trop_facile", choice="Passer l'épreuve"),
               _ch("Les trois lanternes", "444344", 2, "parfait", "Fouiller le dojo"),
               _ch("Le toit sous la pluie", "434444", 3, "parfait", "Suivre la lanterne rouge"),
               _ch("La lettre codée", "445444", 2, "trop_facile", "Monter sur le toit"),
               _ch("Le passage derrière la cascade", "343444", 3, None, "Déchiffrer la lettre"),
           ]),
    _story("noe", "rousseau", "Noé", 9, "CM1", "Vie quotidienne", "BD européenne", "en_attente", 5, "2026-11-07",
           reminders=3, traits="Bricoleur, moqueur, adore son vélo",
           chapters=[
               _ch("Le vélo introuvable", "444444", feedback="parfait"),
               _ch("L'indice de la boulangère", "434444", 2, "parfait", "Demander aux voisins"),
               _ch("La cabane du square", "343444", 3, "trop_dur", "Retourner au square"),
               _ch("Le mot sous la porte", "334443", 3, "trop_dur", "Attendre le soir"),
               _ch("La réunion secrète", "344443", 3, None, "Lire le mot"),
           ]),
    _story("maya", "marchand", "Maya", 8, "CE2", "Aventure", "BD européenne", "terminee", 12, "2026-12-02",
           traits="Observatrice, gourmande, chante tout le temps",
           past=[{"universe": "Espace", "ended": "2026-06-03"}, {"universe": "Médiéval", "ended": "2026-09-02"}],
           chapters=[
               _ch("La bouteille sur la plage", "544454", feedback="parfait"),
               _ch("L'île aux trois rochers", "545454", feedback="parfait", choice="Ouvrir la bouteille"),
               _ch("Le perroquet bavard", "554454", 2, "trop_facile", "Prendre la barque"),
               _ch("La grotte des échos", "445444", feedback="parfait", choice="Suivre le perroquet"),
               _ch("Le pont de lianes", "545444", 2, "parfait", "Chanter dans la grotte"),
               _ch("La vieille boussole", "444544", feedback="parfait", choice="Passer le pont"),
               _ch("La nuit des crabes", "554454", feedback="parfait", choice="Suivre la boussole"),
               _ch("Le coffre sans serrure", "445454", 2, "parfait", "Allumer un feu"),
               _ch("La chanson du capitaine", "554554", feedback="trop_facile", choice="Chanter au coffre"),
               _ch("La tempête", "545444", 2, "parfait", "Chercher le capitaine"),
               _ch("Le secret de l'île", "555454", feedback="parfait", choice="S'abriter dans la grotte"),
               _ch("Le retour de Maya", "555554", feedback="parfait", choice="Rapporter le trésor"),
           ]),
]


def _p(text, speaker=None):
    return {"reader": "parent", "speaker": speaker, "text": text}


def _c(speaker, text):
    return {"reader": "child", "speaker": speaker, "text": text}


# Texte complet des chapitres qui attendent le gestionnaire.
TEXTS = {
    ("lou", 9): {
        "hook": "Dans la paille, deux grands yeux regardent Lou. Ce n'est pas un chat !",
        "segments": [
            _p("Lou lève sa lanterne. L'écurie sent le foin sec et le vieux cuir. Au fond, la paille remue toute seule."),
            _c("Lou", "Il y a quelqu'un ?"),
            _p("Un petit museau sort de la paille. C'est un poulain gris, pas plus haut qu'une chaise. Il tremble sur ses longues pattes."),
            _c("Lou", "N'aie pas peur. Je suis là."),
            _p("Autour de son cou, une ficelle rouge retient une médaille. Lou reconnaît le dessin gravé dessus : c'est le même que sur la clé du forgeron."),
            _p("Ce poulain appartient à la maison de la gardienne !", "Le forgeron"),
            _c("Lou", "Alors on le ramène chez lui."),
            _p("Dehors, quelqu'un siffle trois fois. Le poulain dresse les oreilles, et la porte de l'écurie se referme d'un coup."),
        ],
        "moments": [
            "Lou, lanterne levée, découvre le poulain gris dans la paille de l'écurie.",
            "La porte de l'écurie se referme, la médaille brille au cou du poulain.",
        ],
        "options": ["Appeler le siffleur par la fente de la porte.", "Chercher une autre sortie avec le poulain."],
        "remarks": {
            "niveau_de_lecture": "La phrase sur la médaille est trop longue pour un CE2 qui cale. La couper en deux.",
        },
        "summary": "Trois itérations sans que tous les critères passent le seuil. La fin donne envie, la phrase de la médaille reste longue.",
    },
    ("adam", 1): {
        "hook": "ATCHOUM ! Le robot d'Adam éternue des étoiles !",
        "segments": [
            _p("Sur la station Lune Bleue, tout dort. Tout, sauf le petit robot Bip."),
            _c("Adam", "Bip, ça va ?"),
            _p("Bip secoue sa tête ronde. ATCHOUM ! Une pluie d'étoiles dorées sort de son nez."),
            _c("Adam", "Oh ! Des étoiles !"),
            _p("Les étoiles filent vers la grande porte. Une à une, elles dessinent une flèche."),
            _c("Adam", "Suis-moi, Bip."),
            _p("Derrière la porte, une voix toute petite dit : « Enfin, vous voilà. »"),
        ],
        "moments": [
            "Adam et le robot Bip sous une pluie d'étoiles dorées, dans la station.",
            "La flèche d'étoiles devant la grande porte.",
        ],
        "options": ["Ouvrir la porte tout de suite.", "Demander d'abord qui parle."],
        "remarks": {},
        "summary": "Héros reconnaissable, phrases courtes, fin qui donne envie.",
    },
}
