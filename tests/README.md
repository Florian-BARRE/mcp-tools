# Repository tests

Run from the root: `uv run --no-project --with pytest==9.2.0 pytest tests -q` (what CI's `repository` job
runs). Each project has its own tests in `<project>/tests/`, run by `scripts/check_project.py`.

- `scripts/` mirrors `scripts/`: behaviour of the repository scripts (`units/`).
- `structure/` holds the repository guards, by technique: `tree/` (names, sizes, required files, the test
  mirror) and `content/` (headers, configuration reads, facades, pinned CI and images). They read the
  tracked files (`git ls-files`), so a new file is checked once it is added to git.
- `support/` holds shared test code only, never a `test_*.py`.
