"""Les fragments publics du diff, et la source de chaque modification."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ChangeId:
    amendment_id: str
    clause_lines: tuple[int, int]


@dataclass(frozen=True)
class Kept:
    text: str


@dataclass(frozen=True)
class Written:
    text: str
    by: ChangeId


@dataclass(frozen=True)
class Deleted:
    text: str
    by: ChangeId


Fragment = Kept | Written | Deleted
Diff = tuple[tuple[Fragment, ...], ...]
