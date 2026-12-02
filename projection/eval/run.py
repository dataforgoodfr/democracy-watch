"""Lance l'évaluation : fait tourner les algorithmes sur le corpus et affiche leurs scores.

Usage, depuis la racine du repo, une fois le corpus téléchargé (scripts/eval_corpus.py) :
    uv run python -m projection.eval.run                  # tous les algorithmes
    uv run python -m projection.eval.run identity         # ceux nommés
    uv run python -m projection.eval.run --split test --json results.json
    uv run python -m projection.eval.run mon_algo --publish   # ses scores dev au leaderboard

La référence « identity » (recopier l'entrée) est toujours lancée : c'est le score à battre.
Les textes budgétaires (PLF, PLFSS) sont écartés, comme le prévoit la RFC.

evaluate_all calcule les résultats de tous les algorithmes sur tous les splits, pour la CI de
main et le leaderboard (scripts/eval_all.py). Seuls les algorithmes dont le code a changé depuis
les résultats précédents sont relancés, les autres en sont recopiés. L'empreinte d'un algorithme
couvre son fichier, ou tout son dossier (code et données) s'il en a un, et le code commun à
tous : classe de base, formats, métriques et projection/algorithms/commun/. Changer une métrique
relance donc tous les algorithmes. Le code qu'un algorithme importe d'ailleurs n'est pas couvert :
d'où la règle d'un dossier par algorithme.
"""

import argparse
import dataclasses
import hashlib
import inspect
import json
from pathlib import Path

from projection.algorithms import Algorithm, Identity, all_algorithms, base
from projection.eval import corpus, formats, metrics
from projection.eval.formats import CorpusArticle, Step, SubsetSummary
from projection.eval.metrics import score_step, summarize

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


def select(names: list[str]) -> list[Algorithm]:
    """Les algorithmes nommés, tous si aucun, toujours précédés de la référence."""
    available = {algorithm.name: algorithm for algorithm in all_algorithms()}
    unknown = [name for name in names if name not in available]
    if unknown:
        raise SystemExit(f"Unknown algorithms: {unknown}. Available: {sorted(available)}")
    chosen = dict.fromkeys([Identity.name, *(names or available)])
    return [available[name] for name in chosen]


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


def predict(algorithm: Algorithm, steps: list[Step]) -> list[list[CorpusArticle]]:
    """Les articles prédits par l'algorithme pour chaque étape, dans l'ordre des étapes."""
    return [algorithm.predict(step["entree"]["articles"], step["amendements"]) for step in steps]


def score(steps: list[Step], predictions: list[list[CorpusArticle]]) -> dict[str, SubsetSummary]:
    """Le résumé des scores des prédictions, une par étape."""
    rows = []
    for step, prediction in zip(steps, predictions, strict=True):
        rows += score_step(step, prediction)
    return summarize(rows)


def evaluate(algorithm: Algorithm, steps: list[Step]) -> dict[str, SubsetSummary]:
    return score(steps, predict(algorithm, steps))


# Le code d'un algorithme est dans projection/algorithms/ : un fichier, ou un dossier à son nom
# avec tout ce qui lui appartient (code et données). Le code partagé entre algorithmes va dans
# projection/algorithms/commun/, compté dans l'empreinte de tous.
ALGORITHMS = Path(base.__file__).resolve().parent
ROOT = ALGORITHMS.parent.parent


def files(folder: Path) -> list[Path]:
    """Les fichiers du dossier et de ses sous-dossiers, sans les caches de Python."""
    return sorted(p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts)


SHARED = [
    Path(base.__file__).resolve(),
    Path(formats.__file__).resolve(),
    *files(Path(metrics.__file__).resolve().parent),
    *files(ALGORITHMS / "commun"),
]


def algorithm_files(algorithm: Algorithm) -> list[Path]:
    """Le fichier de l'algorithme, ou tous les fichiers de son dossier s'il en a un."""
    source = Path(inspect.getsourcefile(type(algorithm)) or "").resolve()
    if not source.is_relative_to(ALGORITHMS):  # défini ailleurs, dans un test par exemple
        return [source]
    top = ALGORITHMS / source.relative_to(ALGORITHMS).parts[0]
    return [source] if top == source else files(top)


def fingerprint(algorithm: Algorithm) -> str:
    """Empreinte des fichiers de l'algorithme et du code commun."""
    digest = hashlib.sha256()
    for path in [*algorithm_files(algorithm), *SHARED]:
        # Le chemin compte aussi : déplacer du code d'un fichier à l'autre change l'empreinte.
        name = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path.name
        digest.update(str(name).encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def evaluate_all(
    previous: dict | None,
    algorithms: list[Algorithm],
    steps: dict[str, list[Step]],
    commit: str,
    version: str,
) -> tuple[dict, dict[tuple[str, str], list[dict]]]:
    """Les résultats de tous les algorithmes sur tous les splits, et les prédictions de ceux
    qui ont été relancés.

    previous : les résultats précédents, recopiés pour les algorithmes inchangés s'ils portent sur
    la même version du corpus. steps : les étapes de chaque split. Les prédictions sont indexées
    par (algorithme, split), une ligne {id, articles} par étape.
    """
    kept = previous["algorithms"] if previous and previous["corpus"] == version else {}
    entries, predictions = {}, {}
    for algorithm in algorithms:
        current = fingerprint(algorithm)
        if kept.get(algorithm.name, {}).get("fingerprint") == current:
            entries[algorithm.name] = kept[algorithm.name]
            continue
        scores = {}
        for split, split_steps in steps.items():
            predicted = predict(algorithm, split_steps)
            predictions[algorithm.name, split] = [
                {"id": step["id"], "articles": articles}
                for step, articles in zip(split_steps, predicted, strict=True)
            ]
            summary = score(split_steps, predicted)
            scores[split] = {subset: dataclasses.asdict(s) for subset, s in summary.items()}
        entries[algorithm.name] = {"fingerprint": current, "commit": commit, "scores": scores}
    return {"corpus": version, "commit": commit, "algorithms": entries}, predictions


def leaderboard(results: dict, name: str) -> list[dict]:
    """Une ligne par algorithme et par split : moyennes sur les articles que la cible modifie."""
    rows = []
    for algorithm, entry in results["algorithms"].items():
        for split, summary in entry["scores"].items():
            changed = summary["changed"]
            scores = changed["scores"]
            rows.append(
                {
                    "corpus": name,
                    "version": results["corpus"][:8],
                    "algorithm": algorithm,
                    "split": split,
                    "commit": entry["commit"][:7],
                    "articles": changed["articles"],
                    # Pas de score quand aucun article n'est modifié.
                    "identical": scores.get("identical", {}).get("identical", {}).get("mean"),
                    "presence": scores.get("presence", {}).get("presence", {}).get("mean"),
                    "words_f1": scores.get("words", {}).get("f1", {}).get("mean"),
                }
            )
    return rows


def table(results: dict[str, dict[str, SubsetSummary]]) -> str:
    """Un tableau par sous-ensemble d'articles, une ligne par algorithme."""
    lines = ["Mean score per article, from 0 to 1, where 1 is perfect."]
    header = "".join(f"{title:>12}" for title in SHOWN)
    for subset, summary in next(iter(results.values())).items():
        lines += ["", f"{TITLES.get(subset, subset)}: {summary.articles} articles"]
        lines.append(f"  {'algorithm':<20}{header}")
        for name, result in results.items():
            cells = []
            for metric, key in SHOWN.values():
                stats = result[subset].scores.get(metric, {}).get(key)
                if stats is None or stats["mean"] is None:
                    cells.append("—")
                else:
                    cells.append(f"{stats['mean']:.3f}")
            lines.append(f"  {name:<20}" + "".join(f"{cell:>12}" for cell in cells))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Evaluate algorithms on the corpus.")
    parser.add_argument("algorithms", nargs="*", help="algorithm names, all by default")
    parser.add_argument("--split", choices=corpus.SPLITS, default="dev")
    parser.add_argument("--json", type=Path, help="also write every score to this file")
    parser.add_argument(
        "--publish",
        action="store_true",
        help="publish the dev scores of the named algorithms to the leaderboard, as unofficial",
    )
    args = parser.parse_args(argv)
    # Les scores test ne se publient que par la CI.
    if args.publish and (args.split != "dev" or not args.algorithms):
        raise SystemExit(
            "--publish publishes dev scores of named algorithms only, for example: "
            "`uv run python -m projection.eval.run my_algo --publish`. "
            f"Available: {sorted(a.name for a in all_algorithms())}."
        )
    algorithms = select(args.algorithms)
    steps = load_steps(args.split)
    version = json.loads(Path(corpus.MANIFEST).read_text(encoding="utf-8"))["version"]
    print(f"Corpus {version[:8]}, split {args.split}: {len(steps)} steps, budget texts excluded")
    results = {algorithm.name: evaluate(algorithm, steps) for algorithm in algorithms}
    print(table(results))
    if args.json:
        data = {
            name: {s: dataclasses.asdict(v) for s, v in r.items()} for name, r in results.items()
        }
        args.json.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.publish:
        # Importé seulement pour publier : l'évaluation ne dépend pas de Hugging Face.
        from scripts import eval_all

        eval_all.submit([a for a in algorithms if a.name in args.algorithms], results)


if __name__ == "__main__":
    main()
