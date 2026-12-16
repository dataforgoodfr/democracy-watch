"""L'effet d'un amendement seul, calculé par défaut à partir de predict. Hors du paquet
algorithms : Fixed n'est pas lancé par défaut."""

from projection.algorithms.base import Algorithm, Change, Preview
from projection.eval.formats import CorpusArticle

ENTREE: list[CorpusArticle] = [{"numero": "2", "lignes": ["Un.", "Deux.", "Trois."]}]


class Fixed(Algorithm):
    """Rend toujours `sortie` ; garde les amendements reçus."""

    name = "fixed"

    def __init__(self, sortie: list[CorpusArticle] | None = None):
        self.sortie = sortie
        self.received: list[tuple[str, str]] = []

    def predict(self, entree, amendements):
        self.received += [(a["uid"], a["sort"]) for a in amendements]
        return entree if self.sortie is None else self.sortie


def preview(sortie):
    return Fixed(sortie).preview(ENTREE, {"uid": "A1", "sort": "Rejeté"})


def test_modified_and_removed_alineas_keep_their_rank():
    sortie: list[CorpusArticle] = [{"numero": "2", "lignes": ["Un.", "Deux bis."]}]

    assert preview(sortie).changes == (
        Change("2", 2, None, "Deux.", "Deux bis."),
        Change("2", 3, None, "Trois.", None),
    )


def test_added_alineas_say_what_they_follow():
    sortie: list[CorpusArticle] = [{"numero": "2", "lignes": ["Zéro.", "Un.", "Deux.", "Trois."]}]

    assert preview(sortie).changes == (Change("2", None, 0, None, "Zéro."),)


def test_created_and_deleted_articles():
    created: CorpusArticle = {"numero": None, "lignes": ["Nouveau."]}
    deleted: CorpusArticle = {"numero": "2", "lignes": [], "supprime": True}

    assert preview([*ENTREE, created]).changes == (Change(None, None, None, None, "Nouveau."),)
    assert [c.after for c in preview([deleted]).changes] == [None, None, None]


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
            return [{"numero": "2", "lignes": ["Un.", "Deux."]}]
        return entree


def test_ignored_sub_amendment_does_not_take_its_parent_changes():
    preview = ParentOnly().preview(ENTREE, {"uid": "A2"}, parent={"uid": "A1"})

    assert preview == Preview()


def test_an_added_alinea_is_not_mistaken_for_the_one_it_precedes():
    sortie: list[CorpusArticle] = [
        {"numero": "2", "lignes": ["Un.", "Tout nouveau texte.", "Deux bis.", "Trois."]}
    ]

    assert preview(sortie).changes == (
        Change("2", None, 1, None, "Tout nouveau texte."),
        Change("2", 2, None, "Deux.", "Deux bis."),
    )


def test_a_rewritten_alinea_is_paired_with_the_closest_one_not_the_first_close_enough():
    entree: list[CorpusArticle] = [{"numero": "2", "lignes": ["Le maire décide."]}]
    # « Le préfet contrôle. » passe le seuil (0,51) mais « Le maire décide seul. » est plus proche.
    sortie: list[CorpusArticle] = [
        {"numero": "2", "lignes": ["Le préfet contrôle.", "Le maire décide seul."]}
    ]

    assert Fixed(sortie).preview(entree, {"uid": "A1"}).changes == (
        Change("2", None, 0, None, "Le préfet contrôle."),
        Change("2", 1, None, "Le maire décide.", "Le maire décide seul."),
    )


def test_an_article_missing_from_the_output_is_removed():
    assert [c.alinea for c in preview([]).changes] == [1, 2, 3]
