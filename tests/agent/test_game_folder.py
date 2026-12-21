"""Choosing the game's folder, and finding it from the running game (issue #166)."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from starglance import installs
from starglance.control import AgentControl
from starglance.runtime import Pipeline


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(installs, "_drive_roots", lambda: [])  # never this PC's real game


def game(root: Path, *channels: str) -> Path:
    for c in channels:
        (root / c).mkdir(parents=True)
        (root / c / "Data.p4k").write_bytes(b"")
    return root


def control(said: list) -> AgentControl:
    server = SimpleNamespace(control=None)
    return AgentControl(Pipeline(), server, install=None, uplink_wanted=False, announce=said.append)


def test_choosing_a_folder_reads_the_game_from_there(tmp_path):
    root = game(tmp_path / "E" / "SC" / "StarCitizen", "PTU", "LIVE")
    said, used = [], []
    c = control(said)
    c.use_install = used.append
    with pytest.raises(ValueError, match="Star Citizen isn't there"):
        c.set_game_folder(str(tmp_path / "E"))
    with pytest.raises(ValueError, match="Choose a folder"):
        c.set_game_folder("  ")
    state = c.set_game_folder(f'"{root}"')  # pasted with its quotes
    assert [i.channel for i in used] == ["LIVE"]
    assert {i["channel"] for i in state["installs"]} == {"LIVE", "PTU"}
    assert installs.remembered_root() == root
    # A channel folder itself will do, and means the same game.
    c.install = used[-1]
    c.set_game_folder(str(root / "LIVE"))
    assert len(used) == 1, "already reading it"


@pytest.mark.parametrize(
    "path",
    [r"\\host\share\StarCitizen", "//host/share/StarCitizen", r'"\\host\share"', r"\\?\UNC\host\x"],
)
def test_a_network_path_is_refused_before_the_disk_is_asked(path, monkeypatch):
    """Asking whether a file exists on \\\\host\\share makes Windows connect to that host."""
    asked = []
    monkeypatch.setattr(installs, "installs_under", lambda root: asked.append(root) or [])
    with pytest.raises(ValueError, match="not a network path"):
        control([]).set_game_folder(path)
    assert not asked


def test_the_running_game_shows_where_it_is(tmp_path):
    root = game(tmp_path / "Games" / "StarCitizen", "LIVE")
    said, used = [], []
    c = control(said)
    c.use_install = used.append
    c.game_seen(root / "LIVE")
    assert [i.path for i in used] == [root / "LIVE"] and installs.remembered_root() == root
    assert any("found Star Citizen" in s for s in said)
    c.install = used[-1]
    c.game_seen(root / "LIVE")  # known now: nothing more
    assert len(used) == 1
    c.game_seen(tmp_path / "Nowhere" / "LIVE")
    assert len(used) == 1


def test_a_second_copy_found_running_is_remembered_and_read(tmp_path):
    """The game in front is the one to read (decision 247.1), a copy in a folder Starglance
    didn't know included."""
    first = game(tmp_path / "A" / "StarCitizen", "LIVE")
    other = game(tmp_path / "B" / "StarCitizen", "LIVE")
    said, used = [], []
    c = control(said)
    c.use_install = used.append
    c.set_game_folder(str(first))
    c.install = used[-1]
    c.game_seen(other / "LIVE")
    assert [i.path for i in used] == [first / "LIVE", other / "LIVE"]
    assert installs.remembered_root() == other


def test_root_of_and_pick(tmp_path):
    assert installs.root_of(Path("D:/SC/StarCitizen/LIVE")) == Path("D:/SC/StarCitizen")
    assert installs.root_of(Path("D:/SC/StarCitizen")) == Path("D:/SC/StarCitizen")
    found = installs.installs_under(game(tmp_path / "SC", "PTU", "LIVE"))
    assert installs.pick(found).channel == "LIVE"
    assert installs.pick(found, "PTU").channel == "PTU"
    assert installs.pick([]) is None
