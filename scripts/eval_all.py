"""Les résultats de main sur Hugging Face : les calculer et les publier, avec le leaderboard.

    uv run python -m scripts.eval_all publish   # la CI, à chaque merge sur main

Lancée par la CI de main, une fois les deux splits du corpus téléchargés (scripts/eval_corpus.py).
Elle relit les derniers résultats de la version du corpus, ne relance que les algorithmes dont le
code a changé (evaluate_all, dans projection/eval/run.py) et publie, en un commit :

    resultats/<version du corpus>/scores/<commit>.json   les résultats de ce commit de main
    resultats/<version du corpus>/scores/main.json       les derniers résultats
    resultats/<version du corpus>/predictions/<algorithme>/<empreinte>/<split>.jsonl
    leaderboard/<corpus>.jsonl                           une ligne par algorithme et par split

Les prédictions sont rangées par empreinte du code : un algorithme inchangé n'est pas republié.

Un développeur peut aussi publier depuis son poste les scores dev de ses algorithmes, comme
soumissions non officielles (`uv run python -m projection.eval.run mon_algo --publish`) :

    soumissions/<corpus>/<algorithme>/<empreinte>.jsonl  une ligne : scores dev, branche, commit

Jamais de score test : il reste calculé par la CI.
"""

import argparse
import dataclasses
import json
import subprocess
from datetime import date

from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download
from huggingface_hub.errors import EntryNotFoundError

from projection.algorithms import Algorithm, all_algorithms
from projection.eval import corpus, run
from projection.eval.formats import SubsetSummary
from scripts import eval_corpus

REPO = "DataForGood/democracy-watch-projection-eval-results"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()


def scores_path(version: str, commit: str) -> str:
    return f"resultats/{version}/scores/{commit}.json"


def latest(version: str) -> dict | None:
    """Les derniers résultats publiés pour cette version du corpus, None s'il n'y en a pas."""
    try:
        path = hf_hub_download(REPO, scores_path(version, "main"), repo_type="dataset")
    except EntryNotFoundError:
        return None
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def jsonl(rows: list[dict]) -> bytes:
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode("utf-8")


def publish(commit: str) -> None:
    """Calcule les résultats du commit et les publie, avec les prédictions et le leaderboard."""
    built = eval_corpus.manifest()
    version = built["version"]
    steps = {split: run.load_steps(split) for split in corpus.SPLITS}
    computed, predictions = run.evaluate_all(
        latest(version), all_algorithms(), steps, commit, version
    )
    scores = json.dumps(computed, ensure_ascii=False, indent=1).encode("utf-8")
    files = {
        scores_path(version, commit): scores,
        scores_path(version, "main"): scores,
        f"leaderboard/{built['nom']}.jsonl": jsonl(run.leaderboard(computed, built["nom"])),
    }
    for (name, split), rows in predictions.items():
        current = computed["algorithms"][name]["fingerprint"]
        files[f"resultats/{version}/predictions/{name}/{current}/{split}.jsonl"] = jsonl(rows)
    send(files, f"results {built['nom']} at {commit[:7]}")
    rerun = sorted({name for name, _ in predictions})
    print(f"Results at {commit[:7]} published. Algorithms run: {rerun or 'none'}.")


def submit(algorithms: list[Algorithm], results: dict[str, dict[str, SubsetSummary]]) -> None:
    """Publie les scores dev des algorithmes comme soumissions non officielles au leaderboard.

    Un fichier par algorithme et par empreinte du code : republier le même code remplace sa ligne,
    et deux développeurs qui publient en même temps ne s'écrasent pas.
    """
    built = eval_corpus.manifest()
    # Du code modifié mais pas commité n'est pas celui du commit : on le signale.
    commit = git("rev-parse", "--short=7", "HEAD")
    if git("status", "--porcelain", "--untracked-files=no"):
        commit += "-dirty"
    files = {}
    for algorithm in algorithms:
        scores = {s: dataclasses.asdict(v) for s, v in results[algorithm.name].items()}
        entry = {"commit": commit, "scores": {"dev": scores}}
        [row] = run.leaderboard(
            {"corpus": built["version"], "algorithms": {algorithm.name: entry}}, built["nom"]
        )
        current = run.fingerprint(algorithm)
        row |= {
            "commit": commit,
            "branch": git("branch", "--show-current"),
            "date": date.today().isoformat(),
            "fingerprint": current[:12],
        }
        files[f"soumissions/{built['nom']}/{algorithm.name}/{current}.jsonl"] = jsonl([row])
    send(files, f"submission {', '.join(a.name for a in algorithms)} at {commit}")
    print(f"Dev scores of {', '.join(a.name for a in algorithms)} published on {REPO}.")


def send(files: dict[str, bytes], message: str) -> None:
    """Envoie les fichiers en un commit sur le jeu de données des résultats."""
    api = HfApi()
    # Le jeu de données se crée à la main, une fois, comme celui du corpus.
    if not api.repo_exists(REPO, repo_type="dataset"):
        raise SystemExit(f"{REPO} does not exist on Hugging Face: create it first.")
    api.create_commit(
        REPO,
        [CommitOperationAdd(path, content) for path, content in files.items()],
        commit_message=message,
        repo_type="dataset",
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="The results of main on Hugging Face.")
    parser.add_argument("command", choices=["publish"])
    parser.parse_args(argv)
    publish(git("rev-parse", "HEAD"))


if __name__ == "__main__":
    main()
