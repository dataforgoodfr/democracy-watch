"""Applique les amendements d'un article dans l'ordre et restitue le texte, le diff et les résultats."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from .apply import projection
from .apply.render import projected_text
from .resolve.article import ResolutionError, index_article, resolve
from .parse import bind, syntax
from .fragments import ChangeId, Diff
from .parse.grammar import ParseError
from .parse.repair import read_dispositif
from .apply.projection import Projection


@dataclass(frozen=True)
class Amendment:
    name: str
    dispositif: str
    sub_amendments: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Error:
    by: ChangeId
    stage: Literal["read", "apply"]
    message: str


@dataclass(frozen=True)
class Applied:
    """L'amendement s'est appliqué. *skipped* contient les erreurs des
    sous-amendements écartés. *repairs* indique les corrections qui ont
    permis l'analyse du dispositif (`parse.repair.read_dispositif`)."""

    skipped: tuple[Error, ...] = ()
    repairs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Failed:
    error: Error


@dataclass(frozen=True)
class SubStep:
    sub_amendment: str
    dispositif: str | Error
    repairs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Trace:
    article: str
    subs: tuple[SubStep, ...]


@dataclass(frozen=True)
class Outcome:
    amendment_id: str
    status: Applied | Failed
    trace: Trace | None = None


@dataclass(frozen=True)
class Projected:
    text: str
    diff: Diff
    outcomes: tuple[Outcome, ...]


Failure = ParseError | bind.BindError | ResolutionError | projection.MappingError
Stage = Literal["parse", "bind", "resolve", "map"]


def describe(failure: Failure) -> tuple[Stage, str]:
    match failure:
        case ParseError():
            return "parse", "unrecognised instruction"
        case bind.BindError():
            return "bind", str(failure)
        case ResolutionError():
            return "resolve", str(failure)
        case projection.MappingError():
            return "map", str(failure)


class AmendmentError(Exception):
    def __init__(self, by: ChangeId, cause: Failure) -> None:
        self.by = by
        self.cause = cause
        stage, reason = describe(cause)
        super().__init__(f"{stage}: {reason}")


def _error(failure: AmendmentError) -> Error:
    return Error(failure.by, "read" if isinstance(failure.cause, ParseError) else "apply", str(failure))


def _parse(
    text: str, amendment_id: str, *, check_counts: bool = True,
) -> tuple[syntax.Document, tuple[str, ...]]:
    try:
        return read_dispositif(text, check_counts=check_counts)
    except ParseError as error:
        raise AmendmentError(ChangeId(amendment_id, (error.line, error.line)), error) from error


def apply(state: Projection, document: syntax.Document, *, amendment_id: str) -> Projection:
    try:
        clauses = bind.bind(document)
    except bind.BindError as error:
        raise AmendmentError(ChangeId(amendment_id, error.lines), error) from error
    for clause in clauses:
        by = ChangeId(amendment_id, clause.lines)
        try:
            actions = tuple(resolve(state.original, action) for action in clause.actions)
            state = projection.apply(state, actions, by=by)
        except (ResolutionError, projection.MappingError) as error:
            raise AmendmentError(by, error) from error
    return state


def apply_sub_amendment(dispositif: str, document: syntax.Document, *, amendment_id: str) -> str:
    """Applique un sous-amendement au dispositif laissé par les précédents."""
    original = projection.start(index_article(dispositif), dispositif=True)
    return projection.render_text(apply(original, document, amendment_id=amendment_id))


def amend(state: Projection, amendment: Amendment, *, trace: bool = False) -> tuple[Projection, Outcome]:
    """Applique les sous-amendements au dispositif, puis l'amendement à l'article.

    Un sous-amendement en échec laisse intact le dispositif courant. En cas
    d'échec de l'amendement, renvoie la projection d'entrée avec le résultat
    d'échec et, si demandée, la trace des sous-amendements tentés.

    Les comptes annoncés valent pour le dispositif tel qu'écrit. Par exemple,
    le sous-amendement 65 au 58 (Rect) supprime un des neuf alinéas annoncés
    (DLR5L17N53159 séance).
    """
    dispositif = amendment.dispositif
    skipped: list[Error] = []
    sub_steps: list[SubStep] | None = [] if trace else None
    for name, instruction in amendment.sub_amendments:
        try:
            document, repairs = _parse(instruction, name)
            dispositif = apply_sub_amendment(dispositif, document, amendment_id=name)
        except AmendmentError as failure:
            error = _error(failure)
            skipped.append(error)
            if sub_steps is not None:
                sub_steps.append(SubStep(name, error))
        else:
            if sub_steps is not None:
                sub_steps.append(SubStep(name, dispositif, repairs))

    status: Applied | Failed
    try:
        document, repairs = _parse(dispositif, amendment.name, check_counts=dispositif == amendment.dispositif)
        state = apply(state, document, amendment_id=amendment.name)
    except AmendmentError as failure:
        status = Failed(_error(failure))
    else:
        status = Applied(tuple(skipped), repairs)

    amendment_trace = Trace(projection.render_text(state), tuple(sub_steps)) if sub_steps is not None else None
    return state, Outcome(amendment.name, status, amendment_trace)


def project(article: str, amendments: Sequence[Amendment], *, trace: bool = False) -> Projected:
    """Appliquer les amendements dans l'ordre. Un amendement en échec laisse
    l'article intact ; un sous-amendement en échec laisse intact le dispositif de
    son amendement.

    Les cibles désignent l'article d'origine pendant tout l'appel. Pour une
    nouvelle délibération, passer le texte du résultat précédent à un nouvel appel.
    """
    state = projection.start(index_article(article))
    outcomes = []
    for amendment in amendments:
        state, outcome = amend(state, amendment, trace=trace)
        outcomes.append(outcome)
    changes = projection.diff(state)
    return Projected(projected_text(changes), changes, tuple(outcomes))
