# ====== Code Summary ======
# Guard: no GitHub expression (`${{ ... }}`) is written inside a `run:` script of a workflow; values
# reach the shell through `env:` and are used quoted, so a matrix entry or an event field is never
# shell text.

# ====== Standard Library Imports ======
import re

# ====== Local Project Imports ======
from support.worlds import TrackedFiles

_RUN = re.compile(r"^(\s*)(- )?run:(.*)$")


def _run_scripts(text: str) -> list[str]:
    """Every `run:` script of a workflow, inline or block."""
    scripts: list[str] = []
    lines = text.splitlines()
    for index, line in enumerate(lines):
        found = _RUN.match(line)
        if not found:
            continue
        indent = len(found.group(1)) + (2 if found.group(2) else 0)
        body = [found.group(3)]
        for following in lines[index + 1 :]:
            if following.strip() and len(following) - len(following.lstrip()) <= indent:
                break
            body.append(following)
        scripts.append("\n".join(body))
    return scripts


def test_the_reader_finds_inline_and_block_scripts():
    text = (
        "steps:\n  - run: echo ${{ x }}\n"
        "  - name: b\n    run: |\n      a\n      ${{ y }}\n    env: {}\n"
    )
    assert [s.strip() for s in _run_scripts(text)] == [
        "echo ${{ x }}",
        "|\n      a\n      ${{ y }}",
    ]


def test_no_expression_in_run_scripts():
    bad = []
    workflows = [p for p in TrackedFiles.matching(".yaml") if p.startswith(".github/workflows/")]
    assert workflows, "no workflow found"
    for path in workflows:
        for script in _run_scripts(TrackedFiles.read(path)):
            if "${{" in script:
                bad.append(f"{path}: {script.strip().splitlines()[0]}")
    assert bad == [], f"pass expressions through env:, not in run scripts: {bad}"
