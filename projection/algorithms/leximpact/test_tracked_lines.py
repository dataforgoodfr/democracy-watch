"""Numérotation d'entrée des lignes d'un article en cours d'amendement."""

from projection.algorithms.leximpact.tracked_lines import (
    TrackedLine,
    keep_visible_text,
    number_lines,
    realign,
)


def test_number_lines():
    assert number_lines(["A", "B"]) == [TrackedLine(1, "A"), TrackedLine(2, "B")]


def test_keep_visible_text():
    tracked_lines = [TrackedLine(1, "A"), TrackedLine(2, None), TrackedLine(None, "X")]
    assert keep_visible_text(tracked_lines) == ["A", "X"]


def test_realign_insertion():
    # la nouvelle ligne n'a pas d'alinéa d'entrée, B reste l'alinéa 2
    assert realign(number_lines(["A", "B", "C"]), ["A", "X", "B", "C"]) == [
        TrackedLine(1, "A"),
        TrackedLine(None, "X"),
        TrackedLine(2, "B"),
        TrackedLine(3, "C"),
    ]


def test_realign_deletion():
    # l'alinéa 2 garde sa place, sans texte
    assert realign(number_lines(["A", "B", "C"]), ["A", "C"]) == [
        TrackedLine(1, "A"),
        TrackedLine(2, None),
        TrackedLine(3, "C"),
    ]


def test_realign_rewrite():
    # la ligne réécrite garde son alinéa
    assert realign(number_lines(["A", "B", "C"]), ["A", "B2", "C"]) == [
        TrackedLine(1, "A"),
        TrackedLine(2, "B2"),
        TrackedLine(3, "C"),
    ]


def test_realign_keeps_deleted_alinea():
    # un alinéa supprimé par un amendement précédent garde sa place
    tracked_lines = [TrackedLine(1, "A"), TrackedLine(2, None), TrackedLine(3, "C")]
    assert realign(tracked_lines, ["A", "C2"]) == [
        TrackedLine(1, "A"),
        TrackedLine(2, None),
        TrackedLine(3, "C2"),
    ]
