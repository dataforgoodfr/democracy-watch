import pytest

from projection.algorithms.base import Change
from projection.algorithms.regex_v1 import RegexV1, join, parts, quotes
from projection.eval.formats import tracked, untracked

ENTREE = [
    {"numero": "PREMIER", "lignes": ["Le chat dort.", "Le chien mange vite.", "Le lapin court."]},
    {"numero": "2", "lignes": ["Texte 2."]},
]


def predict(amendements):
    """La prédiction au format du corpus."""
    return [untracked(a) for a in RegexV1().predict([tracked(a) for a in ENTREE], amendements)]


def adopte(dispositif, article_vise="ART. PREMIER", tri="a"):
    return {
        "article_vise": article_vise,
        "dispositif": dispositif,
        "sort": "Adopté",
        "parent_uid": None,
        "id_identique": None,
        "tri_amendement": tri,
    }


def premier(*dispositifs):
    amendements = [adopte(d, tri=str(i)) for i, d in enumerate(dispositifs)]
    return predict(amendements)[0]["lignes"]


def test_quotes_garde_les_citations_imbriquees():
    assert quotes("substituer aux mots : « a « b » » les mots : « c ».") == (
        "substituer aux mots : «» les mots : «».",
        ["a « b »", "c"],
    )


def test_parts_decoupe_les_parties_hors_des_citations():
    lignes = ["I. – À l'alinéa 1, supprimer le mot : « chat ».", "« II. – Cité »"]
    lignes.append("II. – En conséquence, à l'alinéa 2, supprimer le mot : « vite ».")
    assert parts(lignes) == [
        "À l'alinéa 1, supprimer le mot : « chat ».\n« II. – Cité »",
        "à l'alinéa 2, supprimer le mot : « vite ».",
    ]


def test_join_sans_espace_devant_la_virgule():
    assert join("Le chat ", ", gris,", "dort") == "Le chat, gris, dort"


@pytest.mark.parametrize(
    ("dispositif", "attendu"),
    [
        (
            "<p>À l’alinéa 2, substituer au mot : « chien » le mot : « loup ».</p>",
            "Le loup mange vite.",
        ),
        (
            "<p>À l’alinéa 2, après le mot : « chien », insérer les mots : « noir ».</p>",
            "Le chien noir mange vite.",
        ),
        (
            "<p>À l’alinéa 2, avant le mot : « vite », insérer le mot : « très ».</p>",
            "Le chien mange très vite.",
        ),
        ("<p>À l’alinéa 2, supprimer le mot : « vite ».</p>", "Le chien mange."),
        ("<p>Compléter l’alinéa 2 par les mots : « et bien ».</p>", "Le chien mange vite et bien."),
        (
            "<p>Compléter l’alinéa 2 par la phrase suivante : « Il dort ».</p>",
            "Le chien mange vite. Il dort.",
        ),
        (
            "<p>Après le mot : « mange », rédiger ainsi la fin de l’alinéa 2 : « peu ».</p>",
            "Le chien mange peu",
        ),
        (
            "<p>Au début de l’alinéa 2, insérer la mention : « I. – ».</p>",
            "I. – Le chien mange vite.",
        ),
    ],
)
def test_operations_sur_les_mots(dispositif, attendu):
    assert premier(dispositif)[1] == attendu


def test_numeros_d_alinea_de_l_entree_malgre_les_insertions():
    lignes = premier(
        "<p>Après l’alinéa 1, insérer l’alinéa suivant :</p><p>« Le loup hurle. »</p>",
        "<p>Supprimer l’alinéa 2.</p>",
        "<p>Rédiger ainsi l’alinéa 3 :</p><p>« Le lapin saute. »</p>",
    )
    assert lignes == ["Le chat dort.", "Le loup hurle.", "Le lapin saute."]


def test_amendement_en_plusieurs_parties_et_meme_alinea():
    dispositif = (
        "<p>I. – À l’alinéa 1, substituer au mot : « chat » le mot : « tigre ».</p>"
        "<p>II. – En conséquence, au même alinéa, substituer au mot : « dort » le mot : « va ».</p>"
    )
    assert premier(dispositif)[0] == "Le tigre va."


def test_partie_non_reconnue_ignoree_et_article_inchange():
    sortie = predict([adopte("<p>À l’alinéa 2, supprimer le mot : « absent ».</p>")])
    assert sortie == ENTREE


def test_v0_toujours_couvert():
    amendements = [
        adopte("<p>Supprimer cet article.</p>", "ART. 2"),
        adopte("<p>Le Gouvernement remet un rapport.</p>", "APRÈS ART. 2"),
    ]
    sortie = predict(amendements)
    assert sortie[1] == {"numero": "2", "lignes": [], "supprime": True}
    assert sortie[2] == {"numero": None, "lignes": ["Le Gouvernement remet un rapport."]}


@pytest.mark.parametrize(
    "dispositif",
    [
        "Rédiger ainsi l’intitulé du titre IV : « Renforcer la place des agriculteurs »",
        "Compléter l’intitulé du chapitre II par les mots : « et des familles »",
        "Au titre du chapitre II, après le mot : « antisémites », insérer le mot : « racistes ».",
        "À l’intitulé du titre, supprimer le mot : « national ».",
        "Chapitre IV : Soutenir les territoires",
        "Supprimer ce titre.",
    ],
)
def test_division_n_est_pas_un_article(dispositif):
    amendements = [adopte(f"<p>{dispositif}</p>", "AVANT ART. 2")]
    assert len(predict(amendements)) == len(ENTREE)


@pytest.mark.parametrize(
    "dispositif",
    [
        "L’intitulé du chapitre II du titre III du code civil est ainsi rédigé : « Des biens »",
        "Au titre de l’année 2026, le Gouvernement remet un rapport.",
    ],
)
def test_article_qui_cite_une_division_est_cree(dispositif):
    amendements = [adopte(f"<p>{dispositif}</p>", "APRÈS ART. 2")]
    assert len(predict(amendements)) == len(ENTREE) + 1


def test_doublon_non_lie_applique_une_seule_fois():
    insertion = "<p>Après l’alinéa 1, insérer l’alinéa suivant :</p><p>« Le loup hurle. »</p>"
    lignes = premier(insertion, insertion)
    assert lignes == ["Le chat dort.", "Le loup hurle.", "Le chien mange vite.", "Le lapin court."]


def test_sous_amendement_adopte_modifie_son_parent():
    parent = adopte("<p>À l’alinéa 2, substituer au mot : « chien » le mot : « loup ».</p>")
    parent["uid"] = "P"
    sous = adopte("<p>À l’alinéa 1, substituer au mot : « « loup » » le mot : « « renard » ».</p>")
    sous |= {"uid": "S", "parent_uid": "P", "tri": "b"}
    sortie = predict([parent, sous])
    assert sortie[0]["lignes"][1] == "Le renard mange vite."


def test_completer_cet_amendement():
    parent = adopte("<p>I. – Supprimer l’alinéa 1.</p>")
    parent["uid"] = "P"
    sous = adopte(
        "<p>Compléter cet amendement par l’alinéa suivant :</p>"
        "<p>« II. – Supprimer l’alinéa 3. »</p>"
    )
    sous |= {"uid": "S", "parent_uid": "P"}
    assert premier_avec([parent, sous]) == ["Le chien mange vite."]


def premier_avec(amendements):
    return predict(amendements)[0]["lignes"]


def ids(*dispositifs):
    """Les id des alinéas prédits pour l'article PREMIER."""
    amendements = [adopte(d, tri=str(i)) for i, d in enumerate(dispositifs)]
    return [
        a["id"] for a in RegexV1().predict([tracked(a) for a in ENTREE], amendements)[0]["alineas"]
    ]


def test_id_un_alineas_reecrit_en_deux_reste_sur_le_premier():
    reecriture = (
        "<p>Rédiger ainsi l’alinéa 2 :</p><p>« Le loup hurle. »</p><p>« Le loup dort. »</p>"
    )
    assert ids(reecriture) == [1, 2, None, 3]


def test_id_d_une_reecriture_de_l_article_dans_l_ordre():
    reecriture = (
        "<p>Rédiger ainsi cet article :</p><p>« A. »</p><p>« B. »</p><p>« C. »</p><p>« D. »</p>"
    )
    assert ids(reecriture) == [1, 2, 3, None]


def test_preview_d_un_alineas_reecrit_en_deux():
    reecriture = "<p>Rédiger ainsi l’alinéa 2 :</p><p>« Le loup hurle.</p><p>« Le loup dort. »</p>"
    entree = [tracked(a) for a in ENTREE]
    changes = RegexV1().preview(entree, adopte(reecriture)).changes
    # L'alinéa 2 est modifié par la première ligne ; la seconde est ajoutée après lui.
    assert [(c.alinea, c.after_alinea) for c in changes] == [(2, None), (None, 2)]
    assert changes[0] == Change("PREMIER", 2, None, "Le chien mange vite.", "Le loup hurle.")
