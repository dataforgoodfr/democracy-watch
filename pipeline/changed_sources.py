"""Lit des chemins modifiés (stdin), affiche les sources à rejouer."""

import sys

from run import SOURCES


def changed_sources(paths: list[str]) -> list[str]:
    selected: set[str] = set()
    for path in paths:
        if path == "pipeline/README.md" or path.startswith("pipeline/tests/"):
            continue
        # Fichier propre à un adaptateur ou à ses contrôles : cette source seulement.
        owners = {
            source
            for source, folder in SOURCES.items()
            if path.startswith(
                (f"pipeline/sql/30_adapters/{folder}/", f"pipeline/sql/40_checks/{folder}/")
            )
        }
        if owners:
            selected |= owners
        elif path.startswith("pipeline/") or path == ".github/workflows/ci-pipeline.yml":
            # Modèle, contrôles communs, session, publication… : toutes les sources.
            selected |= set(SOURCES)
    return sorted(selected)


if __name__ == "__main__":
    print(" ".join(changed_sources(sys.stdin.read().split())))
