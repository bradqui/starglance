"""Updating the app in place: only official releases, checked, swapped, restarted."""

import asyncio
import hashlib

import pytest
from aiohttp import web
from starglance import __version__, selfupdate
from starglance.runtime import Pipeline
from starglance.selfupdate import (
    UpdateError,
    Updater,
    check_signature,
    download_url,
    expected_sum,
    install,
    old_path,
    remove_old,
)
from starglance_shared.versions import version_name

NEW = "99.0.0"


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))


def test_only_official_releases():
    url = download_url("0.6.1", "starglance.exe")
    assert url == "https://github.com/bradqui/starglance/releases/download/v0.6.1/starglance.exe"
    for bad in ["../../evil", "0.6.1/../../x", "https://evil.example/x.exe", "", "1.2"]:
        with pytest.raises(UpdateError):
            download_url(bad, "starglance.exe")


def test_checksum_file():
    h = "ab" * 32
    sums = f"{'cd' * 32}  other.exe\n{h}  starglance.exe\n"
    assert expected_sum(sums) == h
    assert expected_sum(f"{h.upper()} *starglance.exe") == h
    with pytest.raises(UpdateError):
        expected_sum("nothing here")


def test_signature_rules(tmp_path):
    cur, new = tmp_path / "cur.exe", tmp_path / "new.exe"

    def verdicts(mine, theirs):
        return lambda p: mine if p == cur else theirs

    pub = ("Valid", "CN=Starglance")
    # Before signing: an unsigned update is fine, a signed one too (the first signed release
    # is a normal update); a broken one never. It says whether the update is signed.
    assert not check_signature(new, cur, verdict=verdicts(("NotSigned", None), ("NotSigned", None)))
    assert check_signature(new, cur, verdict=verdicts(("NotSigned", None), pub))
    with pytest.raises(UpdateError):
        check_signature(new, cur, verdict=verdicts(("NotSigned", None), ("HashMismatch", None)))
    # Signed: only the same publisher.
    assert check_signature(new, cur, verdict=verdicts(pub, pub))
    for other in [
        ("NotSigned", None),
        ("Valid", "CN=Someone Else"),
        ("Valid", None),
        ("HashMismatch", "CN=Starglance"),
    ]:
        with pytest.raises(UpdateError):
            check_signature(new, cur, verdict=verdicts(pub, other))
    # Nobody else is trusted unless a release was built to (how a publisher could change).
    assert not selfupdate.ALSO_TRUSTED
    renamed = ("Valid", "CN=Starglance Two")
    assert check_signature(new, cur, verdict=verdicts(pub, renamed), also=frozenset({renamed[1]}))
    with pytest.raises(UpdateError):
        check_signature(
            new,
            cur,
            verdict=verdicts(pub, ("HashMismatch", renamed[1])),
            also=frozenset({renamed[1]}),
        )


def test_the_publisher_is_the_name_not_the_address(tmp_path):
    """The city and state on a certificate come from an address, as the issuer spells it:
    a different spelling or a move mustn't stop updates. The name and country must match."""
    cur, new = tmp_path / "cur.exe", tmp_path / "new.exe"

    def verdicts(mine, theirs):
        return lambda p: ("Valid", mine) if p == cur else ("Valid", theirs)

    mine = "CN=Test Pilot, O=Test Pilot, L=Springfield, S=or, C=US"
    for same in [
        "CN=Test Pilot, O=Test Pilot, L=Springfield, S=Oregon, C=US",
        "CN=Test Pilot, O=Test Pilot, L=Shelbyville, S=OR, C=US",
        "C=US, S=or, L=Springfield, O=Test Pilot, CN=Test Pilot",
    ]:
        assert check_signature(new, cur, verdict=verdicts(mine, same))
    for other in [
        "CN=Someone Else, O=Test Pilot, L=Springfield, S=or, C=US",
        "CN=Test Pilot, O=Another Org, L=Springfield, S=or, C=US",
        "CN=Test Pilot, O=Test Pilot, L=Springfield, S=or, C=CA",
        "CN=Test Pilot",
        "O=Test Pilot, C=US",
    ]:
        with pytest.raises(UpdateError):
            check_signature(new, cur, verdict=verdicts(mine, other))
    # Commas inside a quoted value don't split it.
    assert selfupdate.publisher('CN="Pilot, Test", O="Pilots, Inc.", S=or, C=US') == (
        "Pilot, Test",
        "Pilots, Inc.",
        "US",
    )
    assert selfupdate.publisher(None) is None


def test_blocked_message_says_whether_the_download_was_signed():
    err = OSError("blocked")
    err.winerror = 4551
    unsigned = selfupdate.blocked_message(err, NEW, "on")
    signed = selfupdate.blocked_message(err, NEW, "on", signed=True)
    assert "isn't code-signed" in unsigned and "Smart App Control" in unsigned
    assert "is code-signed" in signed and "Smart App Control" in signed
    for message in (unsigned, signed):
        assert NEW in message and version_name(__version__) in message


def test_windows_powershell_gets_its_own_modules(monkeypatch):
    """Started from PowerShell 7, the app inherits its module folders, and Windows
    PowerShell then can't read a signature: the tools' environment leaves them out."""
    from starglance import winenv

    monkeypatch.setenv("PSModulePath", r"C:\Program Files\PowerShell\7\Modules")
    env = winenv.tool_env(SG_FILE="x.exe")
    assert env["SG_FILE"] == "x.exe" and "PATH" in {k.upper() for k in env}
    assert not [k for k in env if k.upper() == "PSMODULEPATH"]


def test_swap_keeps_the_name(tmp_path):
    exe, new = tmp_path / "starglance.exe", tmp_path / "starglance.new.exe"
    exe.write_bytes(b"old")
    new.write_bytes(b"new")
    old = install(new, exe)
    assert exe.read_bytes() == b"new" and old == old_path(exe) and old.read_bytes() == b"old"
    assert not new.exists()
    assert remove_old(exe, tries=1) and not old.exists()


def test_swap_puts_it_back_if_it_fails(tmp_path):
    exe = tmp_path / "starglance.exe"
    exe.write_bytes(b"old")
    with pytest.raises(OSError):
        install(tmp_path / "missing.new.exe", exe)
    assert exe.read_bytes() == b"old"


async def _release(payload: bytes, *, sums: str | None = None):
    """A stand-in for the GitHub release: SHA256SUMS.txt and starglance.exe."""
    digest = hashlib.sha256(payload).hexdigest()

    async def handle(request):
        name = request.match_info["name"]
        if name == "SHA256SUMS.txt":
            return web.Response(text=sums or f"{digest}  starglance.exe\n")
        if name == "starglance.exe":
            return web.Response(body=payload)
        raise web.HTTPNotFound()

    app = web.Application()
    app.router.add_get("/{tag}/{name}", handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = runner.addresses[0][1]
    return runner, f"http://127.0.0.1:{port}/{{tag}}/{{name}}"


def _updater(tmp_path, pipeline, relaunched):
    exe = tmp_path / "app" / "starglance.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"the old version")
    u = Updater(
        pipeline,
        announce=str,
        exe=exe,
        verdict=lambda p: ("NotSigned", None),
        is_game_running=lambda: False,
    )
    u.relaunch = lambda: relaunched.append(True)
    return u, exe


def test_update_from_the_hubs_word(tmp_path, monkeypatch):
    async def main():
        runner, url = await _release(b"the new version" * 1000)
        monkeypatch.setattr(selfupdate, "DOWNLOAD", url)
        pipeline = Pipeline()
        seen = []
        pipeline.subscribe(lambda k, p: k == "updater" and seen.append(dict(p)))
        relaunched = []
        u, exe = _updater(tmp_path, pipeline, relaunched)
        try:
            assert u.status()["available"] is None and not u.start()
            # The hub says what's current; an older or equal one is ignored.
            pipeline._notify("uplink", {"state": "connected", "hub": "h", "update": None})
            pipeline._notify(
                "uplink", {"state": "connected", "hub": "h", "update": {"version": __version__}}
            )
            assert u.available is None
            pipeline._notify(
                "uplink",
                {
                    "state": "connected",
                    "hub": "h",
                    "update": {"version": NEW, "url": "https://evil.example/x.exe"},
                },
            )
            assert u.available == NEW
            assert u.start()
            await u._task
            return u, exe, relaunched, seen
        finally:
            await runner.cleanup()

    u, exe, relaunched, seen = asyncio.run(main())
    assert u.error is None, u.error
    assert exe.read_bytes() == b"the new version" * 1000
    assert old_path(exe).read_bytes() == b"the old version"
    assert relaunched == [True]
    states = [s["state"] for s in seen]
    assert "downloading" in states and "checking" in states and "installing" in states


def test_a_blocked_new_version_puts_the_old_one_back(tmp_path, monkeypatch):
    """Smart App Control refuses to start the new exe: the old one goes back under the
    app's own name (Start with Windows starts that), and the error says why."""

    async def main():
        runner, url = await _release(b"the new version" * 1000)
        monkeypatch.setattr(selfupdate, "DOWNLOAD", url)
        monkeypatch.setattr(selfupdate, "smart_app_control", lambda: "on")
        u, exe = _updater(tmp_path, Pipeline(), [])

        def blocked():
            err = OSError("An Application Control policy has blocked this file")
            err.winerror = 4551
            raise err

        u.relaunch = blocked
        u.available = NEW
        try:
            u.start()
            await u._task
            return u, exe
        finally:
            await runner.cleanup()

    u, exe = asyncio.run(main())
    assert u.state == "error"
    assert "Smart App Control" in u.error and version_name(__version__) in u.error
    assert exe.read_bytes() == b"the old version"
    assert not old_path(exe).exists()
    assert not exe.with_name("starglance.new.exe").exists()
    assert u.tried == NEW, "automatic updates don't try it again by themselves"


def test_a_bad_download_is_not_installed(tmp_path, monkeypatch):
    async def main():
        runner, url = await _release(b"tampered", sums=f"{'00' * 32}  starglance.exe\n")
        monkeypatch.setattr(selfupdate, "DOWNLOAD", url)
        relaunched = []
        u, exe = _updater(tmp_path, Pipeline(), relaunched)
        u.available = NEW
        try:
            u.start()
            await u._task
            return u, exe, relaunched
        finally:
            await runner.cleanup()

    u, exe, relaunched = asyncio.run(main())
    assert u.state == "error" and "checksum" in u.error
    assert exe.read_bytes() == b"the old version" and not old_path(exe).exists()
    assert not exe.with_name("starglance.new.exe").exists(), "the download is cleaned up"
    assert relaunched == []


def test_a_missing_release_says_so(tmp_path, monkeypatch):
    async def main():
        runner, url = await _release(b"x")
        monkeypatch.setattr(selfupdate, "DOWNLOAD", url.replace("/{tag}/", "/nothing/{tag}/"))
        u, exe = _updater(tmp_path, Pipeline(), [])
        u.available = NEW
        try:
            u.start()
            await u._task
            return u, exe
        finally:
            await runner.cleanup()

    u, exe = asyncio.run(main())
    assert u.state == "error" and "Couldn't download" in u.error
    assert exe.read_bytes() == b"the old version"


def test_from_source_it_cannot_update_itself(tmp_path):
    u = Updater(Pipeline(), announce=str, exe=None)
    u.available = NEW
    assert u.status()["can"] is False and not u.start()


def _answers(value):
    """A stand-in for asking GitHub: the value, or the error, each time."""

    async def ask():
        ask.asked += 1
        if isinstance(value, Exception):
            raise value
        return value() if callable(value) else value

    ask.asked = 0
    return ask


def _auto(tmp_path, monkeypatch, *, game=lambda: False, latest=NEW, beta=None, channel="stable"):
    """An updater set to update by itself, with what it started listed in ``started``."""
    monkeypatch.setattr(selfupdate, "AUTO_EVERY_S", 0.01)
    selfupdate.save_channel(channel)
    u = Updater(Pipeline(), announce=str, exe=tmp_path / "s.exe", is_game_running=game)
    u.relaunch = lambda: None
    u.latest, u.latest_beta = _answers(latest), _answers(beta)
    u.started = []
    monkeypatch.setattr(u, "start", lambda: u.started.append(u.available) or True)
    return u


async def _for(u, seconds=0.1):
    loop = asyncio.create_task(u.auto_loop())
    await asyncio.sleep(seconds)
    loop.cancel()


def _heard(version, hours_ago):
    selfupdate._save(
        seen={"version": version, "at": selfupdate.now_ms() - int(hours_ago * 3600_000)}
    )


def test_automatic_waits_for_the_game_to_close(tmp_path, monkeypatch):
    _heard(NEW, 25)
    playing = [True]
    u = _auto(tmp_path, monkeypatch, game=lambda: playing[0])

    async def main():
        await u.check_once()
        await _for(u)
        assert u.started == [], "off by default"
        u.set_auto(True)
        await _for(u)
        assert u.started == [], "not while the game runs"
        playing[0] = False
        await _for(u)

    asyncio.run(main())
    assert u.started and set(u.started) == {NEW}
    assert selfupdate.load_auto() is True, "the setting is saved"


def test_automatic_waits_a_day_on_stable(tmp_path, monkeypatch):
    u = _auto(tmp_path, monkeypatch)

    async def main():
        u.set_auto(True)
        await u.check_once()
        await _for(u)
        assert u.started == [] and u.available == NEW, "offered, not installed"
        until = u.status()["waits_until"]
        day = 24 * 3600_000
        assert day - 5000 < until - selfupdate.now_ms() <= day
        # A restart doesn't start the day again.
        again = Updater(Pipeline(), announce=str, exe=None)
        again.latest = _answers(NEW)
        await again.check_once()
        assert again.waits_until() == until
        _heard(NEW, 23.9)
        await _for(u)
        assert u.started == []
        _heard(NEW, 24.1)
        await _for(u)

    asyncio.run(main())
    assert u.started


def test_a_newer_release_starts_the_day_again(tmp_path, monkeypatch):
    _heard("98.0.0", 30)
    u = _auto(tmp_path, monkeypatch)
    asyncio.run(u.check_once())
    assert u.waits_until() > selfupdate.now_ms() + 23 * 3600_000


def test_a_clock_set_back_doesnt_wait_for_months(tmp_path, monkeypatch):
    _heard(NEW, -24 * 90)
    u = _auto(tmp_path, monkeypatch)
    asyncio.run(u.check_once())
    assert u.waits_until() <= selfupdate.now_ms() + 24 * 3600_000


def test_a_release_that_was_pulled_is_never_installed_by_itself(tmp_path, monkeypatch):
    _heard(NEW, 25)
    current = [NEW]
    u = _auto(tmp_path, monkeypatch, latest=lambda: current[0])

    async def main():
        u.set_auto(True)
        u.pipeline._notify("uplink", {"hub": "h", "update": {"version": NEW}})
        await u.check_once()
        assert u.available == NEW
        current[0] = __version__  # GitHub's latest is the one before again
        await _for(u)

    asyncio.run(main())
    assert u.started == [] and u.available is None, "though the hub still names it"


def test_no_answer_from_github_puts_an_automatic_update_off(tmp_path, monkeypatch):
    _heard(NEW, 25)
    u = _auto(tmp_path, monkeypatch, latest=OSError("offline"))

    async def main():
        u.set_auto(True)
        u.pipeline._notify("uplink", {"hub": "h", "update": {"version": NEW}})
        await _for(u)

    asyncio.run(main())
    assert u.available == NEW and u.started == []
    assert u.latest.asked == 1, "and it isn't asked every minute"


# -- Beta


BETA1, BETA2 = "99.0.0b1", "99.0.0b2"


def _listed(tag, *, files=("starglance.exe", "SHA256SUMS.txt"), **kw):
    return {
        "tag_name": tag,
        "prerelease": True,
        "draft": False,
        "assets": [{"name": n} for n in files],
        **kw,
    }


def test_betas_come_from_githubs_list():
    listed = [
        _listed("v99.0.0-beta.2"),
        _listed("v99.0.0-beta.1"),
        _listed("v99.0.0-beta.9", draft=True),
        _listed("v99.0.0-beta.8", prerelease=False),
        _listed("v99.0.0-beta.7", files=("starglance.exe",)),  # still being published
        _listed("v98.0.0", prerelease=False),
        _listed("../../evil-beta.1"),
        _listed(None),
        "junk",
    ]
    assert selfupdate.betas_in(listed) == [BETA2, BETA1]
    for junk in (None, {}, "x", [{"assets": None}]):
        assert selfupdate.betas_in(junk) == []
    assert download_url(BETA2, "starglance.exe").endswith("/v99.0.0-beta.2/starglance.exe")


def test_stable_never_hears_of_a_beta(tmp_path):
    async def main():
        u = Updater(Pipeline(), announce=str, exe=None)
        u.latest, u.latest_beta = _answers(__version__), _answers(BETA2)
        await u.check_once()
        # Whoever names it: a hub on Beta too.
        u.pipeline._notify("uplink", {"hub": "h", "update": {"version": BETA2}})
        return u

    u = asyncio.run(main())
    assert u.available is None and u.latest_beta.asked == 0, "GitHub's list isn't even asked"


def test_beta_takes_whichever_is_newer(tmp_path):
    async def main():
        u = Updater(Pipeline(), announce=str, exe=None)
        u.set_channel("beta")
        u.latest, u.latest_beta = _answers(__version__), _answers(BETA2)
        await u.check_once()
        first, waits = u.available, u.waits_until()
        u.latest = _answers(NEW)  # the release the betas led to
        await u.check_once()
        second = u.available
        u.set_channel("stable")
        return first, waits, second, u

    first, waits, second, u = asyncio.run(main())
    assert first == BETA2 and waits is None, "betas install as soon as the game is closed"
    assert second == NEW and u.available == NEW
    assert selfupdate.load_channel() == "stable"
    with pytest.raises(UpdateError):
        u.set_channel("nightly")


def test_leaving_beta_drops_the_offered_beta(tmp_path):
    async def main():
        u = Updater(Pipeline(), announce=str, exe=None)
        u.set_channel("beta")
        u.latest, u.latest_beta = _answers(__version__), _answers(BETA2)
        await u.check_once()
        assert u.available == BETA2
        u.set_channel("stable")
        return u.available

    assert asyncio.run(main()) is None


def test_going_back_to_stable(tmp_path, monkeypatch):
    """On a beta, the latest Stable release is older, and only go_back installs it."""

    async def main():
        runner, url = await _release(b"stable" * 1000)
        monkeypatch.setattr(selfupdate, "DOWNLOAD", url)
        monkeypatch.setattr(selfupdate, "__version__", BETA2)
        relaunched = []
        u, exe = _updater(tmp_path, Pipeline(), relaunched)
        u.set_channel("beta")
        u.latest, u.latest_beta = _answers("98.0.0"), _answers(BETA2)
        try:
            await u.check_once()
            assert u.available is None and u.status()["stable"] == "98.0.0"
            u.set_channel("stable")
            await u.check_once()
            assert u.available is None, "switching alone waits for the next Stable release"
            assert await u.go_back()
            await u._task
            return u, exe, relaunched
        finally:
            await runner.cleanup()

    u, exe, relaunched = asyncio.run(main())
    assert u.error is None and exe.read_bytes() == b"stable" * 1000 and relaunched == [True]
    assert selfupdate.load_channel() == "stable"


def test_going_back_only_from_a_beta(tmp_path, monkeypatch):
    async def main():
        u, _ = _updater(tmp_path, Pipeline(), [])
        u.latest = _answers("98.0.0")
        monkeypatch.setattr(selfupdate, "__version__", "98.0.0")
        assert not await u.go_back() and u.state == "idle"
        monkeypatch.setattr(selfupdate, "__version__", BETA2)
        u.latest = _answers(OSError("offline"))
        assert not await u.go_back()
        return u

    u = asyncio.run(main())
    assert u.state == "error" and "Couldn't reach GitHub" in u.error


def test_an_update_that_didnt_start_is_said_and_not_tried_again(tmp_path, monkeypatch):
    selfupdate._save(installed=BETA2)
    u = _auto(tmp_path, monkeypatch, channel="beta", latest=__version__, beta=BETA2)

    async def main():
        u.didnt_start("<script>")
        assert u.state == "idle"
        u.didnt_start(BETA2)
        assert u.state == "error" and "99.0.0 beta 2 didn't start" in u.error
        u._set("idle")
        u.set_auto(True)
        await u.check_once()
        await _for(u)

    asyncio.run(main())
    assert u.available == BETA2 and u.started == []


def test_automatic_never_installs_the_same_version_twice(tmp_path, monkeypatch):
    """A release whose exe still says the old version must not restart it every minute."""
    monkeypatch.setattr(selfupdate, "AUTO_EVERY_S", 0.01)
    selfupdate._save(auto=True, installed=NEW)

    async def main():
        started = []
        u = Updater(Pipeline(), announce=str, exe=tmp_path / "s.exe", is_game_running=lambda: False)
        u.relaunch = lambda: None
        u.available = NEW
        monkeypatch.setattr(u, "start", lambda: started.append(True) or True)
        loop = asyncio.create_task(u.auto_loop())
        await asyncio.sleep(0.1)
        loop.cancel()
        return started, u

    started, u = asyncio.run(main())
    assert started == [] and u.auto is True


def test_the_latest_release_comes_from_githubs_redirect_only():
    tag = "https://github.com/bradqui/starglance/releases/tag/v0.6.2"
    assert selfupdate.version_from_redirect(tag) == "0.6.2"
    for bad in [
        None,
        "",
        "https://github.com/bradqui/starglance/releases",  # no release yet
        "https://github.com/someone/else/releases/tag/v9.9.9",
        "https://evil.example/bradqui/starglance/releases/tag/v9.9.9",
        tag + "-beta",
        "https://github.com/bradqui/starglance/releases/tag/v1.2",
    ]:
        assert selfupdate.version_from_redirect(bad) is None, bad


def test_asks_github_and_offers_only_newer(monkeypatch):
    monkeypatch.setattr(selfupdate, "CHECK_FIRST_S", 0.01)
    asked = []

    async def main():
        u = Updater(Pipeline(), announce=str, exe=None)
        answers = iter([__version__, NEW])

        async def latest():
            asked.append(True)
            return next(answers)

        u.latest = latest
        loop = asyncio.create_task(u.check_loop())
        await asyncio.sleep(0.1)
        first = u.available
        u.set_check(True)  # switching it on asks again at once
        await asyncio.sleep(0.1)
        loop.cancel()
        return first, u.available

    assert asyncio.run(main()) == (None, NEW)
    assert len(asked) == 2


def test_the_check_can_be_switched_off(monkeypatch):
    monkeypatch.setattr(selfupdate, "CHECK_FIRST_S", 0.01)
    assert selfupdate.load_check() is True, "on unless switched off"

    async def main():
        u = Updater(Pipeline(), announce=str, exe=None)
        u.set_check(False)
        asked = []

        async def latest():
            asked.append(True)
            return NEW

        u.latest = latest
        loop = asyncio.create_task(u.check_loop())
        await asyncio.sleep(0.1)
        loop.cancel()
        return asked, u

    asked, u = asyncio.run(main())
    assert asked == [] and u.available is None and u.status()["check"] is False
    assert selfupdate.load_check() is False


def test_a_failed_check_is_quiet(monkeypatch):
    monkeypatch.setattr(selfupdate, "CHECK_FIRST_S", 0.01)

    async def main():
        u = Updater(Pipeline(), announce=str, exe=None)

        async def latest():
            raise OSError("offline")

        u.latest = latest
        loop = asyncio.create_task(u.check_loop())
        await asyncio.sleep(0.1)
        assert not loop.done(), "keeps going for the next check"
        loop.cancel()
        return u

    assert asyncio.run(main()).state == "idle"


def test_check_now_asks_at_once_and_says_when(monkeypatch):
    async def main():
        u = Updater(Pipeline(), announce=str, exe=None)
        u.set_check(False)  # the button works with the regular check off
        asked = []

        async def latest():
            asked.append(True)
            return NEW

        u.latest = latest
        status = await u.check_now()
        assert status["available"] == NEW and status["checked"] and not status["checking"]
        await u.check_now()  # clicked again at once: the answer stands
        return asked

    assert asyncio.run(main()) == [True]


def test_check_now_says_when_github_cant_be_reached():
    async def main():
        u = Updater(Pipeline(), announce=str, exe=None)

        async def latest():
            raise OSError("offline")

        u.latest = latest
        return await u.check_now()

    status = asyncio.run(main())
    assert status["check_error"] and status["checked"] is None and not status["checking"]


# -- only GitHub's word starts a release's day (decision 236.7)


H = 3600_000  # an hour, in ms


def _hub_says(u, version, hub="https://fleet.example.org"):
    u.pipeline._notify("uplink", {"hub": hub, "update": {"version": version}})


def test_a_hub_naming_a_release_early_doesnt_use_up_its_day(tmp_path, monkeypatch):
    """A hub can name a version before it's out. The day starts when GitHub names it."""
    current = [__version__]
    u = _auto(tmp_path, monkeypatch, latest=lambda: current[0])

    async def main():
        u.set_auto(True)
        await u.check_once()  # GitHub: nothing newer
        _hub_says(u, NEW)  # a hub: there is
        assert u.available == NEW and u.github_named() is None
        early = selfupdate._load().get("seen")
        await _for(u)
        assert u.started == [], "only a hub's word: not installed"
        await u.check_once()
        assert u.available is None, "and GitHub doesn't know it: nothing to install"
        # Thirty hours on, GitHub publishes it. The day starts then, not when the hub spoke.
        monkeypatch.setattr(selfupdate, "now_ms", lambda real=selfupdate.now_ms: real() + 30 * H)
        current[0] = NEW
        await u.check_once()
        left = u.waits_until() - selfupdate.now_ms()
        await _for(u)
        return early, left

    early, left = asyncio.run(main())
    assert (early or {}).get("version") != NEW, "a hub's version is never noted as seen"
    assert 24 * H - 5000 < left <= 24 * H and u.started == []


def test_the_update_button_asks_github_about_a_release_only_a_hub_named(tmp_path, monkeypatch):
    """Decision 269.3: a hub can name any release. Before a click installs one GitHub hasn't
    named this run, GitHub is asked: a made-up one is dropped, an older real one gives way
    to the latest, and with no answer nothing is installed."""
    latest = [__version__]
    u = _auto(tmp_path, monkeypatch, latest=lambda: latest[0])
    u.set_check(False)  # even with the regular check off

    async def main():
        out = []
        _hub_says(u, NEW)
        assert u.available == NEW and u.latest.asked == 0
        out.append((await u.start_asked(), u.available, list(u.started)))  # GitHub: no such
        latest[0] = "99.1.0"
        _hub_says(u, NEW)
        out.append((await u.start_asked(), u.available, list(u.started)))  # GitHub: a newer one
        asked = u.latest.asked
        out.append((await u.start_asked(), u.latest.asked - asked))  # GitHub's own: not asked
        u.latest = _answers(TimeoutError())
        u._github = None
        _hub_says(u, "99.2.0")
        with pytest.raises(selfupdate.UpdateError, match="GitHub"):
            await u.start_asked()
        return out

    out = asyncio.run(main())
    assert out[0] == (False, None, [])
    assert out[1] == (True, "99.1.0", ["99.1.0"])
    assert out[2] == (True, 0)
    assert u.started == ["99.1.0", "99.1.0"]


def test_a_hub_naming_a_made_up_release_doesnt_start_the_day_again(tmp_path, monkeypatch):
    _heard(NEW, 23.5)
    u = _auto(tmp_path, monkeypatch)

    async def main():
        u.set_auto(True)
        await u.check_once()
        before = u.waits_until()
        for _ in range(3):  # at every reconnect, say
            _hub_says(u, "9999.0.0")
            assert u.available == "9999.0.0" and u.started == []
            assert u.waits_until() > selfupdate.now_ms() + 23 * H, "nothing of a hub's installs"
            await u.check_once()  # GitHub: no such release
            assert u.available == NEW and u.waits_until() == before
        _heard(NEW, 24.1)
        await _for(u)

    asyncio.run(main())
    assert u.started and set(u.started) == {NEW}


def test_with_checks_off_github_is_still_asked_before_installing(tmp_path, monkeypatch):
    """An automatic update downloads from GitHub anyway: with the regular check switched
    off, GitHub is asked when a hub names a release, and again before it's installed."""
    monkeypatch.setattr(selfupdate, "AUTO_RETRY_S", 0.0)
    u = _auto(tmp_path, monkeypatch)

    async def main():
        u.set_check(False)
        u.set_auto(True)
        _hub_says(u, NEW)
        assert u.latest.asked == 0 and u.github_named() is None
        await _for(u)
        asked = u.latest.asked
        assert asked >= 1 and u.github_named() is not None and u.started == []
        _heard(NEW, 24.1)
        await _for(u)
        return asked

    asked = asyncio.run(main())
    assert u.started and u.latest.asked > asked


def test_a_copy_whose_own_signature_cant_be_read_takes_no_unsigned_update(tmp_path):
    cur, new = tmp_path / "cur.exe", tmp_path / "new.exe"

    def verdicts(mine, theirs):
        return lambda p: mine if p == cur else theirs

    pub = ("Valid", "CN=Starglance")
    for mine in ("HashMismatch", "NotTrusted", "UnknownError"):
        with pytest.raises(UpdateError, match="isn't signed"):
            check_signature(new, cur, verdict=verdicts((mine, None), ("NotSigned", None)))
        assert check_signature(new, cur, verdict=verdicts((mine, None), pub))
    # Never signed (a build from source, a release from before signing): as before.
    assert not check_signature(new, cur, verdict=verdicts(("NotSigned", None), ("NotSigned", None)))
