"""Projection d'une étape d'après son plan (`plan.plan_stage`) : chaque article, une
délibération après l'autre (`project_article`), les articles additionnels et le
texte entier (`project_stage`)."""

from projection.eval.formats import CorpusArticle

from .fragments import ChangeId, Kept, Written
from .pipeline import Amendment, Applied, Failed, Outcome, Projected, SubStep, Trace, project
from .diff import compose
from .plan import CorpusAmendment, Plan, amendment_label, article_key, article_text, plan_stage
from .preprocess import preprocess


def lines(text: str) -> list[str]:
    """Les alinéas d'un texte projeté, un par ligne ; aucun pour un texte vide."""
    return text.split("\n") if text else []


def prepare_amendment(plan: Plan, amendment: CorpusAmendment) -> Amendment:
    """Convertit un amendement du corpus en `Amendment` avec son dispositif en
    texte brut et ses sous-amendements adoptés dans l'ordre du vote."""
    return Amendment(
        amendment_label(amendment),
        preprocess(amendment.get("dispositif") or ""),
        tuple((amendment_label(sub), preprocess(sub.get("dispositif") or "")) for sub in plan.subs(amendment)),
    )


def project_article(before: list[str], plan: Plan, *, trace: bool = False) -> Projected:
    """L'article *before* (ses alinéas) après les amendements de *plan*.

    Chaque délibération a un texte d'origine commun à tous ses amendements.
    C'est *before* pour la première, puis le texte produit par la précédente.
    Le diff relie *before* au texte final et les résultats suivent l'ordre du vote.
    """
    original = "\n".join(before)
    result: Projected | None = None
    for amendments in plan.deliberations():
        text = original if result is None else result.text
        prepared = [prepare_amendment(plan, amendment) for amendment in amendments]
        current = project(text, prepared, trace=trace)
        if result is None:
            result = current
            continue
        result = Projected(
            text=current.text,
            diff=compose(result.diff, current.diff),
            outcomes=result.outcomes + current.outcomes,
        )

    if result is None:
        # Un plan vide passe aussi par project pour produire le diff de l'article.
        return project(original, [], trace=trace)
    return result


def new_article(amendment: Amendment, *, trace: bool = False) -> Projected:
    """L'article additionnel qu'insère *amendment* : son dispositif, après ses
    sous-amendements, appliqués l'un après l'autre ; celui qui échoue est laissé de
    côté (`Applied.skipped`), comme sur un article existant. Tout son texte est écrit
    par lui."""
    body = lines(amendment.dispositif)
    subs: list[SubStep] = []
    if amendment.sub_amendments:
        projected = project(
            "\n".join(body), [Amendment(name, text) for name, text in amendment.sub_amendments], trace=True,
        )
        for outcome in projected.outcomes:
            if isinstance(outcome.status, Failed):
                subs.append(SubStep(outcome.amendment_id, outcome.status.error))
                continue
            assert outcome.trace is not None
            subs.append(SubStep(outcome.amendment_id, outcome.trace.article, outcome.status.repairs))
            body = lines(outcome.trace.article)
    skipped = tuple(sub.dispositif for sub in subs if not isinstance(sub.dispositif, str))
    by = ChangeId(amendment.name, (1, len(body)))
    diff = tuple((Written(line, by),) if line else () for line in body)
    text = "\n".join(body)
    steps = Trace(text, tuple(subs)) if trace else None
    return Projected(text, diff, (Outcome(amendment.name, Applied(skipped), steps),))


def _unchanged(article: CorpusArticle) -> Projected:
    """L'article qu'aucun amendement ne vise, avec sa typographie d'origine."""
    kept = [] if article.get("supprime") else article["lignes"]
    return Projected("\n".join(kept), tuple((Kept(line),) if line else () for line in kept), ())


def project_stage(
    articles: list[CorpusArticle], amendments: list[CorpusAmendment], *, trace: bool = False,
) -> list[tuple[str | None, Projected]]:
    """Projette le texte d'entrée : le numéro et le résultat de chaque article, dans l'ordre,
    puis les nouveaux, sans numéro (None), dans l'ordre du vote. Un article supprimé reste,
    avec un texte vide."""
    stage = plan_stage(amendments)
    projected: list[tuple[str | None, Projected]] = []
    for article in articles:
        number = article_key(article["numero"])
        plan = None if number is None else stage.existing.get(number)
        # Un article supprimé part d'un texte vide pour permettre son rétablissement.
        result = project_article(article_text(article), plan, trace=trace) if plan else _unchanged(article)
        projected.append((article["numero"], result))

    for plan in stage.additional:
        result = new_article(prepare_amendment(plan, plan.amendments[0]), trace=trace)
        if result.text:
            projected.append((None, result))
    return projected
