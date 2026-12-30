"""Où vont les guillemets de structure : chaque alinéa d'un bloc s'ouvre par «, seul le dernier le
ferme.

Chaque test applique des amendements, rédigés comme dans le corpus, à un
article d'origine raccourci, et vérifie le texte projeté ligne par ligne. Quand un amendement réel
est cité, les lignes attendues viennent du texte adopté ; un exemple sans source est construit. Les
suites d'amendements qui exigent de suivre les blocs sont dans `test_quotation_blocks.py`.
"""

import pytest

from projection.algorithms.amendix import pipeline
from projection.algorithms.amendix.pipeline import Amendment, project
from projection.algorithms.amendix.apply import projection
from projection.algorithms.amendix.resolve.article import index_article
from projection.algorithms.amendix.parse.grammar import parse


def marks(article: list[str], *amendments: tuple[str, str]) -> list[str]:
    state = projection.start(index_article("\n".join(article)))
    for name, instruction in amendments:
        state = pipeline.apply(state, parse(instruction), amendment_id=name)
    return projection.render_text(state).split("\n")


# Art. 5 de DLR5L17N52208:seance.
FUND = [
    "La sous-section est complétée par un article L. 229-18-9 ainsi rédigé :",
    "« Art. L. 229-18-9. – Le fonds soutient la filière maritime.",
    "« Un décret précise les conditions de mise en œuvre du fonds. »",
]

# Un bloc qui termine un élément de liste.
ITEM = [
    "1° Il est inséré un article 5 ainsi rédigé :",
    "« Art. 5. – Un. » ;",
    "2° L'article 6 est abrogé.",
]

# Un bloc dont la deuxième ligne annonce un bloc intérieur (art. 7 et 30 du projet Mayotte).
NESTED = [
    "Il est inséré un 5° bis ainsi rédigé :",
    "« 5° bis Les articles 1er et 2 sont ainsi rédigés :",
    "« « Art. 1er. – Le décret paraît.",
    "« « Art. 2. – Il entre en vigueur. » ;",
    "« 6° Les articles sont applicables. »",
    "Fin.",
]

AFTER = "Après l'alinéa {}, insérer l'alinéa suivant :\n« {} »"


def test_unchanged_article_keeps_every_closing() -> None:
    article = [
        *NESTED[:3],
        "« « Art. 2. – Il entre en vigueur. » ; ».",
        "1° L'article 5 est ainsi rédigé :",
        "« 1° Un ;",
        "« 2° Deux ; » ;",
        "2° L'article 6 est abrogé.",
    ]
    assert marks(article) == article


# Insertions


def test_insert_in_the_middle_of_a_block() -> None:
    # 45, art. 5 de DLR5L17N52208:seance.
    added = "Une attention particulière est accordée aux territoires ultramarins."
    assert marks(FUND, ("45", AFTER.format(2, added))) == [FUND[0], FUND[1], f"« {added}", FUND[2]]


def test_insert_right_after_the_chapeau() -> None:
    # Guide pour la rédaction des textes législatifs de l'Assemblée nationale (2011), p. 10.
    article = ["Il est inséré un alinéa ainsi rédigé :", "« A. »", "Fin."]
    assert marks(article, ("1", "Après l'alinéa 1, insérer l'alinéa suivant : « B. »")) == [
        article[0], "« B.", "« A. »", "Fin.",
    ]


def test_written_opener_keeps_a_paragraph_out_of_the_announced_block() -> None:
    # L'alinéa 2 annonce un bloc intérieur ; un seul « du projet reste au niveau de l'annonce.
    added = "« 5° ter Les articles sont publiés."
    assert marks(NESTED, ("1", AFTER.format(2, added))) == [*NESTED[:2], added, *NESTED[2:]]


def test_written_opener_extends_a_closed_block() -> None:
    # « « Deux. » dans l'amendement : 81 de ces 81 insertions sont à l'intérieur.
    assert marks(ITEM, ("1", AFTER.format(2, "« Deux."))) == [
        ITEM[0], "« Art. 5. – Un.", "« Deux. » ;", ITEM[2],
    ]


def test_prose_after_a_closer_stays_outside_by_default() -> None:
    assert marks(ITEM, ("1", AFTER.format(2, "Deux."))) == [ITEM[0], ITEM[1], "Deux.", ITEM[2]]


def test_list_marker_after_a_closer_stays_outside() -> None:
    # 87 de ces 106 insertions sont à l'extérieur.
    added = "1° bis L'article 5 bis est abrogé ;"
    assert marks(ITEM, ("1", AFTER.format(2, added))) == [
        ITEM[0], ITEM[1], added, ITEM[2],
    ]


def test_article_level_paragraph_stays_outside() -> None:
    # AS35 II, art. premier de DLR5L17N52744:commission.
    added = "II. – La perte de recettes est compensée par la majoration de l'accise sur les tabacs."
    amendment = ("AS35", f"Compléter cet article par l'alinéa suivant :\n« {added} »")
    assert marks(FUND, amendment) == [*FUND, added]


def test_one_amendment_writes_inside_and_outside() -> None:
    # AS33, art. premier de DLR5L17N52744:commission.
    article = [
        "Après l'article L. 1112-3, il est inséré un article L. 1112-3-1 ainsi rédigé :",
        "« Art. L. 1112-3-1. – Les hôpitaux publics assurent la gratuité du stationnement.",
        "« Les patients bénéficient de la gratuité du stationnement.",
        "« Les visiteurs bénéficient de deux heures de stationnement gratuit par jour.",
        "« Pour les visiteurs, le prix de la journée ne peut excéder 15 euros. »",
    ]
    carers = "Les proches aidants bénéficient de la gratuité du stationnement."
    compensation = "II. – La perte de recettes est compensée."
    amendment = (
        f"I. – Après l'alinéa 3, insérer l'alinéa suivant :\n« {carers} »\n"
        f"II. – En conséquence, compléter cet article par l'alinéa suivant :\n« {compensation} »"
    )
    assert marks(article, ("AS33", amendment)) == [*article[:3], f"« {carers}", *article[3:], compensation]


# Suppressions


def test_delete_a_middle_paragraph() -> None:
    # 72, art. 3 de DLR5L17N51346:seance.
    article = ["Il est inséré un article 5 ainsi rédigé :", "« Art. 5. – Un.", "« Deux.", "« Trois. »"]
    assert marks(article, ("72", "Supprimer l'alinéa 3.")) == [article[0], article[1], article[3]]


def test_delete_the_whole_block() -> None:
    # AC20, art. 3 de DLR5L17N50724:commission.
    article = ["Il est inséré un article 5 ainsi rédigé :", "« Art. 5. – Un. »"]
    assert marks(article, ("AC20", "Supprimer l'alinéa 2.")) == [article[0]]


def test_delete_the_last_paragraph() -> None:
    # AC1154, art. 2 de DLR5L16N47697:commission.
    article = [
        "L'article 47 de la loi n° 86-1067 du 30 septembre 1986 est ainsi rédigé :",
        "« Art. 47. – L'État détient directement la totalité du capital de la société France Médias.",
        "« Cette société est soumise à la législation sur les sociétés anonymes. Leurs statuts sont approuvés par décret.",
        "« Des commissaires du Gouvernement sont désignés auprès de ces sociétés. »",
    ]
    assert marks(article, ("AC1154", "Supprimer l'alinéa 4.")) == [
        article[0], article[1],
        "« Cette société est soumise à la législation sur les sociétés anonymes. Leurs statuts sont approuvés par décret. »",
    ]


def test_the_separator_of_the_last_paragraph_moves_with_its_closer() -> None:
    article = [
        "1° Il est inséré un article 5 ainsi rédigé :", "« Art. 5. – Un.", "« Deux. » ;", "2° L'article 6 est abrogé.",
    ]
    assert marks(article, ("1", "Supprimer l'alinéa 3.")) == [article[0], "« Art. 5. – Un. » ;", article[3]]


def test_deleting_a_paragraph_after_a_block_leaves_it_closed() -> None:
    assert marks(ITEM, ("1", "Supprimer l'alinéa 3.")) == ITEM[:2]


def test_adjacent_blocks_stay_separate() -> None:
    # Deux blocs que le texte déposé ne sépare pas par une annonce restent deux blocs.
    article = ["Il est inséré un article ainsi rédigé :", "« Un.", "« Deux. » ;", "« Trois. »"]
    assert marks(article, ("1", "Supprimer l'alinéa 3.")) == [article[0], "« Un. » ;", "« Trois. »"]


def test_delete_a_suffix_of_the_block() -> None:
    article = ["Il est inséré un article 5 ainsi rédigé :", "« Art. 5. – Un.", "« Deux.", "« Trois. »"]
    assert marks(article, ("1", "Supprimer les alinéas 3 et 4.")) == [article[0], "« Art. 5. – Un. »"]


def test_delete_a_range_across_blocks() -> None:
    # 211, art. 15 de DLR5L17N51672:seance, alinéas 21 à 31.
    article = [
        "a) Les deux premiers alinéas sont remplacés par quatre alinéas ainsi rédigés :",
        "« IV. – Le titulaire de l'espace numérique de santé en est le gestionnaire.",
        "« La personne de confiance agit en se référant aux volontés qu'il a pu exprimer antérieurement.",
        "« Le professionnel dispose d'une information claire sur toute délégation.",
        "« À tout moment, le gestionnaire de l'espace numérique de santé peut décider : » ;",
        "b) Au début du 1°, sont ajoutés les mots : « Sans préjudice des articles L. 1111-16 à L. 1111-18, » ;",
        "4° Le quatrième alinéa de l'article L. 1111-14 est supprimé ;",
        "5° L'article L. 1411-6-2 est ainsi modifié :",
        "a) Après le premier alinéa, sont insérés deux alinéas ainsi rédigés :",
        "« Les rendez-vous de prévention ont notamment pour objectifs de :",
        "« 1° Promouvoir l'activité physique et sportive. » ;",
        "b) La première phrase du deuxième alinéa est supprimée.",
    ]
    assert marks(article, ("211", "Supprimer les alinéas 4 à 11.")) == [
        article[0], article[1],
        "« La personne de confiance agit en se référant aux volontés qu'il a pu exprimer antérieurement. » ;",
        article[11],
    ]


def test_a_block_keeps_its_own_separator() -> None:
    # Choix du moteur, sans cas dans le corpus : le bloc garde son point, et ne prend pas le « ; » du
    # dernier bloc supprimé avec lui.
    article = [
        "1° Il est inséré un article ainsi rédigé :", "« Un.", "« Deux. ».",
        "2° Il est inséré un article ainsi rédigé :", "« Trois. » ;",
        "3° Le délai est prolongé.", "4° Fin.",
    ]
    assert marks(article, ("1", "Supprimer les alinéas 3 à 6.")) == [article[0], "« Un. »", "4° Fin."]


def test_separator_already_before_the_closer() -> None:
    # Sénat, Guide légistique : les conventions de rédaction de la loi (2024), p. 30 et 44.
    article = ["1° L'article 5 est ainsi rédigé :", "« 1° Un ;", "« 2° Deux ; » ;", "2° L'article 6 est abrogé."]
    assert marks(article, ("1", "Supprimer l'alinéa 3.")) == [article[0], "« 1° Un ; »", article[3]]


def test_period_is_not_doubled_across_the_closer() -> None:
    # Même guide, p. 44.
    article = ["Il est inséré un article 5 ainsi rédigé :", "« Art. 5. – Un.", "« Deux. »."]
    assert marks(article, ("1", "Supprimer l'alinéa 3.")) == [article[0], "« Art. 5. – Un. »"]


def test_replacement_keeps_the_separator_of_the_replaced_closer() -> None:
    # 766 (Rect), art. 14 de DLR5L17N54085:seance.
    article = [
        "2° ter Après le même article L. 427-1, il est inséré un article L. 427-1-1 ainsi rédigé :",
        "« Art. L. 427-1-1. – Les actes sont dispensés de consultation préalable du public.",
        "« Un arrêté peut définir les conditions d'intervention.",
        "« Les autorisations sont publiées sur le site internet de la préfecture. » ;",
        "2° quater Après l'article L. 427-2, sont insérés des articles L. 427-2-1 à L. 427-2-4 ainsi rédigés :",
        "« Art. L. 427-2-1. – Toute personne peut devenir lieutenant de louveterie. »",
    ]
    written = "Art. L. 427-1-1. – Le représentant de l'État peut définir les conditions par arrêté."
    amendment = f"Substituer aux alinéas 2 à 4 l'alinéa suivant :\n« « {written} » »"
    assert marks(article, ("766", amendment)) == [article[0], f"« {written} » ;", article[4], article[5]]


# Ajouts à la fin d'un alinéa


@pytest.mark.parametrize(("instruction", "expected"), [
    ("Compléter la première phrase de l'alinéa 1 par les mots : « et deux »", "« Un et deux. »"),
    ("Après la première phrase de l'alinéa 1, insérer la phrase suivante : « Deux. »", "« Un. Deux. »"),
])
def test_text_added_at_the_end_stays_before_the_closer(instruction: str, expected: str) -> None:
    assert marks(["« Un. »"], ("1", instruction)) == [expected]


# Réécritures


def test_rewrite_one_quoted_paragraph() -> None:
    # Guide pour la rédaction des textes législatifs de l'Assemblée nationale (2011), p. 10.
    article = ["Il est inséré un alinéa ainsi rédigé :", "« A. »", "Fin."]
    assert marks(article, ("1", "Rédiger ainsi l'alinéa 2 : « B. »")) == [article[0], "« B. »", "Fin."]


def test_rewrite_the_article_with_a_chapeau() -> None:
    # 2606 (Rect), art. 21 de DLR5L16N49868:seance. Les deux lignes sortent de l'analyseur sans
    # guillemets.
    chapeau = "L'article L. 446-1 du code de l'énergie est complété par un alinéa ainsi rédigé :"
    provision = "L'autorité compétente peut prévoir des critères."
    amendment = f"Rédiger ainsi cet article :\n« {chapeau}\n« {provision} »"
    assert marks(["Un."], ("2606", amendment)) == [chapeau, f"« {provision} »"]


def test_rewrite_the_article_with_a_block_of_two() -> None:
    chapeau = "L'article 1 est complété par deux alinéas ainsi rédigés :"
    amendment = f"Rédiger ainsi cet article :\n« {chapeau}\n« A.\n« B. »"
    assert marks(["Un."], ("1", amendment)) == [chapeau, "« A.", "« B. »"]


@pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="a rewrite stays in the blocks of the paragraph it replaces, even when none of them stands",
)
def test_article_part_after_the_block_goes_back_outside() -> None:
    # « II. – » est une partie de l'article, pas une ligne de l'article de code qu'il suit.
    amendment = (
        "Rédiger ainsi cet article :\n"
        "« I. – Il est inséré un article ainsi rédigé :\n"
        "« Le décret paraît.\n"
        "« II. – La loi entre en vigueur. »"
    )
    assert marks(["« Ancien. »"], ("2606", amendment)) == [
        "I. – Il est inséré un article ainsi rédigé :", "« Le décret paraît. »", "II. – La loi entre en vigueur.",
    ]


def test_rewritten_chapeau_takes_over_the_block() -> None:
    # AS45, art. 3 de DLR5L17N51346:commission.
    article = [
        "L'article L. 1424-1 du code général des collectivités territoriales est ainsi modifié :",
        "1° Après le troisième alinéa, sont insérés trois alinéas ainsi rédigés :",
        "« La sous-direction santé intègre les médecins de sapeurs-pompiers.",
        "« Les médecins constituent le cadre d'emplois unique des personnels de santé.",
        "« Dans l'exercice de leurs fonctions, ils veillent au respect du secret médical. » ;",
        "2° Au début du quatrième alinéa, le mot : « Il » est remplacé par le mot : « Le service ».",
    ]
    chapeau = "1° La sous-section 3 est complétée par un paragraphe 4 ainsi rédigé :"
    amendment = (
        "Substituer à l'alinéa 2 les trois alinéas suivants :\n"
        f"« {chapeau}\n« Paragraphe 4\n« La sous-direction de la santé »."
    )
    assert marks(article, ("AS45", amendment)) == [
        article[0], chapeau, "« Paragraphe 4", "« La sous-direction de la santé", *article[2:],
    ]


def test_rewrite_into_a_chapeau_then_insert_after_it() -> None:
    chapeau = "Il est inséré un article 5 bis ainsi rédigé :"
    assert marks(
        ["L'article 5 est abrogé.", "Fin."],
        ("1", f"Rédiger ainsi l'alinéa 1 : « {chapeau} »"),
        ("2", "Après l'alinéa 1, insérer les deux alinéas suivants :\n« Art. 5 bis. – Un.\n« Deux. »"),
    ) == [chapeau, "« Art. 5 bis. – Un.", "« Deux. »", "Fin."]


def test_rewrite_without_an_announcement_leaves_the_insertion_plain() -> None:
    assert marks(
        ["L'article 5 est abrogé.", "Fin."],
        ("1", "Rédiger ainsi l'alinéa 1 : « L'article 5 est modifié. »"),
        ("2", AFTER.format(1, "Un.")),
    ) == ["L'article 5 est modifié.", "Un.", "Fin."]


def test_words_replaced_so_the_paragraph_announces_a_quotation() -> None:
    # « ainsi modifié : » annonce une liste, « ainsi rédigé : » une citation.
    assert marks(
        ["L'article 5 est ainsi modifié :", "Fin."],
        ("1", "À l'alinéa 1, substituer au mot : « modifié » le mot : « rédigé »."),
        ("2", AFTER.format(1, "Art. 5. – Un.")),
    ) == ["L'article 5 est ainsi rédigé :", "« Art. 5. – Un. »", "Fin."]


def test_rewrite_lines_of_one_block_next_to_another() -> None:
    article = [
        "1° Il est inséré un article 5 ainsi rédigé :", "« Art. 5. – Un.", "« Deux. » ;",
        "2° Il est inséré un article 6 ainsi rédigé :", "« Art. 6. – Six. »",
    ]
    amendment = "Substituer aux alinéas 2 et 3 les deux alinéas suivants :\n« Art. 5. – Cinq.\n« Deux bis. »"
    assert marks(article, ("1", amendment)) == [
        article[0], "« Art. 5. – Cinq.", "« Deux bis. » ;", article[3], article[4],
    ]


# Blocs imbriqués


def test_delete_the_inner_closer_while_the_parent_continues() -> None:
    assert marks(NESTED, ("1", "Supprimer l'alinéa 4.")) == [
        NESTED[0], NESTED[1], "« « Art. 1er. – Le décret paraît. » ;", NESTED[4], NESTED[5],
    ]


def test_insert_between_inner_lines() -> None:
    added = "Art. 1er bis. – Il est publié."
    assert marks(NESTED, ("1", AFTER.format(3, added))) == [*NESTED[:3], f"« « {added}", *NESTED[3:]]


def test_insert_after_the_inner_closer_joins_the_parent() -> None:
    # L'alinéa 4 ne termine que le bloc intérieur : le parent est encore ouvert après lui.
    added = "5° ter Les articles sont publiés."
    assert marks(NESTED, ("1", AFTER.format(4, added))) == [*NESTED[:4], f"« {added}", *NESTED[4:]]


def test_written_openers_give_the_depth() -> None:
    # « « « … » ; dans l'amendement : deux niveaux, le bloc intérieur prolongé. L'analyseur garde «
    # « … » et retire le « ; » : il vient donc du bloc intérieur.
    amendment = "Après l'alinéa 4, insérer l'alinéa suivant :\n« « « Art. 2 bis. – Il est applicable. » ;"
    assert marks(NESTED, ("1", amendment)) == [
        *NESTED[:3], "« « Art. 2. – Il entre en vigueur.", "« « Art. 2 bis. – Il est applicable. » ;", *NESTED[4:],
    ]


PARENT = "Rétablir cet article dans la rédaction suivante :\n« I. – Un.\n« II. – Deux. »"


@pytest.mark.parametrize(("sub_amendment", "dispositif"), [
    # 24 sur 1 (Rect), DLR5L17N53699 séance : la citation se poursuit, et son » se déplace.
    ("Compléter cet article par les deux alinéas suivants :\n« III. – Trois.\n« IV. – Quatre. »",
     [PARENT.split("\n")[0], "« I. – Un.", "« II. – Deux.", "« III. – Trois.", "« IV. – Quatre. »"]),
    ("Après l'alinéa 3, insérer l'alinéa suivant :\n« III. – Fin. »",
     [PARENT.split("\n")[0], "« I. – Un.", "« II. – Deux.", "« III. – Fin. »"]),
    ("Après l'alinéa 2, insérer l'alinéa suivant :\n« I bis. – Entre. »",
     [PARENT.split("\n")[0], "« I. – Un.", "« I bis. – Entre.", "« II. – Deux. »"]),
    # Une citation du texte du projet garde son propre « à l'intérieur de celle du parent.
    ("Compléter cet article par l'alinéa suivant :\n« « 1° Cité. »",
     [PARENT.split("\n")[0], "« I. – Un.", "« II. – Deux.", "« « 1° Cité. » »"]),
])
def test_a_sub_amendment_writes_inside_its_parents_quotation(sub_amendment: str, dispositif: list[str]) -> None:
    [outcome] = project("Ancien.", [Amendment("A", PARENT, (("S", sub_amendment),))], trace=True).outcomes
    assert outcome.trace is not None
    updated = outcome.trace.subs[0].dispositif
    assert isinstance(updated, str) and updated.split("\n") == dispositif


def test_an_instruction_a_sub_amendment_adds_stays_outside_its_parents_quotation() -> None:
    # 2434 sur 985, DLR5L17N54085 séance.
    parent = "I. – À l'alinéa 1, après le mot :\n« Ancien »,\ninsérer les mots :\n« texte »."
    sub = "Compléter cet amendement par l'alinéa suivant :\n« II. – En conséquence, supprimer l'alinéa 2. »"
    result = project("Ancien.\nDeux.", [Amendment("A", parent, (("S", sub),))], trace=True)
    [outcome] = result.outcomes
    assert outcome.trace is not None
    updated = outcome.trace.subs[0].dispositif
    assert isinstance(updated, str)
    assert updated.split("\n")[-2:] == ["« texte ».", "II. – En conséquence, supprimer l'alinéa 2."]
    assert result.text == "Ancien texte."
