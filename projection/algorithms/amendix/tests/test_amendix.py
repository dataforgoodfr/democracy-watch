"""L'adaptateur : les articles projetés, au format du corpus."""

from projection.algorithms.amendix import Amendix


def adopted(number: int, target: str, dispositif: str) -> dict:
    return {
        "uid": f"AMANR5L17PO1B1P0D1N{number:06}",
        "numero": str(number),
        "article_vise": target,
        "sort": "Adopté",
        "date_sort": f"2026-01-15T10:00:{number:02}",
        "dispositif": f"<p>{dispositif}</p>",
    }


def test_predict_returns_every_article_in_the_corpus_format():
    entree = [
        {"numero": "PREMIER", "lignes": ["Le ciel est bleu."]},
        {"numero": "2", "lignes": ["Texte 2."]},
        {"numero": "3", "lignes": ["Texte 3."]},
    ]
    amendements = [
        adopted(1, "ART. PREMIER", "À l'alinéa 1, substituer au mot : « bleu » le mot : « vert »."),
        adopted(2, "ART. 2", "Supprimer cet article."),
        adopted(3, "APRÈS ART. 3", "Nouvel article."),
    ]

    assert Amendix().predict(entree, amendements) == [
        {"numero": "PREMIER", "lignes": ["Le ciel est vert."], "supprime": False},
        {"numero": "2", "lignes": [], "supprime": True},
        {"numero": "3", "lignes": ["Texte 3."], "supprime": False},
        {"numero": None, "lignes": ["Nouvel article."], "supprime": False},
    ]
