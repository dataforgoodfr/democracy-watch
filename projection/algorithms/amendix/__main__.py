"""Examiner un dispositif ou appliquer des amendements à un article en texte brut."""

import argparse
import sys

from .fragments import Fragment, Kept, Written
from .parse.bind import BindError, bind
from .parse.formatting import format_bound, format_document
from .parse.grammar import ParseError, parse
from .parse.repair import read_dispositif, repair
from .pipeline import Amendment, Failed, project
from .resolve.article import ResolutionError, index_article, resolve


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m projection.algorithms.amendix", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, description in (
        ("repair", "Afficher le dispositif corrigé"),
        ("parse", "Afficher les instructions"),
        ("bind", "Expliciter les renvois entre instructions"),
        ("resolve", "Localiser les cibles dans l’article d’origine"),
    ):
        command = commands.add_parser(name, help=description)
        if name == "parse":
            command.add_argument("--strict", action="store_true", help="Analyser sans correction")
        if name == "resolve":
            command.add_argument("article", metavar="ARTICLE")
        command.add_argument("text", nargs="?", metavar="DISPOSITIF", help="Par défaut, lire l’entrée standard")

    projection = commands.add_parser("project", help="Appliquer les amendements dans l’ordre")
    projection.add_argument("--diff", action="store_true", help="Afficher les modifications par amendement")
    projection.add_argument("--trace", action="store_true", help="Afficher chaque étape sur la sortie d’erreur")
    projection.add_argument("article", metavar="ARTICLE")
    projection.add_argument("texts", nargs="*", metavar="DISPOSITIF", help="Par défaut, lire l’entrée standard")
    return parser.parse_args(argv)


def _inspect(args: argparse.Namespace) -> None:
    text = args.text if args.text is not None else sys.stdin.read()
    if args.command == "repair":
        corrected, _ = repair(text.removesuffix("\n"))
        print(corrected)
        return

    if args.command == "parse" and args.strict:
        document = parse(text)
    else:
        document, _ = read_dispositif(text)
    if args.command == "parse":
        print(format_document(document))
        return

    clauses = bind(document)
    if args.command == "bind":
        print(*format_bound(clauses), sep="\n")
        return

    article = index_article(args.article)
    for clause in clauses:
        first, last = clause.lines
        for action in clause.actions:
            for target in resolve(article, action).targets:
                span = article.range_of(target.address)
                print(f"edit ({first}–{last}) [{span.first}:{span.past}] {article.text[span.first:span.past]!r}")


def _fragment(fragment: Fragment) -> str:
    if isinstance(fragment, Kept):
        return fragment.text
    sign = "+" if isinstance(fragment, Written) else "-"
    return f"[{sign}{fragment.by.amendment_id}:{fragment.text}]"


def _project(args: argparse.Namespace) -> int:
    texts = args.texts or [sys.stdin.read()]
    amendments = [Amendment(str(n), text) for n, text in enumerate(texts, 1)]
    result = project(args.article, amendments, trace=args.trace)
    status = 0
    for outcome in result.outcomes:
        if isinstance(outcome.status, Failed):
            error = outcome.status.error
            first, last = error.by.clause_lines
            print(f"Amendement {outcome.amendment_id}, lignes {first}–{last} : {error.message}", file=sys.stderr)
            status = 1
        if outcome.trace is not None:
            print(f"Après amendement {outcome.amendment_id} :\n{outcome.trace.article}", file=sys.stderr)
    if args.diff:
        print("\n".join("".join(map(_fragment, line)) for line in result.diff))
    else:
        sys.stdout.write(result.text)
    return status


def main(argv: list[str] | None = None) -> int:
    args = _arguments(argv)
    if args.command == "project":
        return _project(args)
    try:
        _inspect(args)
    except (ParseError, BindError, ResolutionError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
