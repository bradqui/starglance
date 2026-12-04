"""The Windows app installing itself (install.py, spec decision 58)."""

import sys
from types import SimpleNamespace

from starglance import install


def _exe(path, content=b"starglance 1.2.4"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def test_where_a_start_goes(tmp_path):
    installed = tmp_path / "Programs" / "Starglance" / "starglance.exe"
    downloaded = _exe(tmp_path / "Downloads" / "starglance.exe")
    # Nothing installed yet: install this one.
    assert install.plan(downloaded, installed, None, "1.2.4") == "install"
    _exe(installed)
    # The installed copy itself: carry on.
    assert install.plan(installed, installed, "1.2.4", "1.2.4") == "here"
    # An older or the same version installed: this one replaces it.
    assert install.plan(downloaded, installed, "1.2.3", "1.2.4") == "install"
    assert install.plan(downloaded, installed, "1.2.4", "1.2.4") == "install"
    # A newer one installed (an old download started again): start the newer one.
    assert install.plan(downloaded, installed, "1.3.0", "1.2.4") == "start"
    # Not knowing the installed version: put this one there.
    assert install.plan(downloaded, installed, None, "1.2.4") == "install"


def test_copying_into_place(tmp_path):
    installed = _exe(tmp_path / "Programs" / "Starglance" / "starglance.exe", b"old")
    downloaded = _exe(tmp_path / "Downloads" / "starglance (1).exe", b"new")
    install.copy_to(downloaded, installed)
    assert installed.read_bytes() == b"new"
    assert downloaded.read_bytes() == b"new", "the original stays until the person says"
    assert not (installed.parent / "starglance.installing.exe").exists()
    fresh = tmp_path / "Elsewhere" / "Programs" / "Starglance" / "starglance.exe"
    install.copy_to(downloaded, fresh)
    assert fresh.read_bytes() == b"new"


def test_only_a_copy_of_itself_is_offered_for_deletion(tmp_path):
    installed = _exe(tmp_path / "Programs" / "Starglance" / "starglance.exe")
    same = _exe(tmp_path / "Downloads" / "starglance (1).exe")
    assert install.leftover(same, installed)
    # Another program, another version, the installed copy itself, or nothing there.
    assert not install.leftover(_exe(tmp_path / "Downloads" / "game.exe"), installed)
    assert not install.leftover(_exe(tmp_path / "Old" / "starglance.exe", b"older"), installed)
    assert not install.leftover(installed, installed)
    assert not install.leftover(tmp_path / "Downloads" / "starglance-gone.exe", installed)


def test_the_downloaded_copy_goes_only_if_the_person_says(tmp_path):
    installed = _exe(tmp_path / "Programs" / "Starglance" / "starglance.exe")
    asked = []
    original = _exe(tmp_path / "Downloads" / "starglance.exe")
    assert not install.offer_cleanup(
        original, installed, question=lambda t: asked.append(t) or False
    )
    assert original.exists()
    assert str(installed.parent) in asked[0] and str(original) in asked[0]
    assert install.offer_cleanup(original, installed, question=lambda t: True)
    assert not original.exists() and installed.exists()
    # Not a copy of itself: never asked.
    other = _exe(tmp_path / "Downloads" / "notes.exe")
    assert not install.offer_cleanup(other, installed, question=lambda t: asked.append(t) or True)
    assert other.exists() and len(asked) == 1


def test_only_the_packaged_windows_app_installs_itself(monkeypatch):
    args = SimpleNamespace(no_install=False, open_link=None)
    assert not install.wanted(args)  # from source
    assert not install.maybe_install(args)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.delenv("STARGLANCE_HOME", raising=False)
    assert install.wanted(args)
    assert not install.wanted(SimpleNamespace(no_install=True, open_link=None))
    monkeypatch.setenv("STARGLANCE_HOME", "portable")
    assert not install.wanted(args), "portable use stays where it is"


def test_uninstall_from_source_does_nothing():
    assert "nothing to uninstall" in install.uninstall(running=lambda: False)
