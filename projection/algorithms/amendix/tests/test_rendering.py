"""Ce que voit le lecteur : le diff attribué (quel amendement a écrit ou supprimé quoi, dans quel
ordre), puis les espaces et les virgules aux jointures."""

import pytest

from projection.algorithms.amendix.tests.helpers import start, apply, check_diff, project_all


def test_diff_credits_the_whole_paragraph_to_the_deletion_or_rewrite() -> None:
    state = start("Le ciel est bleu.\nDeux.")
    a = apply(state, "A", "À l'alinéa 1, substituer au mot : « bleu » le mot : « rouge ».")
    check_diff(a, ["Le ciel est [-A:bleu][+A:rouge].", "Deux."])
    check_diff(apply(a, "B", "Supprimer l'alinéa 1."), ["[-B:Le ciel est bleu.]", "Deux."])
    check_diff(apply(a, "C", "Rédiger ainsi l'alinéa 1 : « Le ciel est gris. »"),
               ["[-C:Le ciel est bleu.]", "[+C:Le ciel est gris.]", "Deux."])


def test_diff_orders_deleted_replaced_and_inserted_paragraphs() -> None:
    state = start("Un.\nDeux.\nTrois.")
    check_diff(apply(state, "B", "Supprimer l'alinéa 2."), ["Un.", "[-B:Deux.]", "Trois."])
    a = apply(state, "A", "Après l'alinéa 1, insérer l'alinéa suivant : « Nouveau. »")
    check_diff(a, ["Un.", "[+A:Nouveau.]", "Deux.", "Trois."])
    check_diff(apply(a, "B", "Supprimer les alinéas 1 à 2."), ["[-B:Un.]", "[-B:Deux.]", "Trois."])
    check_diff(apply(a, "C", "Rédiger ainsi l'alinéa 2 : « Neuf. »"),
               ["Un.", "[+A:Nouveau.]", "[-C:Deux.]", "[+C:Neuf.]", "Trois."])
    check_diff(apply(a, "D", "Supprimer l'alinéa 3."), ["Un.", "[+A:Nouveau.]", "Deux.", "[-D:Trois.]"])


def test_diff_anchors_new_paragraph_after_deleted_one() -> None:
    a = apply(start("Un.\nDeux.\nTrois.\nQuatre."), "A", "Supprimer l'alinéa 3.")
    b = apply(a, "B", "Après l'alinéa 3, insérer un alinéa ainsi rédigé :\n« Neuf. »")
    check_diff(b, ["Un.", "Deux.", "[-A:Trois.]", "[+B:Neuf.]", "Quatre."])


def test_diff_preserves_a_sentence_added_before_a_deleted_last_paragraph() -> None:
    state = start("Un.\nDeux.\nTrois.")
    append = "Compléter l'alinéa 2 par la phrase suivante :\n« Encore. »"
    delete = "Supprimer l'alinéa 3."
    expected = ["Un.", "Deux.[+A: Encore.]", "[-B:Trois.]"]
    check_diff(apply(apply(state, "A", append), "B", delete), expected)
    check_diff(apply(apply(state, "B", delete), "A", append), expected)


def test_diff_starts_new_paragraph_words_after_a_deletion() -> None:
    amendment = ("I. – Supprimer l'alinéa 2.\n"
                 "II. – En conséquence, au début de l'alinéa 3, ajouter la mention :\n« VIII. – ».")
    check_diff(apply(start("Un.\nDeux.\nTrois."), "A", amendment), ["Un.", "[-A:Deux.]", "[+A:VIII. – ]Trois."])


def test_diff_for_replacement_by_two_paragraphs() -> None:
    amendment = "Substituer à l'alinéa 2 les deux alinéas suivants :\n« Neuf.\n« Dix. »"
    check_diff(apply(start("Un.\nDeux.\nTrois."), "E", amendment),
               ["Un.", "[-E:Deux.]", "[+E:Neuf.]", "[+E:Dix.]", "Trois."])


@pytest.mark.parametrize(("article", "instruction", "expected"), [
    # CS515, art. 37 de DLR5L17N50731:commission : le texte adopté n'a qu'une virgule.
    pytest.param("Une démarche concertée, des projets.",
                 "À l'alinéa 1, après le mot : « concertée », insérer les mots : « avec tous, ».",
                 ["Une démarche concertée[+1: avec tous], des projets."], id="after-an-insertion"),
    # CS514, même article.
    pytest.param("Un mot, puis deux.", "À l'alinéa 1, substituer au mot : « mot » les mots : « terme, ».",
                 ["Un [-1:mot][+1:terme], puis deux."], id="after-a-replacement"),
    pytest.param("Un mot, puis deux.", "À l'alinéa 1, après le signe : « , », insérer les mots : « , ici ».",
                 ["Un mot,[+1: ici] puis deux."], id="before-an-insertion"),
    pytest.param("Un mot, puis,, deux.", "À l'alinéa 1, substituer au mot : « mot » les mots : « terme,, ici ».",
                 ["Un [-1:mot][+1:terme,, ici], puis,, deux."], id="unchanged-within-one-text"),
])
def test_a_comma_written_next_to_an_original_one_is_dropped(
    article: str, instruction: str, expected: list[str],
) -> None:
    check_diff(apply(start(article), "1", instruction), expected)


@pytest.mark.parametrize(("article", "instruction", "expected"), [
    pytest.param("« Un.\n« Deux. »", "Au début de l'alinéa 1, ajouter les mots : « Avant ».", "« Avant Un.\n« Deux. »",
                 id="after-an-opening-mark"),
    # D'après 119, art. premier de DLR5L17N54006:seance : le texte déposé n'a pas d'espace entre ces
    # phrases. Le texte adopté n'en ajoute pas non plus ; le moteur choisit d'en mettre.
    pytest.param("Les classes ferment.Les autorités décident.",
                 "Après la première phrase de l'alinéa 1, insérer la phrase suivante : « Un avis est demandé. »",
                 "Les classes ferment. Un avis est demandé. Les autorités décident.", id="between-joined-sentences"),
])
def test_written_text_is_spaced_from_the_original(article: str, instruction: str, expected: str) -> None:
    assert project_all(article, instruction).text == expected
