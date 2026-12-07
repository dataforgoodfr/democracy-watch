from projection.algorithms.engine import Engine


def amendment(uid, label, body, sort="Adopté", parent_uid=None):
    return {
        "uid": uid,
        "numero": uid,
        "article_vise": label,
        "dispositif": body,
        "sort": sort,
        "parent_uid": parent_uid,
        "id_identique": None,
        "date_sort": None,
    }


def test_predict_applies_adopted_amendments_and_creates_articles():
    entree = [{"numero": "1", "lignes": ["Le mot « ancien »."]}, {"numero": "2", "lignes": ["B."]}]
    amendements = [
        amendment(
            "AM1",
            "ART. 1",
            "<p>À l’alinéa 1, substituer au mot :</p><p>« ancien »</p>"
            "<p>le mot :</p><p>« nouveau ».</p>",
        ),
        amendment("AM2", "ART. 2", "<p>Supprimer cet article.</p>", sort="Rejeté"),
        amendment("AM3", "ART. 2", "<p>Supprimer cet article.</p>", parent_uid="AM2"),
        amendment("AM4", "APRÈS ART. 2", "<p>Un article de plus.</p>"),
    ]
    assert Engine().predict(entree, amendements) == [
        {"numero": "1", "lignes": ["Le mot « nouveau »."], "supprime": False},
        entree[1],
        {"numero": None, "lignes": ["Un article de plus."], "supprime": False},
    ]
