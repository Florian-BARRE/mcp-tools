# ====== Code Summary ======
# Behaviour of SettingsChecker: every problem collected at once, by name and fixed reason, never a
# value; secrets given directly or as a file; numbers, ports, hosts and folders checked.

# ====== Standard Library Imports ======
import os
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import ConfigError, SettingsChecker

SECRET = "s3cr3t-value-never-shown"


def _problems(raw: dict, read) -> list[str]:
    checker = SettingsChecker(raw)
    read(checker)
    with pytest.raises(ConfigError) as caught:
        checker.raise_if_problems()
    return caught.value.problems


def test_no_problem_raises_nothing():
    checker = SettingsChecker({"A": "x"})
    assert checker.text("A") == "x"
    checker.raise_if_problems()


def test_every_problem_is_reported_at_once():
    def read(checker):
        checker.text("A")
        checker.positive_int("B")
        checker.secret("C_TOKEN")

    problems = _problems({}, read)
    assert problems == ["A is missing", "B is missing", "C_TOKEN is missing (or C_TOKEN_FILE)"]


@pytest.mark.parametrize("raw", ["abc", "0", "-3", "1.5", "²", "9" * 5000, " 12a"])
def test_positive_int_refuses_without_quoting(raw):
    problems = _problems({"N": raw}, lambda c: c.positive_int("N"))
    assert problems == ["N must be a positive whole number"]
    assert raw.strip() not in " ".join(problems) or raw.strip() == "N"


def test_positive_int_default_and_value():
    checker = SettingsChecker({"N": " 42 "})
    assert checker.positive_int("N") == 42
    assert checker.positive_int("M", 7) == 7


def test_port_bounds():
    assert _problems({"P": "70000"}, lambda c: c.port("P")) == ["P must be a port, at most 65535"]
    assert SettingsChecker({"P": "8080"}).port("P") == 8080


def test_secret_direct_and_from_file(tmp_path: Path):
    secret_file = tmp_path / "token"
    secret_file.write_text(f"{SECRET}\n", encoding="utf-8")
    assert SettingsChecker({"K_TOKEN": SECRET}).secret("K_TOKEN") == SECRET
    assert SettingsChecker({"K_TOKEN_FILE": str(secret_file)}).secret("K_TOKEN") == SECRET


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (None, "K_TOKEN_FILE is not a readable file"),
        (b"", "K_TOKEN_FILE is an empty file"),
        (b"\xff\xfe", "K_TOKEN_FILE is not UTF-8 text"),
        (b"x" * 5000, "K_TOKEN_FILE is larger than 4096 bytes"),
    ],
)
def test_secret_file_problems_never_show_path_or_content(tmp_path: Path, content, reason):
    secret_file = tmp_path / "secret-path-marker"
    if content is not None:
        secret_file.write_bytes(content)
    problems = _problems({"K_TOKEN_FILE": str(secret_file)}, lambda c: c.secret("K_TOKEN"))
    assert problems == [reason]
    assert "secret-path-marker" not in problems[0]


def test_secret_given_twice_is_refused(tmp_path: Path):
    problems = _problems({"K_TOKEN": SECRET, "K_TOKEN_FILE": "/x"}, lambda c: c.secret("K_TOKEN"))
    assert problems == ["K_TOKEN and K_TOKEN_FILE are both set: keep one"]
    assert SECRET not in problems[0]


def test_optional_secret_may_be_missing():
    checker = SettingsChecker({})
    assert checker.secret("K_TOKEN", required=False) == ""
    checker.raise_if_problems()


def test_hosts():
    checker = SettingsChecker({"H": "a.local, 10.0.0.1 ,[::1]", "L": "0.0.0.0"})
    assert checker.host_list("H", ("x",)) == ("a.local", "10.0.0.1", "[::1]")
    assert checker.host_list("MISSING", ("x",)) == ("x",)
    assert checker.host("L", "127.0.0.1") == "0.0.0.0"
    assert _problems({"H": "a b"}, lambda c: c.host_list("H", ())) == [
        "H must be host names or addresses separated by commas"
    ]
    assert _problems({"L": "a/b"}, lambda c: c.host("L", "x")) == [
        "L must be a host name or an address"
    ]


def test_folders(tmp_path: Path):
    readonly = tmp_path / "ro"
    readonly.mkdir()
    readonly.chmod(0o555)
    try:
        checker = SettingsChecker({"W": str(tmp_path), "R": str(readonly)})
        assert checker.writable_dir("W") == tmp_path
        assert checker.readable_dir("R") == readonly
        checker.raise_if_problems()
        if os.geteuid() != 0:
            assert _problems({"W": str(readonly)}, lambda c: c.writable_dir("W")) == [
                "W is not a writable folder"
            ]
        assert _problems({"R": str(tmp_path / "none")}, lambda c: c.readable_dir("R")) == [
            "R is not a readable folder"
        ]
    finally:
        readonly.chmod(0o755)
