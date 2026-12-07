# ====== Code Summary ======
# Behaviour of ServerCli: the four commands, their exit codes, a refused configuration reported by
# name and never by value, and the startup check deciding whether to serve.

# ====== Standard Library Imports ======
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import CheckOutcome, ServerCli
from support.builders import TaskTree
from support.fakes import FakeProbe, FakeProgram, FakeRunner, LogCapture


def _cli(program: FakeProgram, runner=None, probe=None) -> ServerCli:
    return ServerCli(program, runner=runner or FakeRunner(), probe=probe or FakeProbe(True))


def test_serve_builds_the_app_and_serves_it():
    runner = FakeRunner()
    assert _cli(FakeProgram(), runner=runner).run(["serve"]) == 0
    ((app, host, port),) = runner.calls
    assert (host, port) == ("127.0.0.1", 18080) and callable(app)


def test_serve_goes_on_when_deferred_and_stops_when_failed():
    runner = FakeRunner()
    assert _cli(FakeProgram(outcome=CheckOutcome.DEFERRED), runner=runner).run(["serve"]) == 0
    assert len(runner.calls) == 1
    runner = FakeRunner()
    assert _cli(FakeProgram(outcome=CheckOutcome.FAILED), runner=runner).run(["serve"]) == 1
    assert runner.calls == []


def test_check():
    assert _cli(FakeProgram()).run(["check"]) == 0
    assert _cli(FakeProgram(outcome=CheckOutcome.FAILED)).run(["check"]) == 1


def test_refused_configuration_exits_1_and_names_the_problem():
    program = FakeProgram(config_problems=["X_PORT is missing"])
    runner = FakeRunner()
    with LogCapture() as logs:
        assert _cli(program, runner=runner).run(["serve"]) == 1
    assert "X_PORT is missing" in logs.text and runner.calls == []


def test_health_uses_the_probe():
    probe = FakeProbe(True)
    assert _cli(FakeProgram(), probe=probe).run(["health"]) == 0
    assert probe.calls == [("127.0.0.1", 18080)]
    assert _cli(FakeProgram(), probe=FakeProbe(False)).run(["health"]) == 1


def test_purge(tmp_path: Path):
    tree = TaskTree(tmp_path / "drop")
    tree.file("old/a", age_s=400 * 86_400, now=__import__("time").time())
    assert _cli(FakeProgram(roots=(tree.root,))).run(["purge", "--days", "30"]) == 0
    assert not (tree.root / "old").exists()
    assert _cli(FakeProgram(roots=(tmp_path / "unmarked",))).run(["purge", "--days", "30"]) == 1


@pytest.mark.parametrize(
    "argv", [[], ["unknown"], ["purge"], ["purge", "--days", "0"], ["purge", "--days", "x"]]
)
def test_usage_errors_exit_2(argv):
    with pytest.raises(SystemExit) as caught:
        _cli(FakeProgram()).run(argv)
    assert caught.value.code == 2


def test_version(capsys):
    with pytest.raises(SystemExit) as caught:
        _cli(FakeProgram()).run(["--version"])
    assert caught.value.code == 0
    assert capsys.readouterr().out.strip() == "fake-server 1.2.3"
