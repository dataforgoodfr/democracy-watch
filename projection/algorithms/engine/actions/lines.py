"""Les actions sur des alinéas entiers, et sur l'article entier."""

from dataclasses import dataclass

from projection.algorithms.engine.domain import (
    AFTER,
    BEFORE,
    Article,
    Reason,
    Refusal,
    insert,
    originals,
    positions,
    rewrite,
)


@dataclass(frozen=True)
class InsertLines:
    """Ajoute des alinéas avant ou après un alinéa ; sans numéro, au début ou à la fin de
    l'article."""

    alineas: tuple[int, ...]
    side: str
    lines: tuple[str, ...]

    def apply(self, article: Article) -> Article:
        size = len(originals(article))
        numbers = positions(self.alineas, size)

        if len(numbers) > 1:
            raise Refusal(Reason.INCONSISTENT)
        numbers = numbers or list(range(1, size + 1))

        if self.side in ("before", "start"):
            return insert(article, (numbers[0], BEFORE), self.lines)
        return insert(article, (numbers[-1], AFTER), self.lines)


@dataclass(frozen=True)
class RewriteLines:
    """Réécrit des alinéas qui se suivent."""

    alineas: tuple[int, ...]
    lines: tuple[str, ...]

    def apply(self, article: Article) -> Article:
        targets = originals(article)
        numbers = positions(self.alineas, len(targets))

        if numbers != list(range(numbers[0], numbers[-1] + 1)):
            raise Refusal(Reason.INCONSISTENT)
        if any(targets[n - 1].text is None for n in numbers):
            raise Refusal(Reason.TARGET_GONE)

        article = rewrite(article, {targets[n - 1].key: None for n in numbers})

        # Le nouveau texte n'est plus modifiable : ce n'est pas un alinéa d'origine.
        return insert(article, (numbers[0], AFTER), self.lines, first=True)


@dataclass(frozen=True)
class DeleteLines:
    """Supprime des alinéas ; ceux déjà retirés le restent."""

    alineas: tuple[int, ...]

    def apply(self, article: Article) -> Article:
        targets = originals(article)
        numbers = positions(self.alineas, len(targets))
        return rewrite(article, {targets[n - 1].key: None for n in numbers})


@dataclass(frozen=True)
class RewriteArticle:
    """Réécrit l'article entier ; les alinéas ajoutés disparaissent aussi."""

    lines: tuple[str, ...]

    def apply(self, article: Article) -> Article:
        article = DeleteArticle().apply(article)
        return insert(article, (1, AFTER), self.lines, first=True)


@dataclass(frozen=True)
class DeleteArticle:
    """Supprime l'article entier, alinéas ajoutés compris."""

    def apply(self, article: Article) -> Article:
        return rewrite(article, {line.key: None for line in article})
