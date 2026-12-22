"""Composition des diffs successifs d'un article en conservant la provenance des modifications."""

from .fragments import ChangeId, Deleted, Diff, Fragment, Kept, Written

# La provenance d'un caractère : gardé, écrit ou supprimé, et par quelle clause.
Origin = tuple[type[Fragment], ChangeId | None]
_KEPT: Origin = (Kept, None)


def compose(first: Diff, second: Diff) -> Diff:
    """Le diff de deux délibérations qui se suivent : *first* du texte d'origine au
    texte intermédiaire, *second* de lui au texte final. Le texte gardé par
    *second* garde sa provenance dans *first* ; le texte que *second*
    supprime l'est par lui s'il était d'origine, et disparaît s'il avait été
    écrit par *first* ; le texte que *first* supprime reste à sa place.

    Chaque diff se lit comme une suite de caractères, chacun avec sa
    provenance, la fin de chaque alinéa comprise : les caractères gardés et
    supprimés de *second* sont, un à un, ceux du texte intermédiaire, les
    caractères gardés et écrits de *first*.
    """
    intermediate = iter(_characters(first))
    composed: list[tuple[str | None, Origin]] = []

    def next_intermediate() -> tuple[str | None, Origin]:
        # Reporter les suppressions de la première délibération sans avancer dans le texte intermédiaire.
        for item in intermediate:
            if item[1][0] is not Deleted:
                return item
            composed.append(item)
        raise ValueError("les deux diffs ne se suivent pas")

    for character, origin in _characters(second):
        if origin[0] is Written:
            composed.append((character, origin))
            continue
        before, before_origin = next_intermediate()
        if before != character:
            raise ValueError("les deux diffs ne se suivent pas")
        if origin[0] is Kept:
            composed.append((character, before_origin))
        elif before_origin[0] is Kept:
            composed.append((character, origin))
    for item in intermediate:
        if item[1][0] is not Deleted:
            raise ValueError("les deux diffs ne se suivent pas")
        composed.append(item)
    return _group_paragraph_fragments(composed)


def _origin(fragment: Fragment) -> Origin:
    return _KEPT if isinstance(fragment, Kept) else (type(fragment), fragment.by)


def _characters(diff: Diff) -> list[tuple[str | None, Origin]]:
    """Les caractères du *diff*, chacun avec sa provenance, et la fin de chaque
    alinéa (None) : supprimée avec un alinéa supprimé, écrite avec un alinéa
    écrit, gardée sinon."""
    characters: list[tuple[str | None, Origin]] = []
    for line in diff:
        origins = [_origin(fragment) for fragment in line]
        for fragment, origin in zip(line, origins):
            characters.extend((character, origin) for character in fragment.text)
        kinds = {origin[0] for origin in origins}
        end = origins[-1] if len(kinds) == 1 and kinds != {Kept} else _KEPT
        characters.append((None, end))
    return characters


def _fragment(text: str, origin: Origin) -> Fragment:
    kind, by = origin
    if kind is Kept or by is None:
        return Kept(text)
    return Written(text, by) if kind is Written else Deleted(text, by)


def _group_paragraph_fragments(characters: list[tuple[str | None, Origin]]) -> Diff:
    """Regroupe les caractères contigus de même provenance en fragments, alinéa par alinéa."""
    diff: list[tuple[Fragment, ...]] = []
    line: list[tuple[str, Origin]] = []
    for character, origin in characters:
        if character is None:
            diff.append(tuple(_fragment(text, origin) for text, origin in line))
            line = []
        elif line and line[-1][1] == origin:
            line[-1] = (line[-1][0] + character, origin)
        else:
            line.append((character, origin))
    return tuple(diff)
