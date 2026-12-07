"""Brouillons : valeurs immuables, conflits entre eux."""

import dataclasses

from engine.domain.documents import Amendment, Article, Text
from engine.domain.refusal import Reason, Refusal
from engine.usecases.draft import draft
from engine.usecases.merge import resolve_conflicts

TEXT = Text("PION1", (Article("3", ("Le premier alinéa.", "Le deuxième alinéa.")),))


def amendment(paragraph, number="CE1"):
    return Amendment(number, "ART. 3", f"<p>{paragraph}</p>")


DELETE_1 = amendment("Supprimer l’alinéa 1.")
DELETE_ARTICLE = amendment("Supprimer cet article.", number="CE3")


def test_drafts_are_immutable_values():
    original = draft(TEXT, DELETE_1)
    assert original.applicable
    refused = original.with_refusals({0: Refusal(Reason.CONFLICT)})
    assert original.applicable and not refused.applicable
    assert dataclasses.is_dataclass(original) and original.instructions[0].reason is None
    assert not original.refused(Refusal(Reason.AMBIGUOUS)).applicable


def test_resolve_conflicts_returns_new_drafts_and_leaves_its_input():
    drafts = [draft(TEXT, DELETE_1), draft(TEXT, DELETE_ARTICLE)]
    merged = resolve_conflicts(drafts)
    assert [d.applicable for d in drafts] == [True, True]
    assert [d.applicable for d in merged] == [False, False]
    assert merged[0].instructions[0].reason is Reason.CONFLICT
