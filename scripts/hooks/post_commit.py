"""Hook post-commit : reformate les fichiers du dernier commit, sans rien committer."""

import re
import shlex
import subprocess
from pathlib import Path

MESSAGE = "style: reformate les fichiers du dernier commit"
PRETTIER = Path("frontend/node_modules/.bin/prettier")


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=False)


def run(command: list[str], cwd: str = ".") -> None:
    """Corrige ce qui peut l'être ; le reste est signalé au push."""
    try:
        subprocess.run(command, cwd=cwd, capture_output=True, check=False)
    except OSError:
        print(f"{command[0]} introuvable : étape ignorée.")


def last_commit_files() -> list[str]:
    """Fichiers du dernier commit ; vide pour un merge ou pendant un rebase."""
    if git("rev-parse", "--verify", "-q", "HEAD^2").returncode == 0:
        return []
    for state in ("rebase-merge", "rebase-apply"):
        if Path(git("rev-parse", "--git-path", state).stdout.strip()).exists():
            return []
    names = git(
        "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "-z",
        "--diff-filter=ACMR", "HEAD",
    ).stdout.split("\0")  # fmt: skip
    return [n for n in names if n and Path(n).is_file() and not Path(n).is_symlink()]


def main() -> None:
    files = last_commit_files()
    python = [f for f in files if f.endswith(".py")]
    # Dossiers numérotés seulement, comme le lint : l'ancien SQL ne doit pas être réécrit.
    sql = [f for f in files if re.match(r"pipeline/sql/[0-9].*\.sql$", f)]
    front = [f for f in files if f.startswith("frontend/")]
    if python:
        run(["ruff", "check", "--fix", "--exit-zero", "--force-exclude", *python])
        run(["ruff", "format", "--force-exclude", *python])
    if sql:
        run(["sqruff", "fix", *sql])
    if front:
        if PRETTIER.exists():
            relative = [f.removeprefix("frontend/") for f in front]
            run([str(PRETTIER.resolve()), "--write", "--ignore-unknown", *relative], "frontend")
        else:
            print("frontend/node_modules absent : prettier ignoré (npm --prefix frontend ci).")

    formatted = python + sql + front
    if not formatted:
        return
    changed = git("diff", "--name-only", "-z", "--", *formatted).stdout.split("\0")
    changed = [name for name in changed if name]
    if changed:
        print("Formatage appliqué, non commité. Relire `git diff`, puis :")
        print(f"git commit -m {shlex.quote(MESSAGE)} -- {shlex.join(changed)}")


if __name__ == "__main__":
    main()
