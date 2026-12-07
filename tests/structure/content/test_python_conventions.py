# ====== Code Summary ======
# Structure guard on the text of the Python files: the Code Summary header, real facades (re-exports
# and __all__ only), no print, the environment read only by entry points, and unit tests that spawn
# no process and never sleep. Targets good-faith omissions, not code written to hide from the scan.

# ====== Standard Library Imports ======
import ast
import re
from pathlib import PurePosixPath

# ====== Third-Party Library Imports ======
from support.worlds import TrackedFiles

HEADER = "# ====== Code Summary ======"
PYTHON_FILES = TrackedFiles.matching(".py")
ENV_READ = re.compile(r"\bos\.environ\b|\bgetenv\(")
# Who may read the environment: the servers' RUNTIME_CONFIG and the scripts' entry points.
ENV_READERS = re.compile(r"^[^/]+/src/[^/]+/config/runtime/[^/]+\.py$|^scripts/[^/]+\.py$")
# Code that ships or runs (tests may print nothing either, but a failing assert shows enough).
SOURCES = [p for p in PYTHON_FILES if "/src/" in p or p.startswith("scripts/")]


def _starts_with_header(text: str) -> bool:
    """Whether the module starts with the header (after a shebang line, if any)."""
    if text.startswith("#!"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
    return text.startswith(HEADER)


def test_every_module_has_its_header():
    bad = [
        p
        for p in PYTHON_FILES
        if not p.endswith("__init__.py") and not _starts_with_header(TrackedFiles.read(p))
    ]
    assert bad == [], f"start these with '{HEADER}' and one or two lines: {bad}"


def test_facades_only_re_export():
    bad: list[str] = []
    for path in TrackedFiles.matching("__init__.py"):
        tree = ast.parse(TrackedFiles.read(path))
        if not tree.body:
            continue
        names = {
            t.id
            for node in tree.body
            if isinstance(node, ast.Assign)
            for t in node.targets
            if isinstance(t, ast.Name)
        }
        only_imports = all(
            isinstance(n, (ast.ImportFrom, ast.Import, ast.Assign)) for n in tree.body
        )
        if not only_imports or "__all__" not in names:
            bad.append(path)
    assert bad == [], f"a facade holds imports and __all__ only: {bad}"


def test_no_print_in_sources():
    bad = [p for p in SOURCES if re.search(r"(?<![\w.])print\(", TrackedFiles.read(p))]
    assert bad == [], f"log through loggerplusplus (or the scripts' Narrator), never print: {bad}"


def test_environment_read_only_by_entry_points():
    bad = [p for p in SOURCES if ENV_READ.search(TrackedFiles.read(p)) and not ENV_READERS.match(p)]
    assert bad == [], (
        f"read the environment in RUNTIME_CONFIG or a script's main, then inject: {bad}"
    )


def test_unit_tests_spawn_nothing_and_never_sleep():
    units = [p for p in PYTHON_FILES if "units" in PurePosixPath(p).parts]
    pattern = re.compile(
        r"^\s*(import subprocess|from subprocess)|\btime\.sleep\(|\bos\.system\(", re.M
    )
    bad = [p for p in units if pattern.search(TrackedFiles.read(p))]
    assert bad == [], (
        f"a unit test spawns no process and never sleeps (move it to integration/): {bad}"
    )
