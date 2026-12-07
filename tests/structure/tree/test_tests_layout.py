# ====== Code Summary ======
# Structure guard: tests are found by their path. Every test file sits in a category folder (units,
# integration, structure, e2e, approval), mirrors an existing source path, and support/ holds no
# test.

# ====== Standard Library Imports ======
from pathlib import PurePosixPath

# ====== Third-Party Library Imports ======
from support.worlds import ROOT, TrackedFiles

CATEGORIES = {"units", "integration", "structure", "e2e", "approval"}


def _test_files() -> list[PurePosixPath]:
    return [
        PurePosixPath(p)
        for p in TrackedFiles.all()
        if PurePosixPath(p).name.startswith("test_") and p.endswith(".py")
    ]


def _source_root(test: PurePosixPath) -> tuple[PurePosixPath, PurePosixPath]:
    """The tests folder of `test` and the source folder its mirror starts from."""
    parts = test.parts
    index = parts.index("tests")
    tests_root = PurePosixPath(*parts[: index + 1])
    if index == 0:  # repository tests mirror the repository root (scripts/...)
        return tests_root, PurePosixPath(".")
    project = parts[0]
    packages = sorted((ROOT / project / "src").iterdir())
    return tests_root, PurePosixPath(project, "src", packages[0].name)


def test_every_test_is_in_a_category_folder():
    bad = [str(t) for t in _test_files() if not CATEGORIES.intersection(t.parts)]
    assert bad == [], f"move these into units/, integration/ or structure/: {bad}"


def test_support_holds_no_test():
    bad = [str(t) for t in _test_files() if "support" in t.parts]
    assert bad == [], f"support/ is shared code only: {bad}"


def test_tests_mirror_the_sources():
    missing: list[str] = []
    for test in _test_files():
        tests_root, source_root = _source_root(test)
        relative = test.relative_to(tests_root).parts
        category_index = next(i for i, part in enumerate(relative) if part in CATEGORIES)
        if relative[0] == "structure" or relative[0] == "e2e":
            continue
        mirrored = source_root.joinpath(*relative[:category_index])
        if not ((ROOT / mirrored).is_dir() or (ROOT / f"{mirrored}.py").is_file()):
            missing.append(f"{test} -> {mirrored}")
    assert missing == [], f"these tests mirror no source path: {missing}"
