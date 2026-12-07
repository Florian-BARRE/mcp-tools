# ====== Code Summary ======
# Structure guard: the sub-packages of mcp_server_base import each other only along the allowed
# edges below (parsed from the sources, never run). Targets good-faith mistakes: an import going up
# a layer or sideways; it does not try to catch an import hidden in a string.

# ====== Standard Library Imports ======
import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[3] / "src" / "mcp_server_base"

# Sub-package -> the sub-packages it may import. Lower layers first.
ALLOWED: dict[str, set[str]] = {
    "refusal": set(),
    "settings": set(),
    "observability": set(),
    "task_area": {"refusal"},
    "purge": {"task_area", "refusal"},
    "http_app": {"refusal", "settings"},
    "cli": {"http_app", "observability", "purge", "settings"},
}


def _imported_subpackages(path: Path) -> set[str]:
    """The sibling sub-packages a module of PACKAGE imports."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level >= 2 and module:
                found.add(module.split(".")[0])
            elif module.startswith("mcp_server_base."):
                found.add(module.split(".")[1])
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("mcp_server_base."):
                    found.add(alias.name.split(".")[1])
    return found


def test_every_subpackage_is_in_the_table():
    subpackages = {p.name for p in PACKAGE.iterdir() if (p / "__init__.py").is_file()}
    assert subpackages == set(ALLOWED), "add the new sub-package to ALLOWED with its edges"


def test_imports_follow_the_allowed_edges():
    broken: list[str] = []
    for subpackage, allowed in ALLOWED.items():
        for path in sorted((PACKAGE / subpackage).rglob("*.py")):
            for target in _imported_subpackages(path) - allowed - {subpackage}:
                broken.append(f"{path.relative_to(PACKAGE)} imports {target}")
    assert broken == [], "imports outside ALLOWED (move the code down): " + "; ".join(broken)
