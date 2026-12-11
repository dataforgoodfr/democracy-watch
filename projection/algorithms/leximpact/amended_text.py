"""Le texte en cours d'amendement : les articles du texte d'entrée, auxquels on applique les
amendements un à un.

leximpact applique un amendement isolé à un article. AmendedText garde l'état de tous les articles
entre deux amendements : leurs lignes (numérotées comme le texte d'entrée), les articles supprimés,
et les articles créés.
"""

import dataclasses
import enum
from collections.abc import Callable

from projection.algorithms.leximpact.adapter import (
    EMPTY_ARTICLE_HTML,
    ProjectionResult,
    build_tisseuse_input,
    convert_tracked_lines_to_html,
    read_projection,
)
from projection.algorithms.leximpact.amendements import TargetPosition, parse_targeted_article
from projection.algorithms.leximpact.node import PROJECTED
from projection.algorithms.leximpact.tracked_lines import (
    TrackedLine,
    keep_visible_text,
    number_lines,
    realign,
)
from projection.eval.formats import CorpusArticle
from projection.eval.metrics.text import number_key

# Envoie un amendement à leximpact : (HTML de l'article, entrée de Tisseuse) → réponse de leximpact.
# En production, Bridge.send_amendement ; dans les tests, une fausse fonction, sans Node.
SendAmendement = Callable[[str, dict], dict]


class ArticleState(enum.Enum):
    """L'état d'un article pendant qu'on lui applique les amendements. Un article supprimé reste
    dans la liste : il sert d'ancre aux amendements « APRÈS ART. X »."""

    # L'article existe : les amendements s'y appliquent.
    PRESENT = enum.auto()
    # Déjà supprimé dans le texte d'entrée : un amendement peut le rétablir.
    DELETED_IN_INPUT = enum.auto()
    # Supprimé par un amendement appliqué : les amendements suivants sur lui sont tombés, on les
    # ignore.
    DELETED_BY_AMENDEMENT = enum.auto()


@dataclasses.dataclass
class _Article:
    """Un article en cours d'amendement. Ses lignes restent rattachées aux alinéas du texte
    d'entrée (TrackedLine), que visent les amendements."""

    numero: str | None  # None pour un article créé par un amendement
    tracked_lines: list[TrackedLine]
    state: ArticleState = ArticleState.PRESENT
    # Le dernier article créé « APRÈS » celui-ci : le suivant est inséré derrière lui, pour
    # garder l'ordre d'examen.
    last_created_after: _Article | None = None

    @classmethod
    def from_corpus(cls, article: CorpusArticle) -> _Article:
        if article.get("supprime"):
            state = ArticleState.DELETED_IN_INPUT
        else:
            state = ArticleState.PRESENT
        return cls(article["numero"], number_lines(article["lignes"]), state)

    def to_corpus(self) -> CorpusArticle:
        lignes = keep_visible_text(self.tracked_lines)
        if self.numero is None:  # créé par un amendement
            return CorpusArticle(numero=None, lignes=lignes)
        supprime = self.state is not ArticleState.PRESENT
        return CorpusArticle(numero=self.numero, lignes=lignes, supprime=supprime)

    def to_html(self) -> str:
        """Le HTML envoyé à leximpact. Un article supprimé est envoyé vide : il peut être rétabli,
        ou servir d'ancre à un article créé."""
        if self.state is ArticleState.PRESENT:
            return convert_tracked_lines_to_html(self.tracked_lines)
        return EMPTY_ARTICLE_HTML


class AmendedText:
    """Un texte qu'on amende, un amendement après l'autre.

    apply_amendement modifie le texte et ne renvoie rien ; to_corpus lit le texte et ne le modifie
    pas. Il applique les amendements qu'on lui donne, dans l'ordre où on les donne."""

    def __init__(self, entree: list[CorpusArticle], send_amendement: SendAmendement):
        self.send_amendement = send_amendement
        self.articles: list[_Article] = []
        for corpus_article in entree:
            self.articles.append(_Article.from_corpus(corpus_article))
        # Les articles du texte d'entrée par numéro normalisé (« PREMIER » → « 1 ») : les
        # amendements les désignent ainsi. Les articles créés n'y sont pas, faute de numéro.
        self.articles_by_number: dict[str, _Article] = {}
        for article in self.articles:
            if article.numero is not None:
                self.articles_by_number[number_key(article.numero)] = article

    def apply_amendement(self, amendement: dict) -> None:
        """Applique un amendement à l'article qu'il vise et insère les articles qu'il crée. Il est
        ignoré s'il ne vise pas un article du texte, s'il est tombé, ou si leximpact ne sait pas
        le projeter : l'article reste alors tel quel."""
        targeted = parse_targeted_article(amendement.get("article_vise"))
        if targeted is None:
            return  # vise le titre, ou rien
        article = self.articles_by_number.get(targeted.normalized_number)
        if article is None:
            return  # article absent du texte d'entrée
        if targeted.position is TargetPosition.ON_ARTICLE:
            if article.state is ArticleState.DELETED_BY_AMENDEMENT:
                return  # article supprimé par un amendement précédent : celui-ci est tombé
        tisseuse_input = build_tisseuse_input(amendement, targeted.position, targeted.label)
        answer = self.send_amendement(article.to_html(), tisseuse_input)
        if answer["status"] != PROJECTED:
            return
        projection = read_projection(answer["html"])
        if targeted.position is TargetPosition.ON_ARTICLE:
            self._apply_projection_to_article(article, projection)
        self._insert_created_articles(article, targeted.position, projection)

    def to_corpus(self) -> list[CorpusArticle]:
        """Le texte dans son état actuel, au format de l'évaluation."""
        corpus_articles = []
        for article in self.articles:
            corpus_articles.append(article.to_corpus())
        return corpus_articles

    def _apply_projection_to_article(self, article: _Article, projection: ProjectionResult) -> None:
        """Met à jour un article avec le texte renvoyé par leximpact."""
        if article.state is ArticleState.DELETED_IN_INPUT:
            # Supprimé en entrée : seul un amendement qui lui redonne du texte le rétablit. Ses
            # alinéas sont alors numérotés à neuf.
            if projection.lignes and not projection.supprime:
                article.tracked_lines = number_lines(projection.lignes)
                article.state = ArticleState.PRESENT
            return
        article.tracked_lines = realign(article.tracked_lines, projection.lignes)
        if projection.supprime:
            article.state = ArticleState.DELETED_BY_AMENDEMENT

    def _insert_created_articles(
        self, anchor: _Article, position: TargetPosition, projection: ProjectionResult
    ) -> None:
        """Insère les articles créés par un amendement, dans l'ordre d'examen : « AVANT ART. X »
        juste avant X, « APRÈS ART. X » après X et après les articles déjà créés après X."""
        created = []
        for lignes in projection.created:
            created.append(_Article.from_corpus(CorpusArticle(numero=None, lignes=lignes)))
        if not created:
            return
        if position is TargetPosition.BEFORE_ARTICLE:
            insert_at = self._find_index(anchor)
        else:
            previous = anchor
            if anchor.last_created_after is not None:
                previous = anchor.last_created_after
            insert_at = self._find_index(previous) + 1
            anchor.last_created_after = created[-1]
        for offset, created_article in enumerate(created):
            self.articles.insert(insert_at + offset, created_article)

    def _find_index(self, wanted: _Article) -> int:
        """La position de cet article précis dans la liste (comparé par identité, pas par
        contenu)."""
        for index, article in enumerate(self.articles):
            if article is wanted:
                return index
        raise ValueError("The article is not in the list.")
