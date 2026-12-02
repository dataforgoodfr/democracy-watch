"""Le corpus sur Hugging Face : télécharger la version du manifeste, ou en publier une nouvelle.

    uv run python -m scripts.eval_corpus download   # la version que pointe le manifeste
    uv run python -m scripts.eval_corpus update     # reconstruit, publie, ouvre la PR du manifeste

Le corpus n'est pas dans git, et le reconstruire depuis l'API Tricoteuses ne redonne pas le même :
il est donc publié en entier. Une version = un commit du jeu de données, étiqueté par l'empreinte
SHA-256 de son manifeste. Le manifeste, lui, est dans git et choisit la version : `update` ouvre
une PR avec le nouveau manifeste, et la CI évalue sur la nouvelle version une fois mergée.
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

REPO = "DataForGood/democracy-watch-eval"
# Noms sur Hugging Face, indépendants du périmètre du corpus.
CORPUS_FILE, MANIFEST_FILE = "corpus.jsonl", "manifest.json"


def tag(sha: str) -> str:
    """Étiquette d'une version. Le préfixe évite qu'Hugging Face prenne l'empreinte pour un
    identifiant de commit, qu'il refuse alors comme mal formé."""
    return f"sha256-{sha}"


def manifest_sha() -> str:
    return json.loads(Path(corpus.MANIFEST).read_text(encoding="utf-8"))["sha256"]


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download() -> None:
    """Télécharge la version du manifeste et vérifie son empreinte."""
    sha = manifest_sha()
    try:
        path = Path(hf_hub_download(REPO, CORPUS_FILE, repo_type="dataset", revision=tag(sha)))
    except RevisionNotFoundError:
        raise SystemExit(f"Corpus {sha[:8]} is not published on Hugging Face ({REPO}).") from None
    if file_sha(path) != sha:
        raise SystemExit(f"The downloaded corpus does not match the manifest ({sha}).")
    Path(corpus.CORPUS).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, corpus.CORPUS)
    print(f"Corpus {sha} downloaded to {corpus.CORPUS}")


def publish() -> None:
    """Publie le corpus construit et son manifeste, en un commit étiqueté."""
    sha = manifest_sha()
    if file_sha(Path(corpus.CORPUS)) != sha:
        raise SystemExit("The built corpus does not match the manifest: rebuild it first.")
    api = HfApi()
    # Le jeu de données se crée à la main, une fois : la commande ne crée rien d'autre qu'un commit.
    if not api.repo_exists(REPO, repo_type="dataset"):
        raise SystemExit(f"{REPO} does not exist on Hugging Face: create it first.")
    # La fiche (README.md) se modifie sur Hugging Face directement : un commit la laisse en place.
    files = {CORPUS_FILE: corpus.CORPUS, MANIFEST_FILE: corpus.MANIFEST}
    commit = api.create_commit(
        REPO,
        [CommitOperationAdd(name, str(path)) for name, path in files.items()],
        commit_message=f"corpus {sha}",
        repo_type="dataset",
    )
    api.create_tag(REPO, tag=tag(sha), revision=commit.oid, repo_type="dataset")
    print(f"Corpus {sha} published on Hugging Face.")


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
    manifest = json.loads(Path(corpus.MANIFEST).read_text(encoding="utf-8"))
    short = manifest["sha256"][:8]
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
    counts = "\n".join(f"- {k}: {v}" for k, v in manifest["par_etape_et_split"].items())
    body = (
        f"New evaluation corpus `{manifest['sha256']}`, built on {manifest['date']} and published "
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
    {"download": download, "update": update, "publish": publish}[parser.parse_args(argv).command]()


if __name__ == "__main__":
    main()
