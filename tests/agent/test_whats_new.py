"""What's new after an update (decision 274.1): the app opens it by itself once per release,
a beta's too (decision 277.1), never on a new install or after going back, and remembers it
on the PC."""

import asyncio
import json
from pathlib import Path

import aiohttp
import pytest
from starglance import __version__, selfupdate
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance.selfupdate import Updater


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))


def _updater() -> Updater:
    return Updater(Pipeline(), announce=str)


def _ran_before(**saved) -> None:
    """A PC that has run Starglance before: GitHub's first answer wrote updates.json."""
    selfupdate.settings_file().write_text(
        json.dumps({"seen": {"version": "1.0.0", "at": 1}, "check": True, **saved})
    )


def _saved() -> dict:
    return json.loads(selfupdate.settings_file().read_text(encoding="utf-8"))


def test_a_new_install_counts_its_first_version_as_shown(monkeypatch):
    monkeypatch.setattr(selfupdate, "__version__", "1.6.0")
    assert _updater().status()["whats_new"] is False
    assert _saved()["whats_new"] == "1.6.0"
    monkeypatch.setattr(selfupdate, "__version__", "1.6.1")
    assert _updater().status()["whats_new"] is True  # the next release, after updating


def test_it_opens_once_after_updating_and_remembers_on_the_pc(monkeypatch):
    monkeypatch.setattr(selfupdate, "__version__", "1.6.0")
    _ran_before(new_key="from a newer version")
    u = _updater()
    assert u.status()["whats_new"] is True  # updated from a version without What's new
    notified = []
    u.pipeline._notify = lambda kind, payload: notified.append((kind, payload["whats_new"]))
    u.whats_new_closed()
    assert u.status()["whats_new"] is False and notified == [("updater", False)]
    assert _updater().status()["whats_new"] is False  # after a restart too
    saved = _saved()
    assert saved["whats_new"] == "1.6.0"
    assert saved["new_key"] == "from a newer version" and saved["seen"]["version"] == "1.0.0"


def test_never_on_a_development_build_or_going_back(monkeypatch):
    _ran_before(whats_new="1.6.0")
    for version in ("0.0.0+local", "1.5.0", "1.6.0", "1.6.0b3"):
        monkeypatch.setattr(selfupdate, "__version__", version)
        assert _updater().status()["whats_new"] is False, version
    monkeypatch.setattr(selfupdate, "__version__", "1.7.0")
    assert _updater().status()["whats_new"] is True


def test_on_a_beta_too_each_one_once(monkeypatch):
    """Decision 277.1: a beta's build carries the notes it published, so it opens for each new
    beta, and again for the Stable release they lead to (its notes cover them all)."""
    _ran_before(whats_new="1.6.0")
    for version, closed_before in (
        ("1.7.0b1", "1.6.0"),
        ("1.7.0b2", "1.7.0b1"),
        ("1.7.0", "1.7.0b2"),
    ):
        monkeypatch.setattr(selfupdate, "__version__", version)
        u = _updater()
        assert u.status()["whats_new"] is True, version
        assert u.whats_new_shown == closed_before
        u.whats_new_closed()
        assert _updater().status()["whats_new"] is False, version


def test_a_saved_value_that_isnt_a_version_is_ignored(monkeypatch):
    monkeypatch.setattr(selfupdate, "__version__", "1.6.0")
    _ran_before(whats_new={"version": "9.9.9"})
    assert _updater().status()["whats_new"] is True


def test_the_pcs_page_closes_it():
    from starglance.control import AgentControl

    async def main():
        _ran_before()
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        control = AgentControl(Pipeline(), server, install=None, uplink_wanted=False, announce=str)
        control.updater = Updater(control.pipeline, announce=str)
        server.control = control
        await server.start()
        try:
            page = f"http://127.0.0.1:{server.port}"
            async with (
                aiohttp.ClientSession() as http,
                http.post(
                    f"{page}/api/agent/update/whats-new", json={}, headers={"Origin": page}
                ) as r,
            ):
                assert r.status == 200, await r.text()
        finally:
            await server.stop()
        assert _saved()["whats_new"] == __version__

    asyncio.run(main())
