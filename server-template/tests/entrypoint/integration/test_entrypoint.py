# ====== Code Summary ======
# The command line of server-template end to end in-process: check and purge on a real environment,
# a refused configuration, --version.

# ====== Standard Library Imports ======
import os
import time
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import ServerCli
from server_template.entrypoint import ServerTemplateProgram, main
from support.builders import RawSettings


def test_check_passes_on_a_valid_environment(tmp_path: Path):
    assert ServerCli(ServerTemplateProgram(RawSettings(tmp_path).build())).run(["check"]) == 0


def test_check_refuses_a_broken_environment(tmp_path: Path):
    raw = RawSettings(tmp_path).build(PORT="")
    assert ServerCli(ServerTemplateProgram(raw)).run(["check"]) == 1


def test_purge_cleans_both_roots(tmp_path: Path):
    raw = RawSettings(tmp_path)
    old = time.time() - 40 * 86_400
    for root in (raw.drop_root, raw.outbox_root):
        (root / "stale_task").mkdir()
        (root / "stale_task" / "a.txt").write_text("x", encoding="utf-8")
        os.utime(root / "stale_task" / "a.txt", (old, old))
        os.utime(root / "stale_task", (old, old))
    assert ServerCli(ServerTemplateProgram(raw.build())).run(["purge", "--days", "30"]) == 0
    assert not (raw.drop_root / "stale_task").exists()
    assert not (raw.outbox_root / "stale_task").exists()


def test_version(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["--version"])
    assert caught.value.code == 0
    assert capsys.readouterr().out.startswith("server-template 0.1.0")
