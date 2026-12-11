"""Garder la numérotation du texte d'entrée pendant qu'on applique les amendements.

Les amendements visent les alinéas par leur numéro dans le texte d'entrée (« à l'alinéa 3 »), même
après que d'autres amendements ont inséré ou supprimé des alinéas avant. Chaque ligne d'un article
en cours d'amendement garde donc la trace de l'alinéa d'entrée dont elle vient (TrackedLine).
"""

import difflib
from typing import NamedTuple

from projection.eval.metrics.text import normalize


class TrackedLine(NamedTuple):
    """Une ligne d'un article en cours d'amendement, avec l'alinéa d'entrée dont elle vient."""

    input_alinea: int | None  # alinéa du texte d'entrée d'où elle vient ; None si insérée
    text: str | None  # son texte ; None si un amendement a supprimé l'alinéa


def number_lines(lignes: list[str]) -> list[TrackedLine]:
    """Les lignes d'un texte d'entrée : la n-ième vient de l'alinéa n."""
    tracked_lines = []
    for alinea, ligne in enumerate(lignes, start=1):
        tracked_lines.append(TrackedLine(alinea, ligne))
    return tracked_lines


def keep_visible_text(tracked_lines: list[TrackedLine]) -> list[str]:
    """Le texte des lignes, sans les alinéas supprimés."""
    visible_text = []
    for tracked_line in tracked_lines:
        if tracked_line.text is not None:
            visible_text.append(tracked_line.text)
    return visible_text


def realign(tracked_lines: list[TrackedLine], projected_lignes: list[str]) -> list[TrackedLine]:
    """Rattache les lignes renvoyées par leximpact (projected_lignes) aux alinéas d'entrée des
    lignes envoyées (tracked_lines) : une ligne inchangée ou réécrite garde son alinéa d'entrée,
    une ligne nouvelle n'en a pas, un alinéa d'entrée disparu garde sa place avec un texte None."""
    # Seules les lignes visibles ont été envoyées : leurs positions dans tracked_lines.
    sent_positions = []
    sent_texts = []
    for position, tracked_line in enumerate(tracked_lines):
        if tracked_line.text is not None:
            sent_positions.append(position)
            sent_texts.append(normalize(tracked_line.text))
    received_texts = []
    for ligne in projected_lignes:
        received_texts.append(normalize(ligne))
    matcher = difflib.SequenceMatcher(None, sent_texts, received_texts, autojunk=False)

    realigned: list[TrackedLine] = []
    next_position = 0  # les lignes de tracked_lines avant cette position sont déjà traitées

    def copy_deleted_lines_until(stop: int) -> None:
        """Recopie à leur place les alinéas déjà supprimés (non envoyés) avant stop."""
        nonlocal next_position
        for tracked_line in tracked_lines[next_position:stop]:
            if tracked_line.text is None:
                realigned.append(tracked_line)
        next_position = max(next_position, stop)

    # difflib découpe les deux listes en blocs : un bloc associe les lignes envoyées
    # [sent_start, sent_end) aux lignes reçues [received_start, received_end). Dans un bloc, la
    # k-ième ligne envoyée est rattachée à la k-ième ligne reçue.
    for _operation, sent_start, sent_end, received_start, received_end in matcher.get_opcodes():
        sent_count = sent_end - sent_start
        received_count = received_end - received_start
        for offset in range(sent_count):
            position = sent_positions[sent_start + offset]
            copy_deleted_lines_until(position)
            next_position = position + 1
            input_alinea = tracked_lines[position].input_alinea
            if offset < received_count:
                # Une ligne reçue en face : c'est la même ligne, éventuellement réécrite.
                received_ligne = projected_lignes[received_start + offset]
                realigned.append(TrackedLine(input_alinea, received_ligne))
            elif input_alinea is not None:
                # Plus de ligne reçue en face : l'alinéa d'entrée a été supprimé, il garde sa
                # place pour que les numéros des alinéas suivants ne bougent pas.
                realigned.append(TrackedLine(input_alinea, None))
            # Sinon, une ligne insérée plus tôt dans l'étape vient d'être supprimée : elle
            # disparaît.
        # Les lignes reçues en plus ont été insérées par l'amendement : pas d'alinéa d'entrée.
        for received in range(received_start + sent_count, received_end):
            realigned.append(TrackedLine(None, projected_lignes[received]))
    copy_deleted_lines_until(len(tracked_lines))
    return realigned
