# ====== Code Summary ======
# Structure guard: the package can never send, delete, expunge, flag or mark a message, nor delete
# a folder. Parsed from the sources, never run: no SMTP import; no call to imap-tools' destructive
# helpers (delete, flag, expunge, its own move with a COPY + EXPUNGE fallback, folder.delete) on
# an imap-tools box (any attribute chain through a name ending in « box »: `self._box`, `box`,
# `self._box.folder`); our own contract's `session.move` is not a box; no
# IMAP STORE, EXPUNGE, DELETE or COPY command written as a string, except in ImapCopyExpunge,
# the one unit that moves a message on a server without MOVE (UID COPY, then UID STORE and UID
# EXPUNGE of the moved uids only). Targets good-faith mistakes; the protocol tests
# (FakeImapServer) prove what is actually sent.

# ====== Standard Library Imports ======
import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[3] / "src" / "imap_mail"
FORBIDDEN_MODULES = {"smtplib", "aiosmtplib"}
FORBIDDEN_METHODS = {"delete", "flag", "expunge", "move", "copy", "store"}
# The one unit allowed to write them: the move of a server without MOVE (OVH), proved by tests.
COPY_EXPUNGE_UNIT = "libs/mailbox_access/imap_copy_expunge.py"
FORBIDDEN_COMMANDS = {"STORE", "EXPUNGE", "DELETE", "COPY", "UID STORE", "UID EXPUNGE"}


def _sources() -> list[tuple[Path, ast.Module]]:
    return [
        (path, ast.parse(path.read_text(encoding="utf-8")))
        for path in sorted(PACKAGE.rglob("*.py"))
    ]


def test_no_smtp_import():
    found = []
    for path, tree in _sources():
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module]
            found += [
                f"{path.relative_to(PACKAGE)}: {name}"
                for name in names
                if name.split(".")[0] in FORBIDDEN_MODULES
            ]
    assert found == []


def _chain(node: ast.expr) -> list[str]:
    """The names of an attribute chain: self._box.folder -> ['self', '_box', 'folder']."""
    names: list[str] = []
    while isinstance(node, ast.Attribute):
        names.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        names.append(node.id)
    return names[::-1]


def test_no_destructive_imap_helper_is_called():
    found = []
    for path, tree in _sources():
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in FORBIDDEN_METHODS
                and any(name.lower().endswith("box") for name in _chain(node.func.value))
            ):
                found.append(f"{path.relative_to(PACKAGE)}:{node.lineno} .{node.func.attr}(")
    assert found == []


def test_no_destructive_imap_command_is_written():
    found = []
    for path, tree in _sources():
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if node.value.strip().upper() in FORBIDDEN_COMMANDS and (
                    path.relative_to(PACKAGE).as_posix() != COPY_EXPUNGE_UNIT
                ):
                    found.append(f"{path.relative_to(PACKAGE)}:{node.lineno}")
    assert found == []


def test_the_guard_sees_a_call_on_a_box():
    tree = ast.parse(
        "self._box.folder.delete('x')\nself._box.flag(['1'], 'x', True)\nsession.move()"
    )
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    flagged = [
        call.func.attr
        for call in calls
        if isinstance(call.func, ast.Attribute)
        and call.func.attr in FORBIDDEN_METHODS
        and any(name.lower().endswith("box") for name in _chain(call.func.value))
    ]
    assert sorted(flagged) == ["delete", "flag"]
