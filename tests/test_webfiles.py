"""Which file of the page an address names (shared/starglance_shared/webfiles.py)."""

import asyncio
from pathlib import Path

import pytest
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance_shared.webfiles import page_file

# Decoded address paths that name something outside the page's folder. The first ones are
# network paths on Windows: asking whether such a file exists makes Windows connect there.
OUTSIDE = [
    "//files.example.org/share/x.png",
    "/files.example.org/share/x.png",
    "\\\\files.example.org\\share\\x.png",
    "assets/\\\\files.example.org\\share\\x.png",
    "\\\\?\\UNC\\files.example.org\\share\\x.png",
    "/etc/passwd",
    "C:/Windows/win.ini",
    "C:\\Windows\\win.ini",
    "C:win.ini",
    "index.html:stream",
    "../secret.txt",
    "assets/../../secret.txt",
    "..\\secret.txt",
    "index.html\0.png",
]


@pytest.fixture
def web(tmp_path):
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text("index", encoding="utf-8")
    (root / "assets" / "app.js").write_text("app", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    return root


def test_the_pages_own_files_are_found(web):
    assert page_file(web, "index.html") == (web / "index.html").resolve()
    assert page_file(web, "assets/app.js") == (web / "assets" / "app.js").resolve()
    for other in ("", "assets", "assets/", "nothing.js", "join/ABC"):
        assert page_file(web, other) is None, other


@pytest.mark.parametrize("rel", OUTSIDE)
def test_a_path_out_of_the_folder_is_refused_before_the_disk_is_asked(web, monkeypatch, rel):
    def touched(self, *_a, **_k):
        raise AssertionError(f"asked the disk about {self}")

    monkeypatch.setattr(Path, "resolve", touched)
    monkeypatch.setattr(Path, "is_file", touched)
    assert page_file(web, rel) is None


@pytest.mark.parametrize(
    "path",
    [
        "/%5C%5Cfiles.example.org%5Cshare%5Cx.png",
        "///files.example.org/share/x.png",
        "/%2F%2Ffiles.example.org/share/x.png",
    ],
)
def test_a_website_cant_make_the_agent_open_a_network_path(web, monkeypatch, path):
    """As an <img> on any website would ask: no Origin, so it gets as far as the page."""
    asked = []
    for name in ("resolve", "is_file"):
        real = getattr(Path, name)

        def spy(self, *a, _real=real, **k):
            if "files.example.org" in str(self):
                asked.append(str(self))
                return self  # never let it reach the network
            return _real(self, *a, **k)

        monkeypatch.setattr(Path, name, spy)

    async def ask() -> bytes:
        server = LocalServer(Pipeline(), port=0, web_dir=web)
        await server.start()
        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", server.port)
            writer.write(
                f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{server.port}\r\n"
                "Sec-Fetch-Site: cross-site\r\nConnection: close\r\n\r\n".encode()
            )
            answer = await reader.read()
            writer.close()
            return answer
        finally:
            await server.stop()

    answer = asyncio.run(ask())
    assert answer.startswith(b"HTTP/1.1 200") and answer.endswith(b"index")
    assert asked == []
