"""From one version to the next: an update that doesn't start is undone, and the ways back to
Stable (handover.py)."""

import asyncio
from types import SimpleNamespace

import pytest
from starglance import handover, selfupdate
from starglance.handover import put_back, target, watch


class Proc:
    """A started exe: ends with ``code`` after ``after`` looks (None: keeps running)."""

    pid = 4242

    def __init__(self, code=None, after=0):
        self.code, self.after, self.killed = code, after, False

    def poll(self):
        if self.killed:
            return 1
        self.after -= 1
        return self.code if self.after < 0 else None

    def kill(self):
        self.killed = True


def _watch(proc, answers, within_s=0.2):
    looks = iter(answers)
    return watch(proc, 1, up=lambda _p: next(looks, False), within_s=within_s, every_s=0.001)


def test_the_new_version_has_to_answer():
    assert _watch(Proc(), [False, False, True])
    assert not _watch(Proc(), []), "it runs but never answers"
    assert not _watch(Proc(code=1, after=3), []), "it ended with an error"
    assert _watch(Proc(code=0, after=3), []), "the player quit it at once: not a failure"


def test_the_old_copy_lets_go_of_the_port_first():
    """It stays to watch, so nothing but its server stopping frees the port; if that fails it
    ends instead, as it did before it watched."""
    import socket
    import threading

    done = threading.Thread(target=lambda: None)
    done.start()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        port = s.getsockname()[1]
        assert not handover.let_go(done, port, within_s=0.3)
    assert handover.let_go(done, port, within_s=2)
    stop = threading.Event()
    stuck = threading.Thread(target=stop.wait, daemon=True)
    stuck.start()
    assert not handover.let_go(stuck, port, within_s=0.1)
    stop.set()


def test_an_open_page_doesnt_hold_the_server_up(tmp_path, monkeypatch):
    import time

    import aiohttp
    from starglance.localserver import LocalServer
    from starglance.runtime import Pipeline

    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))

    async def main():
        server = LocalServer(Pipeline(), port=0)
        await server.start()
        base = f"http://127.0.0.1:{server.port}"
        async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as page:
            await (await page.get(server.open_url(""))).read()
            async with page.ws_connect(f"{base}/ws", headers={"Origin": base}):
                start = time.monotonic()
                await server.stop()
                return time.monotonic() - start

    assert asyncio.run(main()) < 10


def test_a_version_that_doesnt_start_is_undone(tmp_path, monkeypatch):
    monkeypatch.setattr(handover, "end", lambda p: p.kill())
    exe = tmp_path / "starglance.exe"
    exe.write_bytes(b"broken beta")
    selfupdate.old_path(exe).write_bytes(b"what worked")
    started = []
    proc = Proc()
    assert put_back(proc, exe, "1.5.0b2", started.append)
    assert proc.killed and exe.read_bytes() == b"what worked"
    assert not selfupdate.old_path(exe).exists()
    assert started == [["--update-failed", "1.5.0b2"]]


def test_putting_back_waits_for_windows_to_let_go(tmp_path, monkeypatch):
    monkeypatch.setattr(handover, "end", lambda p: p.kill())
    monkeypatch.setattr(handover.time, "sleep", lambda _s: None)
    tries = []

    def restore(_exe):
        tries.append(1)
        if len(tries) < 3:
            raise PermissionError("in use")

    monkeypatch.setattr(handover.selfupdate, "restore", restore)
    started = []
    assert put_back(Proc(), tmp_path / "s.exe", "1.5.0b2", started.append) and len(tries) == 3
    monkeypatch.setattr(
        handover.selfupdate, "restore", lambda _e: (_ for _ in ()).throw(PermissionError())
    )
    assert not put_back(Proc(), tmp_path / "s.exe", "1.5.0b2", started.append, tries=2)
    assert len(started) == 1, "nothing is started when the old version couldn't be put back"


@pytest.mark.parametrize(
    ("current", "channel", "stable", "beta", "want"),
    [
        ("1.4.5", "stable", "1.4.6", None, "1.4.6"),
        ("1.4.5", "stable", "1.4.5", None, None),
        ("1.5.0b2", "stable", "1.4.5", None, "1.4.5"),  # the way back
        ("1.5.0b2", "stable", "1.5.0", None, "1.5.0"),
        ("1.4.5", "beta", "1.4.5", "1.5.0b2", "1.5.0b2"),
        ("1.5.0b2", "beta", "1.5.0", "1.5.0b2", "1.5.0"),  # Stable passed it
        ("1.5.0b2", "beta", "1.4.6", "1.5.0b2", None),  # never back by itself
        ("1.4.5", "stable", None, None, None),
    ],
)
def test_what_the_command_installs(current, channel, stable, beta, want):
    assert target(current, channel, stable, beta) == want


def test_the_command_goes_back_to_stable(tmp_path, monkeypatch):
    exe = tmp_path / "starglance.exe"
    exe.write_bytes(b"beta")

    async def latest():
        return "1.4.5"

    async def download(version, dest, progress=None):
        assert version == "1.4.5"
        dest.write_bytes(b"stable")

    monkeypatch.setattr(selfupdate, "latest_release", latest)
    monkeypatch.setattr(selfupdate, "download", download)
    monkeypatch.setattr(selfupdate, "check_signature", lambda new, cur: True)
    said = []
    assert asyncio.run(handover._update(exe, "1.5.0b2", "stable", said.append))
    assert exe.read_bytes() == b"stable"
    assert any("1.5.0 beta 2" in s for s in said)


def test_a_refused_download_changes_nothing(tmp_path, monkeypatch):
    exe = tmp_path / "starglance.exe"
    exe.write_bytes(b"beta")

    async def latest():
        return "1.4.5"

    async def download(version, dest, progress=None):
        dest.write_bytes(b"someone else's")

    def refuse(new, cur):
        raise selfupdate.UpdateError("not signed by us")

    monkeypatch.setattr(selfupdate, "latest_release", latest)
    monkeypatch.setattr(selfupdate, "download", download)
    monkeypatch.setattr(selfupdate, "check_signature", refuse)
    with pytest.raises(selfupdate.UpdateError):
        asyncio.run(handover._update(exe, "1.5.0b2", "stable", str))
    assert exe.read_bytes() == b"beta" and [p.name for p in tmp_path.iterdir()] == [
        "starglance.exe"
    ]


def test_a_downloaded_stable_asks_before_replacing_a_beta(tmp_path, monkeypatch):
    from starglance import install

    here, there = tmp_path / "Downloads" / "starglance.exe", tmp_path / "app" / "starglance.exe"
    for p in (here, there):
        p.parent.mkdir()
    here.write_bytes(b"stable")
    there.write_bytes(b"beta")
    monkeypatch.setattr(install, "wanted", lambda _a: True)
    monkeypatch.setattr(install, "installed_exe", lambda: there)
    monkeypatch.setattr(install, "installed_version", lambda: "99.0.0b1")
    monkeypatch.setattr(install, "__version__", "98.0.0")
    monkeypatch.setattr(install.sys, "executable", str(here))
    monkeypatch.setattr(handover, "stop_others", lambda: None)
    args = SimpleNamespace(open_link=None)
    asked = []
    monkeypatch.setattr(install, "ask", lambda text: asked.append(text) or False)
    selfupdate.save_channel("beta")
    assert not install.over_a_beta(args) and there.read_bytes() == b"beta"
    assert "99.0.0 beta 1" in asked[0] and selfupdate.load_channel() == "beta"
    monkeypatch.setattr(install, "ask", lambda _t: True)
    assert install.over_a_beta(args) and there.read_bytes() == b"stable"
    assert selfupdate.load_channel() == "stable", "or the beta would be offered again at once"
    assert install.plan(here, there, "99.0.0") == "start", "a newer Stable still wins, unasked"


def test_nothing_is_imported_after_the_swap(tmp_path):
    """The packed exe imports from its own file, which is the new version by then: an import
    that comes late fails there, though never from source. So none may be left to come."""
    import subprocess
    import sys

    script = """
import sys, threading, http.server
from pathlib import Path
from starglance import app, handover, selfupdate

class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b'{"mode": "local"}')
    def log_message(self, *a): pass

web = http.server.HTTPServer(("127.0.0.1", 0), Page)
threading.Thread(target=web.serve_forever, daemon=True).start()
port = web.server_address[1]
assert handover.answering(port)  # what load() does

class Proc:
    pid = 0
    code = 1
    def poll(self): return self.code
    def kill(self): pass

before = set(sys.modules)
exe = Path(sys.argv[1]) / "starglance.exe"
exe.write_bytes(b"new")
selfupdate.old_path(exe).write_bytes(b"old")
done = threading.Thread(target=int)
done.start()
assert handover.let_go(done, port)
web.shutdown(); web.server_close()
if sys.platform == "win32":  # Linux keeps a port that had connections for a minute
    assert handover.let_go(done, port)
assert not handover.watch(Proc(), port)
assert handover.put_back(Proc(), exe, "9.9.9", lambda how: None)
late = sorted(set(sys.modules) - before)
assert not late, late
"""
    done = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path)], capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 0, done.stderr
