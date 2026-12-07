"""Brouillon d'un amendement : instructions lues, planifiées contre l'article, pas encore décidées.

Un `Draft` est immuable : les étapes qui suivent (conflits) en rendent un nouveau.
"""

import dataclasses
import re
from collections.abc import Mapping

from engine.domain.documents import Amendment, Article, Text
from engine.domain.normalization import article_number, normalize
from engine.domain.patch import Patch
from engine.domain.refusal import Reason, Refusal
from engine.domain.tolerance import loosest
from engine.domain.trace import Instruction
from engine.domain.tree import ArticleTree, article_of
from engine.reading import read
from engine.reading.dispositif import dispositif_lines

_ADDITION = re.compile(r"(?:APRÈS|AVANT)\s+ART\.", re.I)
_ARTICLE_LABEL = re.compile(r"ART\.\s*(.+)", re.I)
_SEVERAL_ARTICLES = re.compile(r"\b(?:À|ET|OU)\b|[,;]")


def labelled_number(label: str | None) -> str:
    """Numéro de l'article visé : « ART. 5 BIS » → « 5 BIS », « ART. 1ER » → « PREMIER »."""
    if not label:
        raise Refusal(Reason.UNRESOLVED_ARTICLE, "aucun article visé")
    match = _ARTICLE_LABEL.fullmatch(normalize(label).strip())
    if not match:
        # « TITRE » : pas un article du texte.
        raise Refusal(Reason.OUT_OF_SCOPE, label)
    number = article_number(match[1])
    if _SEVERAL_ARTICLES.search(number):
        # « ART. 3 À 5 », « ART. 3 ET 4 » : plusieurs articles, aucun n'est identifié.
        raise Refusal(Reason.UNRESOLVED_ARTICLE, f"plusieurs articles visés : {label}")
    return number


@dataclasses.dataclass(frozen=True)
class Draft:
    """Un amendement lu et planifié contre son article.

    `article` : l'article de base, alinéas normalisés (None si non résolu) ; `body` : les lignes du
    dispositif. `instructions` et `patches` : une entrée par instruction, un patch vide pour une
    instruction refusée. `refusal` : refus de tout l'amendement avant ou hors de l'analyse (article
    inconnu ou hors périmètre). `creates` : l'amendement ajoute un article (« APRÈS ART. 5 »), dont
    `body` est le texte.
    """

    amendment: Amendment
    number: str | None = None
    article: Article | None = None
    body: tuple[str, ...] = ()
    instructions: tuple[Instruction, ...] = ()
    patches: tuple[Patch, ...] = ()
    refusal: Refusal | None = None
    text_uid: str = ""
    creates: bool = False

    @property
    def origin(self) -> str:
        """Ce qui marque les mots écrits par cet amendement : identifiant, sinon numéro."""
        return self.amendment.id or self.amendment.number

    @property
    def tree(self) -> ArticleTree | None:
        """L'arbre de l'article de base, avec ses identifiants (None si l'article est inconnu)."""
        return None if self.article is None else article_of(self.text_uid, self.article)

    @property
    def applicable(self) -> bool:
        """Vrai si l'amendement n'est refusé ni en bloc ni par une de ses instructions."""
        return self.refusal is None and all(i.reason is None for i in self.instructions)

    @property
    def patch(self) -> Patch:
        """Les splices de toutes les instructions, à la suite."""
        return tuple(splice for patch in self.patches for splice in patch)

    def refused(self, refusal: Refusal) -> Draft:
        """Le même brouillon, refusé en bloc : sans instructions, il n'a rien à tracer."""
        return dataclasses.replace(self, refusal=refusal, instructions=(), patches=())

    def with_refusals(self, refusals: Mapping[int, Refusal]) -> Draft:
        """Le même brouillon, dont les instructions d'indice donné sont refusées."""
        instructions = tuple(
            dataclasses.replace(instruction, reason=refusals[k].reason, detail=refusals[k].detail)
            if k in refusals
            else instruction
            for k, instruction in enumerate(self.instructions)
        )
        return dataclasses.replace(self, instructions=instructions)


def _plan(instruction: Instruction, article: Article, origin: str) -> tuple[Instruction, Patch]:
    """L'instruction (ou la raison de son refus) et son patch contre `article`.

    Les splices du patch portent `origin`, l'amendement qui les écrit.
    """
    if instruction.operation is None:
        return instruction, ()
    try:
        patch = instruction.operation.plan(article)
    except Refusal as refusal:
        return dataclasses.replace(instruction, reason=refusal.reason, detail=refusal.detail), ()
    patch = tuple(dataclasses.replace(splice, origin=origin) for splice in patch)
    tolerance = loosest(splice.tolerance for splice in patch)
    return dataclasses.replace(instruction, tolerance=tolerance), patch


def _addition(text: Text, amendment: Amendment) -> Draft:
    """Un article additionnel : le dispositif est son texte, il n'y a rien à analyser."""
    try:
        body = dispositif_lines(amendment.body_html)
        if not body:
            raise Refusal(Reason.OUT_OF_SCOPE, "dispositif vide")
    except Refusal as refusal:
        return Draft(amendment, refusal=refusal)
    return Draft(amendment, body=body, text_uid=text.uid, creates=True)


def draft(text: Text, amendment: Amendment) -> Draft:
    """Lit `amendment` et le planifie contre son article de `text`."""
    if _ADDITION.match(amendment.target_label or ""):
        return _addition(text, amendment)
    number = None
    try:
        number = labelled_number(amendment.target_label)
        found = text.find(number)
        body = dispositif_lines(amendment.body_html)
    except Refusal as refusal:
        return Draft(amendment, number, refusal=refusal)
    article = dataclasses.replace(found, lines=tuple(normalize(line) for line in found.lines))
    result = Draft(amendment, number, article, body, text_uid=text.uid)
    planned = [_plan(instruction, article, result.origin) for instruction in read(body)]
    return dataclasses.replace(
        result,
        instructions=tuple(instruction for instruction, _ in planned),
        patches=tuple(patch for _, patch in planned),
    )
