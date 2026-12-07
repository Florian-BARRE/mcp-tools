# ====== Code Summary ======
# Structure guard: names say a role (no catch-all, no package named like a standard-library module),
# no source file over 400 lines, no environment file tracked. Targets good-faith slips; exceptions
# are named one by one below with their reason.

# ====== Standard Library Imports ======
import sys
from pathlib import PurePosixPath

# ====== Third-Party Library Imports ======
from support.worlds import TrackedFiles

MAX_LINES = 400
BANNED = {"misc", "helpers", "helper", "utils2", "common", "core", "stuff"}
# The root folder common/ is the repository-level slot of the shared brick; its
# package is mcp_server_base.
ALLOWED_PATHS = {"common"}


def _folders() -> set[str]:
    folders: set[str] = set()
    for path in TrackedFiles.all():
        parts = PurePosixPath(path).parts[:-1]
        folders.update("/".join(parts[: index + 1]) for index in range(len(parts)))
    return folders


def test_no_catch_all_names():
    bad = [
        folder
        for folder in sorted(_folders())
        if folder not in ALLOWED_PATHS and PurePosixPath(folder).name in BANNED
    ]
    bad += [path for path in TrackedFiles.matching(".py") if PurePosixPath(path).stem in BANNED]
    assert bad == [], f"name these after their role: {bad}"


def test_no_package_shadows_the_standard_library():
    packages = {str(PurePosixPath(path).parent) for path in TrackedFiles.matching("/__init__.py")}
    bad = [p for p in sorted(packages) if PurePosixPath(p).name in sys.stdlib_module_names]
    assert bad == [], f"rename these packages (they shadow a standard-library module): {bad}"


def test_no_source_file_over_the_limit():
    too_long = [
        path
        for path in TrackedFiles.matching(".py")
        if TrackedFiles.read(path).count("\n") > MAX_LINES
    ]
    assert too_long == [], (
        f"split these files by responsibility (over {MAX_LINES} lines): {too_long}"
    )


def test_no_environment_file_tracked():
    tracked = [p for p in TrackedFiles.all() if PurePosixPath(p).name == ".env"]
    assert tracked == [], "never commit a .env: keep .env.example with names only"
