"""Évalue un algorithme sur dev, puis committe et pousse son dossier : un essai = un commit.

    uv run python -m scripts.push_algo regex_v1 "gère les renvois au même alinéa"
    make push-algo algo=regex_v1 m="gère les renvois au même alinéa"

Seuls les fichiers déjà suivis par git (ou ajoutés avec `git add`) du dossier de l'algorithme sont
commités. Un score en baisse ne bloque rien : un essai raté se garde aussi. La PR, elle, s'ouvre à
la main, une fois.

Le score est noté à la fin du message de commit (« Score-dev: … »). La commande le relit dans git
pour afficher toutes les versions de l'algorithme sur la branche.
"""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from projection.eval import run as evaluation

ALGORITHMS = "projection/algorithms"
TRAILER = "Score-dev"
SCORES = ("identical", "presence", "words_f1")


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


def evaluate(algorithm: str) -> str:
    """Affiche l'évaluation ; renvoie le score à noter, sur les articles que la cible modifie."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "scores.jsonl"
        evaluation.main([algorithm, "--jsonl", str(path)])
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    row = next(row for row in rows if row["subset"] == "changed")
    values = [f"{key}={row[key]:.4f}" for key in SCORES]
    return " ".join([f"corpus={row['version']}", *values])


def print_versions(algorithm: str) -> None:
    """Les commits de la branche qui touchent l'algorithme, du plus ancien au plus récent."""
    fields = f"%h%x1f%s%x1f%(trailers:key={TRAILER},valueonly,separator=%x20)"
    folder = f"{ALGORITHMS}/{algorithm}"
    log = git("log", "--reverse", f"--format={fields}", "origin/main..HEAD", "--", folder)
    print(f"\nVersions of {algorithm} on this branch (dev, articles with changes)")
    print(f"  {'commit':<12}" + "".join(f"{key:>11}" for key in SCORES) + "  message")
    previous: dict[str, str] = {}
    change = ""
    for line in log.splitlines():
        commit, subject, trailer = line.split("\x1f")
        score = dict(pair.split("=", 1) for pair in trailer.split() if "=" in pair)
        cells = "".join(f"{score.get(key, '-'):>11}" for key in SCORES)
        print(f"  {commit:<12}{cells}  {subject.removeprefix(f'{algorithm} : ')}")
        change = ""
        if score and previous.get("corpus") == score["corpus"]:  # sinon, pas comparable
            gaps = [float(score[key]) - float(previous[key]) for key in SCORES]
            change = "".join(f"{gap:>+11.4f}" for gap in gaps)
        previous = score or previous
    if change:
        print(f"  {'vs previous':<12}{change}")


def push_algo(algorithm: str, message: str) -> None:
    branch = check(algorithm, message)
    score = evaluate(algorithm)

    # Sortie visible : les hooks git peuvent être longs, et disent quoi corriger
    folder = f"{ALGORITHMS}/{algorithm}"
    subject = f"{algorithm} : {message.strip()}"
    commit = ["git", "commit", "-m", subject, "-m", f"{TRAILER}: {score}", "--", folder]
    if subprocess.run(commit, check=False).returncode:
        raise SystemExit("Commit failed: nothing was pushed.")
    pushed = subprocess.run(["git", "push", "-u", "origin", "HEAD"], check=False)
    print_versions(algorithm)
    if pushed.returncode:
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
