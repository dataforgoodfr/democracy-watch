from projection.algorithms.regex_v0 import RegexV0, adopted, paragraphs, quoted_lines
from projection.eval.formats import tracked, untracked


def predict(amendements):
    """La prédiction au format du corpus."""
    return [untracked(a) for a in RegexV0().predict([tracked(a) for a in ENTREE], amendements)]


def amendement(article_vise, dispositif, sort="Adopté", **champs):
    return {
        "article_vise": article_vise,
        "dispositif": dispositif,
        "sort": sort,
        "parent_uid": None,
        "id_identique": None,
        "tri_amendement": "a",
        **champs,
    }


ENTREE = [
    {"numero": "PREMIER", "lignes": ["Texte 1."]},
    {"numero": "2", "lignes": ["Texte 2."]},
]


def test_paragraphs_decode_le_html():
    html = "<p>R&#x00E9;diger ainsi&nbsp;:</p><p>&#x00AB;&nbsp;<i>Art.</i> 1&nbsp;&#x00BB;"
    assert paragraphs(html) == ["Rédiger ainsi :", "« Art. 1 »"]


def test_quoted_lines_retire_les_guillemets_de_la_citation():
    assert quoted_lines(["« I. – Un", "« Art. 2. – Deux »."]) == ["I. – Un", "« Art. 2. – Deux"]


def test_adopted_garde_les_adoptes_sans_sous_amendements_ni_identiques():
    amendements = [
        amendement("ART. 2", "x", tri_amendement="b"),
        amendement("ART. 2", "x", sort="Rejeté"),
        amendement("ART. 2", "x", parent_uid="P"),
        amendement("ART. 2", "x", id_identique="S", tri_amendement="a"),
        amendement("ART. 2", "x", id_identique="S", tri_amendement="c"),
    ]
    assert [a["tri_amendement"] for a in adopted(amendements)] == ["a", "b"]


def test_supprimer_cet_article():
    sortie = predict([amendement("ART. 2", "<p>Supprimer cet article.</p>")])
    assert sortie[1] == {"numero": "2", "lignes": [], "supprime": True}
    assert sortie[0] == ENTREE[0]


def test_rediger_ainsi_cet_article_avec_numero_premier():
    dispositif = "<p>Rédiger ainsi cet article :</p><p>« Nouveau texte. »</p>"
    sortie = predict([amendement("ART. 1ER", dispositif)])
    assert sortie[0] == {"numero": "PREMIER", "lignes": ["Nouveau texte."], "supprime": False}


def test_article_additionnel():
    dispositif = "<p>Dans un délai de six mois, le Gouvernement remet un rapport.</p>"
    sortie = predict([amendement("APRÈS ART. PREMIER", dispositif)])
    assert [a["numero"] for a in sortie] == ["PREMIER", None, "2"]
    assert sortie[1]["lignes"] == ["Dans un délai de six mois, le Gouvernement remet un rapport."]


def test_ignore_les_autres_formules_et_ne_modifie_pas_l_entree():
    amendements = [
        amendement("ART. 2", "<p>À l’alinéa 1, substituer au mot : « Texte » le mot : « X ».</p>"),
        amendement("APRÈS ART. 2", "<p>Compléter l’alinéa 5 par les mots : « fin ».</p>"),
        amendement("ART. 2", "<p>Supprimer cet article.</p>", sort="Rejeté"),
    ]
    assert predict(amendements) == ENTREE
    assert ENTREE[1] == {"numero": "2", "lignes": ["Texte 2."]}


def test_une_reecriture_garde_les_id_dans_l_ordre_et_cree_les_alineas_en_plus():
    dispositif = "<p>Rédiger ainsi cet article :</p><p>« Un. »</p><p>« Deux. »</p>"
    sortie = RegexV0().predict([tracked(a) for a in ENTREE], [amendement("ART. 1ER", dispositif)])
    assert [a["id"] for a in sortie[0]["alineas"]] == [1, None]
