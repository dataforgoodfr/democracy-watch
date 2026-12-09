"""Le corpus sur Hugging Face : télécharger la version du manifeste, ou en publier une nouvelle.

    uv run python -m scripts.eval_corpus download   # dev, dans la version que pointe le manifeste
    uv run python -m scripts.eval_corpus download --split test   # test (la CI seulement)
    uv run python -m scripts.eval_corpus update     # reconstruit, publie, ouvre la PR du manifeste

Le corpus n'est pas dans git, et le reconstruire depuis l'API Tricoteuses ne redonne pas le même :
il est donc publié en entier : un dossier par corpus (son nom dans le manifeste), un fichier par
split. Une version = un commit du jeu de données, étiqueté par le nom du corpus, sa date et le
début de sa version (une empreinte des deux fichiers). Le manifeste, lui, est dans git et choisit
la version : `update` ouvre une PR avec le nouveau manifeste, et la CI évalue sur la nouvelle
version une fois mergée.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download
from huggingface_hub.errors import RevisionNotFoundError

from projection.eval import corpus

REPO = "DataForGood/democracy-watch-projection-eval-corpus"
MANIFEST_FILE = "manifest.json"


def tag(built: dict) -> str:
    """Étiquette lisible d'une version : « an_premiere_lecture-2026-12-01-4ded04fc ».

    Le début de la version la rend unique même pour deux constructions le même jour.
    """
    return f"{built['nom']}-{built['date']}-{built['version'][:8]}"


def manifest() -> dict:
    return json.loads(Path(corpus.MANIFEST).read_text(encoding="utf-8"))


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download(split: str = "dev") -> None:
    """Télécharge un split de la version du manifeste et vérifie son empreinte."""
    built = manifest()
    version, sha = built["version"], built["sha256"][split]
    target = Path(corpus.CORPORA[split])
    remote = f"{built['nom']}/{target.name}"
    try:
        path = Path(hf_hub_download(REPO, remote, repo_type="dataset", revision=tag(built)))
    except RevisionNotFoundError:
        raise SystemExit(
            f"Corpus {tag(built)} is not published on Hugging Face ({REPO})."
        ) from None
    if file_sha(path) != sha:
        raise SystemExit(f"The downloaded {split} corpus does not match the manifest ({sha}).")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, target)
    print(f"Corpus {version[:8]}, split {split}, downloaded to {target}")


def publish() -> None:
    """Publie les fichiers construits et leur manifeste, en un commit étiqueté."""
    built = manifest()
    version, shas = built["version"], built["sha256"]
    if any(file_sha(Path(corpus.CORPORA[split])) != sha for split, sha in shas.items()):
        raise SystemExit("The built corpus does not match the manifest: rebuild it first.")
    api = HfApi()
    # Le jeu de données se crée à la main, une fois : la commande ne crée rien d'autre qu'un commit.
    if not api.repo_exists(REPO, repo_type="dataset"):
        raise SystemExit(f"{REPO} does not exist on Hugging Face: create it first.")
    # La fiche (README.md) se modifie sur Hugging Face directement : un commit la laisse en place.
    files = {Path(path).name: path for path in corpus.CORPORA.values()}
    files[MANIFEST_FILE] = corpus.MANIFEST
    commit = api.create_commit(
        REPO,
        [CommitOperationAdd(f"{built['nom']}/{name}", str(path)) for name, path in files.items()],
        commit_message=f"corpus {tag(built)} (version {version})",
        repo_type="dataset",
    )
    api.create_tag(REPO, tag=tag(built), revision=commit.oid, repo_type="dataset")
    print(f"Corpus {tag(built)} published on Hugging Face.")


def run(*command: str) -> str:
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()


def check_prerequisites() -> None:
    """Tout ce dont update a besoin, vérifié avant la reconstruction (longue) du corpus."""
    if run("git", "branch", "--show-current") != "main" or run("git", "status", "--porcelain"):
        raise SystemExit("Run update from main, with no local changes: it opens a PR.")
    try:
        run("gh", "auth", "status")
    except OSError, subprocess.CalledProcessError:
        raise SystemExit("gh is missing or not logged in: run `gh auth login`.") from None
    api = HfApi()
    try:
        orgs = {org["name"]: org.get("roleInOrg") for org in api.whoami().get("orgs", [])}
    except Exception:
        raise SystemExit("Not logged in to Hugging Face: run `uv run hf auth login`.") from None
    org = REPO.split("/")[0]
    if orgs.get(org) not in ("write", "admin"):
        raise SystemExit(f"Your Hugging Face account cannot write to {org}.")
    if not api.repo_exists(REPO, repo_type="dataset"):
        raise SystemExit(f"{REPO} does not exist on Hugging Face.")
    run("git", "pull", "--ff-only")


def open_pr() -> None:
    """Committe le nouveau manifeste sur sa branche, la pousse et ouvre la PR."""
    built = manifest()
    short = built["version"][:8]
    branch = f"epic-3/corpus-{short}"
    run("git", "switch", "-c", branch)
    run(
        "git",
        "commit",
        "-m",
        f"update the evaluation corpus to {short}",
        "--",
        str(corpus.MANIFEST),
    )
    run("git", "push", "-u", "origin", branch)
    counts = "\n".join(f"- {k}: {v}" for k, v in built["par_etape_et_split"].items())
    body = (
        f"New evaluation corpus `{built['version']}`, built on {built['date']} and published "
        f"on Hugging Face ({REPO}). Scores are not comparable with the previous version.\n\n"
        f"Steps per stage and split:\n{counts}"
    )
    title = f"Update the evaluation corpus to {short}"
    print(run("gh", "pr", "create", "--base", "main", "--title", title, "--body", body))


def update() -> None:
    """Reconstruit le corpus sans cache, depuis l'API, le publie et ouvre la PR du manifeste."""
    check_prerequisites()
    shutil.rmtree(corpus.DATA, ignore_errors=True)
    corpus.main()
    publish()
    open_pr()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="The evaluation corpus on Hugging Face.")
    parser.add_argument("command", choices=["download", "update", "publish"])
    parser.add_argument("--split", choices=corpus.SPLITS, default="dev", help="for download")
    args = parser.parse_args(argv)
    if args.command == "download":
        download(args.split)
    else:
        {"update": update, "publish": publish}[args.command]()


if __name__ == "__main__":
    main()
