from engine.reading.grammar import parser


def test_parser_builds_both_entry_points():
    assert parser() is parser()
    assert parser().parse("Supprimer l'alinéa 2.", start="en_ligne") is not None
