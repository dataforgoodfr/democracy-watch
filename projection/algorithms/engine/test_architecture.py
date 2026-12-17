import ast
from pathlib import Path

PACKAGE = "projection.algorithms.engine"
# Ce que chaque module peut importer du moteur : les dépendances vont vers le cœur.
ALLOWED = {
    "domain": set(),
    "writing": set(),
    "actions": {"domain", "writing"},
    "reading": {"domain", "actions"},
    "attribution": {"domain"},
    "usecases": {"domain", "actions", "reading", "attribution"},
}


def test_dependencies_point_to_the_core():
    for module, allowed in ALLOWED.items():
        tree = ast.parse((Path(__file__).parent / f"{module}.py").read_text(encoding="utf-8"))
        imported = {
            node.module.removeprefix(f"{PACKAGE}.")
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("projection")
        }
        assert imported <= allowed, f"{module} importe {imported - allowed}"
