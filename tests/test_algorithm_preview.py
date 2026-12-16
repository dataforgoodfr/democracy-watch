"""L'effet d'un amendement seul, calculé par défaut à partir de predict : les alinéas sont
appariés par id. Hors du paquet algorithms : Fixed n'est pas lancé par défaut."""

from projection.algorithms.base import Algorithm, Change, Preview
from projection.eval.formats import TrackedArticle, tracked

ENTREE = [tracked({"numero": "2", "lignes": ["Un.", "Deux.", "Trois."]})]


def article(*alineas: tuple[int | None, str], numero: str | None = "2") -> TrackedArticle:
    return {"numero": numero, "alineas": [{"id": id, "text": text} for id, text in alineas]}


class Fixed(Algorithm):
    """Rend toujours `sortie` ; garde les amendements reçus."""

    name = "fixed"

    def __init__(self, sortie: list[TrackedArticle] | None = None):
        self.sortie = sortie
        self.received: list[tuple[str, str]] = []

    def predict(self, entree, amendements):
        self.received += [(a["uid"], a["sort"]) for a in amendements]
        return entree if self.sortie is None else self.sortie


def preview(sortie):
    return Fixed(sortie).preview(ENTREE, {"uid": "A1", "sort": "Rejeté"})


def test_alineas_are_paired_by_id():
    sortie = [article((1, "Un."), (2, "Deux bis."))]

    assert preview(sortie).changes == (
        Change("2", 2, None, "Deux.", "Deux bis."),
        Change("2", 3, None, "Trois.", None),
    )


def test_an_alinea_without_id_is_added_after_the_last_input_alinea_before_it():
    sortie = [
        article((None, "Zéro."), (1, "Un."), (2, "Deux."), (None, "Deux bis."), (3, "Trois."))
    ]

    assert preview(sortie).changes == (
        Change("2", None, 0, None, "Zéro."),
        Change("2", None, 2, None, "Deux bis."),
    )


def test_a_split_alinea_keeps_its_id_on_the_first_part():
    sortie = [article((1, "Un."), (2, "Deux, début."), (None, "Deux, fin."), (3, "Trois."))]

    assert preview(sortie).changes == (
        Change("2", 2, None, "Deux.", "Deux, début."),
        Change("2", None, 2, None, "Deux, fin."),
    )


def test_merged_alineas_keep_the_first_id():
    sortie = [article((1, "Un."), (2, "Deux et trois."))]

    assert preview(sortie).changes == (
        Change("2", 2, None, "Deux.", "Deux et trois."),
        Change("2", 3, None, "Trois.", None),
    )


def test_created_and_deleted_articles():
    created = article((None, "Nouveau."), numero=None)
    deleted: TrackedArticle = {"numero": "2", "alineas": [], "supprime": True}

    assert preview([*ENTREE, created]).changes == (Change(None, None, None, None, "Nouveau."),)
    assert [c.after for c in preview([deleted]).changes] == [None, None, None]


def test_an_article_missing_from_the_output_is_removed():
    assert [c.alinea for c in preview([]).changes] == [1, 2, 3]


def test_nothing_changed_gives_no_reason():
    assert preview(None) == Preview()


def test_sub_amendment_is_adopted_with_its_parent():
    algorithm = Fixed()

    algorithm.preview(ENTREE, {"uid": "A2", "sort": "Rejeté"}, parent={"uid": "A1", "sort": None})

    assert algorithm.received[:2] == [("A1", "Adopté"), ("A2", "Adopté")]


class ParentOnly(Algorithm):
    """Applique le parent A1 (supprime l'alinéa 3) et ignore les sous-amendements."""

    name = "parent_only"

    def predict(self, entree, amendements):
        if any(a["uid"] == "A1" for a in amendements):
            return [article((1, "Un."), (2, "Deux."))]
        return entree


def test_ignored_sub_amendment_does_not_take_its_parent_changes():
    preview = ParentOnly().preview(ENTREE, {"uid": "A2"}, parent={"uid": "A1"})

    assert preview == Preview()
