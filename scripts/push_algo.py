"""Évalue un algorithme sur dev, puis committe et pousse son dossier : un essai = un commit.

    uv run python -m scripts.push_algo regex_v1 "gère les renvois au même alinéa"
    make push-algo algo=regex_v1 m="gère les renvois au même alinéa"

Seuls les fichiers déjà suivis par git (ou ajoutés avec `git add`) du dossier de l'algorithme sont
commités. Un score en baisse ne bloque rien : un essai raté se garde aussi. La PR, elle, s'ouvre à
la main, une fois.
"""

import argparse
import subprocess
from pathlib import Path

from projection.eval import run as evaluation

ALGORITHMS = "projection/algorithms"


def git(*args: str) -> str:
    """Sortie d'une commande git ; son message d'erreur arrête le script."""
    done = subprocess.run(["git", *args], capture_output=True, encoding="utf-8", check=False)
    if done.returncode:
        raise SystemExit(done.stderr.strip() or f"git {args[0]} failed.")
    return done.stdout


def files(*args: str) -> list[str]:
    """Chemins listés par une commande git appelée avec -z (accents et espaces compris)."""
    return [name for name in git(*args).split("\0") if name]


def check(algorithm: str, message: str) -> str:
    """Vérifie tout avant l'évaluation ; renvoie la branche."""
    if not message.strip():
        raise SystemExit("Say what this attempt changes: the message cannot be empty.")
    evaluation.select([algorithm])  # un nom inconnu arrête le script
    branch = git("branch", "--show-current").strip()
    if branch in ("", "main"):
        raise SystemExit("Switch to a branch first: git switch -c epic-3/my-algo")

    folder = f"{ALGORITHMS}/{algorithm}/"
    modified = files("diff", "HEAD", "--name-only", "--no-renames", "-z", "--", "projection")
    if others := [name for name in modified if not name.startswith(folder)]:
        # L'évaluation locale en tiendrait compte, pas celle de la CI
        raise SystemExit("Commit these files yourself first:\n  " + "\n  ".join(others))
    if untracked := files("ls-files", "--others", "--exclude-standard", "-z", "--", folder):
        print("Not included (use git add to include them):\n  " + "\n  ".join(untracked))
    if not modified:
        raise SystemExit(f"Nothing to commit in {folder}")
    return branch


def has_open_pr(branch: str) -> bool:
    command = ["gh", "pr", "list", "--head", branch, "--state", "open", "--json", "url"]
    try:
        done = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError:  # gh n'est pas installé
        return False
    return done.returncode == 0 and done.stdout.strip() not in ("", "[]")


def push_algo(algorithm: str, message: str) -> None:
    branch = check(algorithm, message)
    evaluation.main([algorithm])

    # Sortie visible : les hooks git peuvent être longs, et disent quoi corriger
    folder = f"{ALGORITHMS}/{algorithm}"
    commit = ["git", "commit", "-m", f"{algorithm} : {message.strip()}", "--", folder]
    if subprocess.run(commit, check=False).returncode:
        raise SystemExit("Commit failed: nothing was pushed.")
    if subprocess.run(["git", "push", "-u", "origin", "HEAD"], check=False).returncode:
        raise SystemExit("Committed, but the push failed: fix it, then run git push.")
    if not has_open_pr(branch):
        print("No open PR found for this branch: gh pr create --draft --fill")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Evaluate an algorithm, commit it and push it.")
    parser.add_argument("algorithm", help="algorithm name, e.g. regex_v1")
    parser.add_argument("message", help="what this attempt changes")
    args = parser.parse_args(argv)
    # Les chemins sont relatifs à la racine du repo
    if Path(git("rev-parse", "--show-toplevel").strip()).resolve() != Path.cwd().resolve():
        raise SystemExit("Run this command from the root of the repository.")
    push_algo(args.algorithm, args.message)


if __name__ == "__main__":
    main()
