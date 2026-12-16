from projection.eval.formats import tracked, untracked


def test_tracked_numbers_alineas_from_one():
    article = tracked({"numero": "2", "lignes": ["Un.", "Deux."]})
    assert article["alineas"] == [{"id": 1, "text": "Un."}, {"id": 2, "text": "Deux."}]


def test_a_deleted_article_keeps_its_alineas_so_an_amendment_can_restore_it():
    deleted = {"numero": "2", "lignes": ["Un."], "supprime": True}
    assert tracked(deleted) == {
        "numero": "2",
        "alineas": [{"id": 1, "text": "Un."}],
        "supprime": True,
    }
    assert untracked(tracked(deleted)) == deleted
