import ast
from pathlib import Path

PACKAGE = "projection.algorithms.engine"
ROOT = Path(__file__).parent
ALLOWED = {
    "domain": set(),
    "writing": set(),
    "actions.words": {"domain", "writing"},
    "actions.lines": {"domain"},
    "actions": {"actions.words", "actions.lines"},
    "reading": {"domain", "actions"},
    "attribution": {"domain"},
    "usecases": {"domain", "actions", "reading", "attribution"},
}


def source(module: str) -> Path:
    path = ROOT / module.replace(".", "/")
    return path / "__init__.py" if path.is_dir() else path.with_suffix(".py")


def test_dependencies_point_to_the_core():
    for module, allowed in ALLOWED.items():
        tree = ast.parse(source(module).read_text(encoding="utf-8"))
        imported = {
            node.module.removeprefix(f"{PACKAGE}.")
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("projection")
        }
        assert imported <= allowed, f"{module} importe {imported - allowed}"


def test_every_module_is_checked():
    modules = {
        ".".join(path.relative_to(ROOT).with_suffix("").parts).removesuffix(".__init__")
        for path in ROOT.rglob("*.py")
        if not path.name.startswith("test_")
    }
    assert modules - {"__init__"} == set(ALLOWED)
