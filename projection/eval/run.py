"""Lance l'évaluation : fait tourner les algorithmes sur le corpus et affiche leurs scores.

Usage, depuis la racine du repo, une fois le corpus téléchargé (scripts/eval_corpus.py) :
    uv run python -m projection.eval.run                  # tous les algorithmes
    uv run python -m projection.eval.run identity         # ceux nommés
    uv run python -m projection.eval.run --split test --json results.json
    uv run python -m projection.eval.run --jsonl scores.jsonl   # une ligne plate par résultat
    uv run python -m projection.eval.run --changed origin/main  # ceux modifiés depuis (commits)

Seuls les algorithmes nommés tournent. Pour se comparer à la prod (PRODUCTION, dans
projection/algorithms/__init__.py), la nommer aussi : `run mon_algo identity`.
Les textes budgétaires (PLF, PLFSS) sont écartés, comme le prévoit la RFC.
"""

import argparse
import dataclasses
import inspect
import json
import re
import subprocess
from pathlib import Path

from projection.algorithms import PRODUCTION, Algorithm, all_algorithms
from projection.eval import corpus
from projection.eval.formats import Step, SubsetSummary
from projection.eval.metrics import score_step, summarize

ALGORITHMS_DIR = Path(__file__).resolve().parent.parent / "algorithms"
SHARED_FILES = {"scripts/eval_corpus.py", ".github/workflows/eval.yml"}

# Colonnes du tableau : titre → (métrique, score). Le JSON contient tous les scores.
SHOWN = {
    "identical": ("identical", "identical"),
    "presence": ("presence", "presence"),
    "words f1": ("words", "f1"),
}
TITLES = {
    "changed": "Articles with changes",
    "all": "All articles",
    "unchanged": "Articles without changes",
}


def misplaced(algorithm: Algorithm) -> bool:
    """Vrai si l'algorithme n'est pas défini dans son propre dossier, à son nom
    (projection/algorithms/<name>/) : un algorithme dans un fichier seul est refusé."""
    return Path(inspect.getfile(type(algorithm))).parent.name != algorithm.name


def is_ignored(path: Path) -> bool:
    """La doc, les tests et la visionneuse ne changent les scores d'aucun algorithme."""
    if path.suffix == ".md" or path.name.startswith("test_") or path.name.endswith("_test.py"):
        return True
    return "tests" in path.parts or path.parts[:2] == ("projection", "tools")


def with_importers(names: list[str], algorithms_dir: Path) -> set[str]:
    """Les algorithmes nommés et ceux qui importent leur code, directement ou non."""
    sources = {
        folder.name: "\n".join(
            path.read_text(encoding="utf-8")
            for path in folder.rglob("*.py")
            if not is_ignored(path.relative_to(algorithms_dir))
        )
        for folder in algorithms_dir.iterdir()
        if folder.is_dir()
    }
    found = set(names)
    todo = list(names)
    while todo:
        imported = re.compile(rf"\bprojection\.algorithms\.{re.escape(todo.pop())}\b")
        importers = {name for name, source in sources.items() if imported.search(source)} - found
        found |= importers
        todo += importers
    return found


def changed_algorithms(
    paths: list[str],
    available: list[str],
    production: str = PRODUCTION,
    algorithms_dir: Path = ALGORITHMS_DIR,
) -> list[str]:
    """Algorithmes affectés par les fichiers modifiés (dans l'ordre de available)."""
    touched: list[str] = []
    init_changed = False
    for raw in paths:
        path = Path(raw)
        if is_ignored(path):
            continue
        if raw in SHARED_FILES:
            return list(available)
        if not path.parts or path.parts[0] != "projection":
            continue
        if path.parts == ("projection", "algorithms", "__init__.py"):
            init_changed = True
        elif len(path.parts) >= 4 and path.parts[1] == "algorithms":
            touched.append(path.parts[2])
        else:
            # Code partagé : base.py, eval/, datasources/…
            return list(available)
    present = {
        name
        for name in with_importers(touched, algorithms_dir)
        if name in available
        or ((algorithms_dir / name).is_dir() and any((algorithms_dir / name).rglob("*.py")))
    }
    if present:
        known = [name for name in available if name in present]
        unknown = sorted(present - set(available))
        return known + unknown
    if init_changed:
        return [production]  # un nom inconnu fait échouer select
    return []


def git_changed_files(ref: str) -> list[str]:
    """Fichiers modifiés entre ref et HEAD ; un fichier déplacé compte à ses deux emplacements."""
    # quotePath=false : sinon git met entre guillemets les chemins accentués
    command = ["git", "-c", "core.quotePath=false", "diff", "--name-only", "--no-renames"]
    try:
        out = subprocess.run(
            [*command, f"{ref}...HEAD"],
            check=True,
            capture_output=True,
            encoding="utf-8",
        ).stdout
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.stderr.strip() or f"git diff failed for {ref}") from None
    return out.splitlines()


def select(names: list[str]) -> list[Algorithm]:
    """Les algorithmes nommés, dans l'ordre et sans doublon, tous si aucun."""
    available = {algorithm.name: algorithm for algorithm in all_algorithms()}
    unknown = [name for name in names if name not in available]
    if unknown:
        raise SystemExit(f"Unknown algorithms: {unknown}. Available: {sorted(available)}")
    chosen = [available[name] for name in dict.fromkeys(names or available)]
    wrong = [algorithm.name for algorithm in chosen if misplaced(algorithm)]
    if wrong:
        raise SystemExit(
            f"Algorithms not in their own folder: {wrong}. "
            "Each algorithm lives in projection/algorithms/<name>/."
        )
    return chosen


def load_steps(split: str) -> list[Step]:
    """Les étapes du corpus pour ce split, hors textes budgétaires."""
    path = Path(corpus.CORPORA[split])
    if not path.exists():
        raise SystemExit(
            f"No {split} corpus: run "
            f"`uv run python -m scripts.eval_corpus download --split {split}`."
        )
    steps = map(json.loads, path.read_text(encoding="utf-8").splitlines())
    return [step for step in steps if not step["finances"]]


def evaluate(algorithm: Algorithm, steps: list[Step]) -> dict[str, SubsetSummary]:
    rows = []
    for step in steps:
        prediction = algorithm.predict(step["entree"]["articles"], step["amendements"])
        rows += score_step(step, prediction)
    return summarize(rows)


def table(results: dict[str, dict[str, SubsetSummary]]) -> str:
    """Un tableau par sous-ensemble d'articles, une ligne par algorithme."""
    lines = ["Mean score per article, from 0 to 1, where 1 is perfect."]
    header = "".join(f"{title:>12}" for title in SHOWN)
    for subset, summary in next(iter(results.values())).items():
        lines += ["", f"{TITLES.get(subset, subset)}: {summary.articles} articles"]
        lines.append(f"  {'algorithm':<20}{header}")
        for name, result in results.items():
            label = f"{name} (prod)" if name == PRODUCTION else name
            cells = []
            for metric, key in SHOWN.values():
                stats = result[subset].scores.get(metric, {}).get(key)
                if stats is None or stats["mean"] is None:
                    cells.append("—")
                else:
                    cells.append(f"{stats['mean']:.3f}")
            lines.append(f"  {label:<20}" + "".join(f"{cell:>12}" for cell in cells))
    return "\n".join(lines)


def flat_rows(
    results: dict[str, dict[str, SubsetSummary]], manifest: dict, split: str
) -> list[dict]:
    """Une ligne par algorithme et sous-ensemble d'articles, une colonne par score moyen : un
    tableau lisible tel quel (visualiseur de Hugging Face). Une colonne s'appelle comme la
    métrique, suivie du score s'il est différent (« words_f1 »)."""
    rows = []
    for name, result in results.items():
        for subset, summary in result.items():
            row = {"corpus": manifest["nom"], "version": manifest["version"][:8], "split": split}
            row |= {"algorithm": name, "subset": subset, "articles": summary.articles}
            for metric, scores in summary.scores.items():
                for key, stats in scores.items():
                    row[metric if key == metric else f"{metric}_{key}"] = stats["mean"]
            rows.append(row)
    return rows


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Evaluate algorithms on the corpus.")
    parser.add_argument("algorithms", nargs="*", help="algorithm names, all by default")
    parser.add_argument(
        "--changed", metavar="REF", help="only algorithms affected by git changes since REF"
    )
    parser.add_argument("--split", choices=corpus.SPLITS, default="dev")
    parser.add_argument("--json", type=Path, help="also write every score to this file")
    parser.add_argument("--jsonl", type=Path, help="also write the mean scores as flat rows")
    args = parser.parse_args(argv)
    if args.algorithms and args.changed:
        raise SystemExit("Pass either algorithm names or --changed, not both.")
    if args.changed:
        available = [algorithm.name for algorithm in all_algorithms()]
        names = changed_algorithms(git_changed_files(args.changed), available)
        if not names:
            print("No algorithm affected by changes.")
            if args.json:
                args.json.write_text("{}\n", encoding="utf-8")
            if args.jsonl:
                args.jsonl.write_text("", encoding="utf-8")
            return
        algorithms = select(names)
    else:
        algorithms = select(args.algorithms)
    steps = load_steps(args.split)
    manifest = json.loads(Path(corpus.MANIFEST).read_text(encoding="utf-8"))
    version = manifest["version"]
    print(f"Corpus {version[:8]}, split {args.split}: {len(steps)} steps, budget texts excluded")
    results = {algorithm.name: evaluate(algorithm, steps) for algorithm in algorithms}
    print(table(results))
    if args.json:
        data = {
            name: {s: dataclasses.asdict(v) for s, v in r.items()} for name, r in results.items()
        }
        args.json.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.jsonl:
        rows = flat_rows(results, manifest, args.split)
        lines = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        args.jsonl.write_text(lines, encoding="utf-8")


if __name__ == "__main__":
    main()
