"""The UEX app token in a released exe (packaging/uextoken.py): written for the build, checked
in the finished exe, and never printed. The tokens here are made up."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
_spec = importlib.util.spec_from_file_location("uextoken", ROOT / "packaging" / "uextoken.py")
uextoken = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(uextoken)

MADE_UP = "made-up-token-for-tests"
EXE = Path("starglance.exe")


@pytest.fixture(autouse=True)
def _no_token(monkeypatch):
    monkeypatch.delenv("UEX_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)  # CI sets it
    monkeypatch.delenv("DRY_RUN", raising=False)


def test_the_token_is_written_as_one_plain_line_and_never_said(tmp_path, monkeypatch, capsys):
    file = tmp_path / "build" / "uex-token"
    monkeypatch.setenv("UEX_TOKEN", MADE_UP + "\r\n")
    assert uextoken.main(["write", str(file)]) == 0
    assert file.read_bytes() == MADE_UP.encode()
    out = capsys.readouterr()
    assert MADE_UP not in out.out + out.err


def test_no_token_is_a_warning_and_no_file(tmp_path, monkeypatch, capsys):
    file, summary = tmp_path / "uex-token", tmp_path / "summary.md"
    file.write_text("left by an earlier build")
    monkeypatch.setenv("UEX_TOKEN", "")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert uextoken.main(["write", str(file)]) == 0
    assert not file.exists()
    assert "::warning::" in capsys.readouterr().out
    assert "without a token" in summary.read_text(encoding="utf-8")


@pytest.mark.parametrize("given", [None, "", " \n"])
@pytest.mark.parametrize("code", ['FILE = "uex-token"', 'headers = {"X-Client-Version": "1"}'])
def test_an_app_that_sends_the_token_isnt_released_without_it(tmp_path, monkeypatch, given, code):
    agent, file = tmp_path / "starglance", tmp_path / "uex-token"
    (agent / "part").mkdir(parents=True)
    (agent / "__init__.py").write_text("", encoding="utf-8")
    monkeypatch.setenv("GITHUB_REPOSITORY", uextoken.OURS)
    if given is not None:
        monkeypatch.setenv("UEX_TOKEN", given)
    assert uextoken.write(file, agent=agent) is False  # nothing reads it yet: a warning
    (agent / "part" / "reader.py").write_text(code, encoding="utf-8")
    for dry_run in ("", "false"):  # a pushed tag has no inputs; a run by hand says false
        monkeypatch.setenv("DRY_RUN", dry_run)
        with pytest.raises(SystemExit) as stop:
            uextoken.write(file, agent=agent)
        assert "::error::No UEX_TOKEN" in str(stop.value) and not file.exists()
    monkeypatch.setenv("DRY_RUN", "true")  # a test build goes on without
    assert uextoken.write(file, agent=agent) is False
    monkeypatch.setenv("DRY_RUN", "false")
    monkeypatch.setenv("GITHUB_REPOSITORY", "someone/starglance")  # a fork can't have it
    assert uextoken.write(file, agent=agent) is False
    monkeypatch.setenv("GITHUB_REPOSITORY", uextoken.OURS)
    monkeypatch.setenv("UEX_TOKEN", MADE_UP)
    assert uextoken.write(file, agent=agent) is True


@pytest.mark.parametrize("bad", ["made-up one", "made-up\nof-two-lines", "made-up-tokén", "short"])
def test_what_isnt_one_plain_line_stops_the_build_and_isnt_said(tmp_path, monkeypatch, bad):
    file = tmp_path / "uex-token"
    monkeypatch.setenv("UEX_TOKEN", bad)
    with pytest.raises(SystemExit) as stop:
        uextoken.main(["write", str(file)])
    assert "::error::" in str(stop.value) and bad not in str(stop.value)
    assert not file.exists()


@pytest.mark.parametrize(
    ("given", "inside", "good"),
    [
        (MADE_UP, {uextoken.NAME: MADE_UP.encode()}, True),
        ("", {}, True),  # a fork, or no secret
        (MADE_UP, {}, False),
        (MADE_UP, {uextoken.NAME: b"another-made-up-one"}, False),
        (MADE_UP, {"uex-token": MADE_UP.encode()}, False),  # where the agent doesn't look
        ("", {uextoken.NAME: MADE_UP.encode()}, False),
    ],
)
def test_the_finished_exe_holds_what_it_was_given(monkeypatch, capsys, given, inside, good):
    monkeypatch.setenv("UEX_TOKEN", given)
    assert uextoken.check(EXE, held=lambda _: inside) is good
    out = capsys.readouterr().out
    assert f"holds a UEX token: {'yes' if inside else 'no'}" in out
    assert ("::error::" in out) is not good
    assert MADE_UP not in out and "another-made-up-one" not in out


def test_the_spec_packs_it_only_when_told_and_only_in_the_exe():
    spec = (ROOT / "packaging" / "starglance.spec").read_text(encoding="utf-8")
    staging, building = spec.split("\nif STAGE:\n", 1)[1].split("\nelse:\n", 1)
    assert "UEX_TOKEN" not in staging
    assert "if UEX_TOKEN and Path(UEX_TOKEN).is_file():" in building
    assert "uextoken.NAME" in building


def test_a_token_file_is_never_committed():
    assert "uex-token" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_the_agent_reads_it():
    """So a release without the token stops, rather than only warns (decisions 287.7, 350.1)."""
    assert uextoken.reads()
    from starglance import publiclists

    assert uextoken.AGENT / uextoken.NAME.rsplit("/", 1)[1] == publiclists.KEY_FILE
    assert not publiclists.KEY_FILE.exists(), "never in the source"


@pytest.mark.parametrize("size", [7, 8, 1024, 1025])
def test_what_the_build_writes_is_what_the_agent_reads(tmp_path, monkeypatch, size):
    """Both sides mean the same by one plain line: a length one took and the other didn't
    would be a release that sends no token and says nothing."""
    from starglance import publiclists

    file = tmp_path / "uex-token"
    file.write_text("k" * size, encoding="ascii")
    read = publiclists.app_key(file)
    monkeypatch.setenv(uextoken.ENV, "k" * size)
    if read is None:
        with pytest.raises(SystemExit):
            uextoken.write(file)
    else:
        assert uextoken.write(file) and publiclists.app_key(file) == read
