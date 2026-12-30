"""La place d'un alinéa dans un bloc de citation après plusieurs amendements. Les règles qu'une seule
modification suffit à montrer sont dans `test_quotation_marks.py`."""

from projection.algorithms.amendix.tests.helpers import project_all


def test_a_deleted_last_line_keeps_its_place_in_the_block() -> None:
    # 536 puis 1946, art. 4 de DLR5L16N49868:seance : le texte adopté garde les trois lignes
    # insérées dans la citation, et le « ; » du bloc. Il compte aussi les alinéas du chapeau, ce que
    # le moteur ne fait pas.
    article = [
        "1° L'article L. 2132-2 est complété par trois alinéas ainsi rédigés :",
        "« Les personnes morales de droit public utilisent la plateforme.",
        "« Les collectivités territoriales peuvent utiliser la plateforme.",
        "« L'État autorise tout acheteur à utiliser gratuitement sa plateforme. » ;",
        "2° La vingt-sixième ligne du tableau est remplacée par deux lignes.",
    ]
    result = project_all(
        "\n".join(article),
        "Supprimer les alinéas 3 et 4.",
        "Après l'alinéa 4, insérer les trois alinéas suivants :\n"
        "« L'entreprise doit répondre aux critères suivants :\n"
        "« 1° Son siège est établi dans l'Union européenne ;\n"
        "« 2° Son capital est détenu dans l'Union européenne. »",
    )
    assert result.text.split("\n") == [
        article[0],
        article[1],
        "« L'entreprise doit répondre aux critères suivants :",
        "« 1° Son siège est établi dans l'Union européenne ;",
        "« 2° Son capital est détenu dans l'Union européenne. » ;",
        article[4],
    ]


# Un bloc dont la deuxième ligne annonce un bloc intérieur, d'après le projet Mayotte
# (DLR5L17N51985:commission, art. 7 et 30). Les amendements sont construits.
NESTED = [
    "Il est inséré un 5° bis ainsi rédigé :",
    "« 5° bis Les articles 1er et 2 sont ainsi rédigés :",
    "« « Art. 1er. – Le décret paraît.",
    "« « Art. 2. – Il entre en vigueur. » ;",
    "« 6° Les articles sont applicables. »",
    "Fin.",
]


def test_a_deleted_last_line_keeps_its_place_in_the_inner_block() -> None:
    result = project_all(
        "\n".join(NESTED),
        "Supprimer l'alinéa 4.",
        "Après l'alinéa 4, insérer l'alinéa suivant :\n« Il est publié. »",
    )
    assert result.text.split("\n") == [*NESTED[:3], "« « Il est publié. » ;", *NESTED[4:]]


def test_vote_order_does_not_change_the_block() -> None:
    delete = "Supprimer l'alinéa 5."
    insert = "Après l'alinéa 4, insérer l'alinéa suivant :\n« Il est publié. »"
    expected = [*NESTED[:4], "« Il est publié. »", "Fin."]
    assert project_all("\n".join(NESTED), delete, insert).text.split("\n") == expected
    assert project_all("\n".join(NESTED), insert, delete).text.split("\n") == expected


def test_a_block_one_amendment_wrote_is_closed_to_the_next() -> None:
    # AS7 puis AS24, art. premier de DLR5L17N53426:commission. Le texte adopté met les phrases
    # d'AS7 sur la ligne qui les annonce, et le 2° d'AS24 hors de la citation.
    article = [
        "I. – Le chapitre Ier est ainsi modifié :",
        "1° Au deuxième alinéa de l'article L. 1411-6, le mot : « dépistage » est supprimé ;",
        "II. – Un décret précise les modalités d'application.",
    ]
    announcement = "1° bis L'article L. 1411-6-2 est complété par une phrase ainsi rédigée :"
    item = "2° Le deuxième alinéa de l'article L. 1411-6-2 est ainsi modifié :"
    result = project_all(
        "\n".join(article),
        f"Après l'alinéa 2, insérer les deux alinéas suivants :\n« {announcement}\n« Un repérage est proposé. »",
        f"Après l'alinéa 2, insérer l'alinéa suivant :\n« {item} »",
    )
    assert result.text.split("\n") == [
        *article[:2], announcement, "« Un repérage est proposé. »", item, article[2],
    ]
