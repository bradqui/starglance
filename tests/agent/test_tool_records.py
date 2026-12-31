"""Tool records are never lost by an update, a lock, or a full disk (decision 314.1)."""

import asyncio
import contextlib
import re
import shutil
import sqlite3
import time
from pathlib import Path

import aiohttp
import pytest
from starglance import toolstore
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance.toolhost import ToolHost
from starglance.toolstore import MIGRATIONS, UNNAMED, CantOpen, Change, NotNow, ToolStore

from .test_tools import MIN, ORIGIN, T0, keeper, snap

FIRST = 4
"""The next change's number, for these tests' made-up ones."""


@pytest.fixture
def home(monkeypatch, tmp_path):
    """The player's file, made by the real tools: two sessions and what they mined."""
    path = tmp_path / "tools" / "tools.db"
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    monkeypatch.setattr(toolstore, "OPEN_WAIT_S", 0.1)
    monkeypatch.setattr(toolstore, "MIGRATIONS", list(MIGRATIONS[:3]))
    tools, _, clock = keeper(ToolStore(path))
    m = tools.tool("mining")
    kind = m.bag_type_save("MOLE bag", 12)
    m.ship_add("Prospector", "MISC Prospector", "mining", 4, kind)
    ship = m.state()["ships"][0]["id"]
    m.bags_add(kind, 4, ship=ship, how="attached")
    for amount in (3, 5):
        tools.feed(snap(clock.t, place="Lorville"))
        tools.start("mining")
        clock.t += 10 * MIN
        m.update(ship, [{"what": "Gold", "quality": 640, "amount": amount}])
        tools.end()
        clock.t += MIN
    tools.store.close()
    shutil.rmtree(path.parent / "backups")
    return path


def rows(path: Path) -> dict[str, list]:
    """Everything in a file, read from a copy so looking changes nothing."""
    copy = path.with_name("looked-at.db")
    for end in ("", "-wal"):  # (SQLite makes the third again; Windows locks it)
        copy.with_name(copy.name + end).unlink(missing_ok=True)
        with contextlib.suppress(FileNotFoundError):
            shutil.copy(path.with_name(path.name + end), copy.with_name(copy.name + end))
    db = sqlite3.connect(copy)
    names = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    out = {n: db.execute(f'SELECT * FROM "{n}"').fetchall() for n in sorted(names)}
    out["version"] = db.execute("PRAGMA user_version").fetchall()
    db.close()
    for end in ("", "-wal", "-shm"):
        copy.with_name(copy.name + end).unlink(missing_ok=True)
    return out


def aside(path: Path) -> list[str]:
    return sorted(p.name for p in path.parent.glob("tools-unreadable-*.db"))


def with_change(monkeypatch, sql: str, name: str = "made-up", **kw) -> None:
    monkeypatch.setattr(toolstore, "MIGRATIONS", [*MIGRATIONS[:3], Change(name, sql, **kw)])


def refused(path: Path, why: str) -> CantOpen:
    """Opening fails for ``why``, and the player's file is exactly as it was."""
    before = rows(path)
    with pytest.raises(CantOpen) as caught:
        ToolStore.open()
    assert caught.value.why == why
    assert rows(path) == before and not aside(path)
    assert "safe" in str(caught.value).lower()
    return caught.value


# ---------------------------------------------------------------- changing the file's shape


def test_rebuilding_a_table_keeps_what_points_at_it(home, monkeypatch):
    """SQLite's usual way to change a column. With foreign keys on, dropping the old table
    deleted every record and span, left no broken link, and said nothing."""
    before = rows(home)
    assert before["records"] and before["session_spans"]
    made = re.search(r"CREATE TABLE sessions \(.*?\n    \);", MIGRATIONS[0].sql, re.S)[0]
    with_change(
        monkeypatch,
        made.replace("TABLE sessions", "TABLE sessions_new")
        + "INSERT INTO sessions_new SELECT * FROM sessions; DROP TABLE sessions;"
        "ALTER TABLE sessions_new RENAME TO sessions",
    )
    store = ToolStore.open()
    assert store.version == FIRST
    assert store.db.execute("PRAGMA foreign_keys").fetchone()[0] == 1, "on again afterwards"
    store.close()
    after = rows(home)
    for table in ("sessions", "records", "session_spans", "events", "holdings"):
        assert after[table] == before[table], table


@pytest.mark.parametrize(
    "sql",
    [
        "ALTER TABLE sessions ADD COLUMN extra TEXT; INSERT INTO nowhere VALUES (1)",
        "CREATE UNIQUE INDEX one_each ON records(what, quality)",  # fine on an empty file
        "DELETE FROM records WHERE amount > 2.9",
        "DROP TABLE refs",
        "PRAGMA foreign_keys=OFF; DELETE FROM sessions",
        "UPDATE holdings SET container_id = 'nobody'",
    ],
    ids=["fails halfway", "fails on real rows", "loses rows", "drops", "cascade", "breaks links"],
)
def test_a_change_that_goes_wrong_leaves_the_file_as_it_was(home, monkeypatch, sql):
    with_change(monkeypatch, sql)
    assert not refused(home, "failed").retry
    refused(home, "failed")  # and again at the next start
    copies = [p.name for p in (home.parent / "backups").iterdir()]
    assert copies == [f"before-change-{FIRST}.db"], "one copy, however often it's tried"
    monkeypatch.setattr(toolstore, "MIGRATIONS", list(MIGRATIONS[:3]))
    store = ToolStore.open()
    assert store.version == FIRST - 1 and not store.newer, "the version before opens it as ever"


def test_a_table_may_shrink_when_the_change_says_so(home, monkeypatch):
    with_change(monkeypatch, "DELETE FROM records WHERE amount > 2.9", shrinks=("records",))
    store = ToolStore.open()
    assert store.version == FIRST


def test_the_file_is_copied_before_it_changes(home, monkeypatch):
    before = rows(home)
    with_change(monkeypatch, "ALTER TABLE records ADD COLUMN extra TEXT")
    store = ToolStore.open()
    copy = home.parent / "backups" / f"before-change-{FIRST}.db"
    kept = rows(copy)
    assert kept["records"] == before["records"] and kept["version"] == before["version"]
    for _ in range(3):
        store.backup_if_due(again=True)
    assert copy.exists(), "not one of the seven daily copies"


def test_no_copy_no_change(home, monkeypatch):
    (home.parent / "backups").write_text("in the way")
    with_change(monkeypatch, "ALTER TABLE records ADD COLUMN extra TEXT")
    refused(home, "failed")


def test_a_full_disk_changes_nothing(home, monkeypatch):
    size = sqlite3.connect(home).execute("PRAGMA page_count").fetchone()[0]
    connect = sqlite3.connect

    def small(*args, **kw):
        db = connect(*args, **kw)
        db.execute(f"PRAGMA max_page_count = {size}")
        return db

    monkeypatch.setattr(toolstore.sqlite3, "connect", small)
    with_change(monkeypatch, "CREATE TABLE a (x); CREATE TABLE b (x); CREATE TABLE c (x)")
    before = home.read_bytes()
    with pytest.raises(CantOpen) as caught:
        ToolStore.open()
    monkeypatch.setattr(toolstore.sqlite3, "connect", connect)
    assert caught.value.why == "room" and caught.value.retry
    assert home.read_bytes() == before and not aside(home)
    assert ToolStore.open().version == FIRST, "once there's room"


# ---------------------------------------------------------------- whose change it was


def test_changes_have_names_and_an_older_file_gets_them(home, monkeypatch):
    assert len({c.name for c in MIGRATIONS}) == len(MIGRATIONS), "a name is used once"
    home.unlink()
    monkeypatch.setattr(toolstore, "MIGRATIONS", list(MIGRATIONS[:UNNAMED]))
    ToolStore.open().close()
    db = sqlite3.connect(home)
    db.execute("DROP TABLE changes")  # as made before changes had names
    db.commit()
    db.close()
    ToolStore.open().close()
    monkeypatch.setattr(toolstore, "MIGRATIONS", list(MIGRATIONS[:3]))
    store = ToolStore.open()
    names = [tuple(r) for r in store.db.execute("SELECT n, name FROM changes ORDER BY n")]
    assert names == [(1, "sessions"), (2, "holdings"), (3, "one-ledger")]


@pytest.mark.parametrize("named", [True, False])
def test_another_builds_file_is_left_alone(home, monkeypatch, named):
    """Two branches each made a change 3. Opened by the other, the file used to be taken for
    a current one, and the change it needed was skipped."""
    with_change(monkeypatch, "CREATE TABLE theirs (x)", name="their-branch")
    ToolStore.open().close()
    if not named:  # as the first drafts' builds left it
        db = sqlite3.connect(home)
        db.execute("DROP TABLE changes")
        db.commit()
        db.close()
    with_change(monkeypatch, "CREATE TABLE ours (x)", name="this-branch")
    assert not refused(home, "other").retry


def test_after_change_3_changes_only_add():
    """An older app shows a newer file read-only (271.1), so what it reads must stay."""
    for change in MIGRATIONS[3:]:
        assert not re.search(r"\b(DROP|RENAME)\b", change.sql, re.I), change.name


# ---------------------------------------------------------------- a damaged file


def test_two_damaged_files_are_both_kept(home):
    for n in (b"first", b"second"):
        home.write_bytes(n + b" file, damaged " * 100)
        store = ToolStore.open()
        assert store.set_aside in aside(home)
        assert keeper(store)[0].state()["set_aside"] == store.set_aside, "and the page says so"
        store.close()
        home.with_name("tools.db-wal").unlink(missing_ok=True)
    kept = {(home.parent / n).read_bytes()[:5] for n in aside(home)}
    assert len(aside(home)) == 2 and kept == {b"first", b"secon"}


# ---------------------------------------------------------------- another program has the file


@contextlib.contextmanager
def held(path: Path):
    other = sqlite3.connect(path, isolation_level=None)
    other.execute("BEGIN IMMEDIATE")
    try:
        yield
    finally:
        other.execute("ROLLBACK")
        other.close()


def test_a_locked_file_is_waited_for(home, monkeypatch):
    with_change(monkeypatch, "ALTER TABLE records ADD COLUMN extra TEXT")
    with held(home):
        assert refused(home, "busy").retry
    assert ToolStore.open().version == FIRST


def test_a_lock_during_play_holds_nothing_up_and_loses_nothing(home, monkeypatch):
    tools, states, clock = keeper(ToolStore.open())
    tools.feed(snap(clock.t, operator="mining", place="Lorville"))
    tools.start("mining")
    tools.feed(snap(clock.t, operator="mining", place="Lorville"))
    with held(home):
        began = time.monotonic()
        for n in range(1, 200):  # frames while it's held: a new place, out of mining mode
            tools.on_pipeline("snapshot", snap(clock.t + n * 1000, place="Daymar"))
        assert time.monotonic() - began < 1.5, "one short wait, then it's left alone"
        with pytest.raises(NotNow):
            tools.end()
        assert tools.running and set(tools._open) == {"active", "ship", "place", "mode"}
    monkeypatch.setattr(tools.store, "_rest_until", 0.0)
    tools.on_pipeline("snapshot", snap(clock.t + 200_000, place="Daymar"))
    now = tools.state()["running"]
    assert [p["value"] for p in now["places"]] == ["Lorville", "Daymar"]
    assert "mode" not in tools._open
    done = tools.end()
    assert done["ended"] and all(p["end"] for p in done["places"])


def test_the_days_copy_has_the_session_just_ended(home):
    tools, _, clock = keeper(ToolStore.open())
    tools.tick()  # the day's first copy
    tools.start("mining")
    clock.t += MIN
    sid = tools.end()["id"]
    (copy,) = (home.parent / "backups").glob("tools-*.db")
    assert sid in {r[0] for r in rows(copy)["sessions"]}


# ---------------------------------------------------------------- what the page is told


def test_the_app_runs_without_the_records_and_gets_them_later(home, monkeypatch):
    async def main():
        pipeline = Pipeline()
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
        with_change(monkeypatch, "ALTER TABLE records ADD COLUMN extra TEXT")
        host = ToolHost(server, "LIVE")
        await server.start()
        url = f"http://127.0.0.1:{server.port}"

        async def told(ws):
            while True:
                msg = await asyncio.wait_for(ws.receive_json(), timeout=5)
                if msg["type"] == "tools":
                    return msg

        try:
            with held(home):
                await host.open()
                assert host.again, "worth trying again"
                async with aiohttp.ClientSession() as http:
                    async with http.ws_connect(f"{url}/ws") as ws:
                        assert "They're safe" in (await told(ws))["problem"]
                    async with http.post(
                        f"{url}/api/tools/session",
                        headers=ORIGIN(server),
                        json={"action": "start", "activity": "mining"},
                    ) as r:
                        assert r.status == 503 and "safe" in (await r.json())["error"]
            async with aiohttp.ClientSession() as http, http.ws_connect(f"{url}/ws") as ws:
                assert "problem" in await told(ws)
                await host.tick()
                assert not host.again
                state = await told(ws)
                assert "problem" not in state and len(state["recent"]) == 2
                pipeline._notify("snapshot", snap(T0 + 99 * MIN, operator="mining"))
                assert (await told(ws))["offer"] == "mining", "and the game is watched"
            # Records that can't be read don't take the cockpit's feed with them.
            server.tools.store.db.execute("ALTER TABLE sessions RENAME TO gone")
            async with aiohttp.ClientSession() as http, http.ws_connect(f"{url}/ws") as ws:
                assert "problem" in await told(ws)
        finally:
            await host.close()
            await server.stop()

    asyncio.run(main())


# ---------------------------------------------------------------- whose records


def test_which_game_has_records_of_its_own():
    names = {c: toolstore.universe(c) for c in (None, "LIVE", "HOTFIX", "ptu", "EPTU", "Odd")}
    assert names == {
        None: "LIVE",
        "LIVE": "LIVE",
        "HOTFIX": "LIVE",  # plays on LIVE's progress
        "ptu": "PTU",
        "EPTU": "EPTU",
        "Odd": "LIVE",
    }


def test_ptu_is_kept_apart_from_live(home):
    """Moving to the PTU and back: each has its own ships and sessions, and a session left
    running on LIVE is still running there."""

    async def main():
        pipeline = Pipeline()
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
        told = []
        pipeline.subscribe(lambda kind, x: told.append(x) if kind == "tools" else None)
        host = ToolHost(server, "LIVE")
        await host.open()
        server.tools.clock = lambda: T0 + 99 * MIN
        pipeline._notify("snapshot", snap(T0 + 99 * MIN, place="Lorville"))
        live = server.tools.start("mining")["id"]
        watched = len(pipeline._listeners)
        await host.follow("HOTFIX")
        assert server.tools.running == live, "the same records"

        await host.follow("PTU")
        ptu = server.tools.state()
        assert (
            ptu["universe"] == "PTU"
            and not ptu["recent"]
            and not ptu["parts"]["mining"]["state"]["ships"]
        )
        assert told[-1]["universe"] == "PTU" and len(pipeline._listeners) == watched
        pipeline._notify("snapshot", snap(T0 + 100 * MIN, place="Area18"))
        server.tools.start("mining")
        assert (home.parent / "ptu" / "tools.db").exists()

        await host.follow("LIVE")
        back = server.tools.state()
        assert back["universe"] is None and back["running"]["id"] == live
        assert [p["value"] for p in back["running"]["places"]] == ["Lorville"]
        assert back["running"]["active_since"] is None, "you weren't in LIVE meanwhile"
        assert (
            len(back["recent"]) == 2
            and back["parts"]["mining"]["state"]["ships"][0]["name"] == "Prospector"
        )
        await host.close()

    asyncio.run(main())


def test_new_records_beside_another_builds(home, monkeypatch):
    async def main():
        with_change(monkeypatch, "CREATE TABLE theirs (x)", name="their-branch")
        ToolStore.open().close()
        theirs = rows(home)
        with_change(monkeypatch, "CREATE TABLE ours (x)", name="this-branch")
        pipeline = Pipeline()
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
        host = ToolHost(server, "LIVE")
        await host.open()
        await server.start()
        url = f"http://127.0.0.1:{server.port}/api/tools/records"

        async def ask(http, body):
            async with http.post(url, headers=ORIGIN(server), json=body) as r:
                return r.status

        try:
            assert server.tools_state()["can_start_new"] is True
            async with aiohttp.ClientSession() as http:
                assert await ask(http, {"action": "delete"}) == 400 and server.tools is None
                assert await ask(http, {"action": "new"}) == 200
                assert server.tools_state()["recent"] == []
                assert await ask(http, {"action": "new"}) == 400, "only when they can't be used"
            (kept,) = home.parent.glob("tools-other-build-*.db")
            assert rows(kept) == theirs
        finally:
            await host.close()
            await server.stop()

    asyncio.run(main())


def test_starting_new_records_is_never_a_devices():
    from starglance import lanview

    assert not any("/tools/records" in route[1] for route in lanview.FULL_ROUTES)
    assert "/api/tools/records" not in Path(lanview.__file__).read_text(encoding="utf-8")
