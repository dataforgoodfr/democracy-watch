"""Répartition des amendements adoptés dans le plan d'une étape."""

from projection.algorithms.amendix.plan import CorpusAmendment, Plan, plan_stage


def _amendment(number: int, target: str, *, body: str | None = None) -> CorpusAmendment:
    return {
        "uid": f"AMANR5L17PO1B0529P0D1N{number:06}",
        "numero_ordre": number,
        "article_vise": target,
        "sort": "Adopté",
        "dispositif": body or f"Supprimer l'alinéa {number}.",
    }


def test_stage_plan_classifies_amendments_in_vote_order() -> None:
    absent = _amendment(4, "ART. 9")
    first = _amendment(5, "ART. 1ER")
    after = _amendment(6, "APRÈS ART. 1ER", body="Le Gouvernement remet un rapport.")
    heading = _amendment(7, "APRÈS ART. 1ER", body="<p>Chapitre IV : Dispositions diverses.</p>")
    before = _amendment(8, "AVANT ART. PREMIER", body="La présente loi entre en vigueur le 1er janvier.")
    second = _amendment(9, "ART. PREMIER")
    another_after = _amendment(10, "APRÈS ART. 1ER", body="Un décret précise les modalités.")
    unsupported = _amendment(11, "TITRE")

    first_sub = {**_amendment(1, "ART. 1ER"), "parent_uid": first["uid"]}
    second_sub = {**_amendment(2, "ART. 1ER"), "parent_uid": first["uid"]}
    additional_sub = {**_amendment(3, "APRÈS ART. 1ER"), "parent_uid": after["uid"]}
    amendments = [
        second, another_after, second_sub, unsupported, before, additional_sub,
        heading, absent, after, first, first_sub,
    ]

    stage = plan_stage(amendments)

    assert list(stage.existing) == ["9", "PREMIER"]
    assert stage.existing == {
        "9": Plan([absent], {absent["uid"]: []}),
        "PREMIER": Plan([first, second], {first["uid"]: [first_sub, second_sub], second["uid"]: []}),
    }
    assert stage.additional == [
        Plan([after], {after["uid"]: [additional_sub]}),
        Plan([before], {before["uid"]: []}),
        Plan([another_after], {another_after["uid"]: []}),
    ]
