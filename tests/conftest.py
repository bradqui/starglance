"""Shared by every test."""

import pytest


@pytest.fixture(autouse=True)
def _a_folder_of_its_own(monkeypatch, tmp_path_factory):
    """No test reads or writes the Starglance data of whoever runs it (settings, fleets,
    paired devices), even one that forgets to say where its own go."""
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path_factory.mktemp("starglance-home")))


@pytest.fixture(autouse=True)
def _game50_as_shipped(monkeypatch):
    """Star Citizen 5.0's readings and action API as shipped (on, decision 251.1), whatever
    this machine's environment left."""
    from starglance import game50

    monkeypatch.delenv(game50.ENV, raising=False)


@pytest.fixture(autouse=True)
def _windows_says_no_language(monkeypatch):
    """A box shown before any language is chosen follows Windows' display language (spec
    decision 374.3). Whoever runs the tests may have any: here Windows can't tell, which is
    English, and a test of that rule says what Windows says (tests/agent/test_words.py)."""
    from starglance import words

    monkeypatch.setattr(words, "windows_language", lambda: "")


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "local_session: the cockpit's own check of who is asking is the real one"
    )


@pytest.fixture(autouse=True)
def _a_connected_page(request, monkeypatch):
    """The 127.0.0.1 server answers only pages it connected and whoever holds this PC's key
    (spec decision 101). Tests of everything else talk to it as a connected page would;
    the ones marked ``local_session`` (tests/agent/test_local_session.py) get the check
    as it is."""
    if request.node.get_closest_marker("local_session"):
        return
    from starglance.localserver import LocalServer

    monkeypatch.setattr(LocalServer, "_has_session", lambda self, request: True)
