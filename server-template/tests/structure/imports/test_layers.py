# ====== Code Summary ======
# Structure guard: the layers of server_template import each other only along the allowed edges
# below (parsed from the sources, never run): the entrypoint assembles everything, tools call libs,
# libs know neither the tools nor the configuration. Targets good-faith mistakes, not an import
# hidden in a string.

# ====== Standard Library Imports ======
import ast
from pathlib import Path

PACKAGE_NAME = "server_template"
PACKAGE = Path(__file__).resolve().parents[3] / "src" / PACKAGE_NAME

# Top-level part -> the parts it may import.
ALLOWED: dict[str, set[str]] = {
    "config": set(),
    "libs": set(),
    "tools": {"libs"},
    "entrypoint": {"config", "libs", "tools"},
}


def _part(path: Path) -> str:
    return path.relative_to(PACKAGE).parts[0].removesuffix(".py")


def _imported_parts(path: Path) -> set[str]:
    """The top-level parts of the package a module imports."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    depth = len(path.relative_to(PACKAGE).parts) - 1
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.level and node.level > depth:
                found.add(node.module.split(".")[0])
            elif node.module.startswith(f"{PACKAGE_NAME}."):
                found.add(node.module.split(".")[1])
    return found


def test_every_part_is_in_the_table():
    parts = {
        _part(p) for p in PACKAGE.iterdir() if p.name != "__init__.py" and p.name != "__pycache__"
    }
    assert parts == set(ALLOWED), "add the new part to ALLOWED with its edges"


def test_imports_follow_the_allowed_edges():
    broken = [
        f"{path.relative_to(PACKAGE)} imports {target}"
        for path in sorted(PACKAGE.rglob("*.py"))
        if path.name != "__init__.py" or len(path.relative_to(PACKAGE).parts) > 1
        for target in _imported_parts(path) - ALLOWED.get(_part(path), set()) - {_part(path)}
    ]
    assert broken == [], "imports outside ALLOWED: " + "; ".join(broken)
