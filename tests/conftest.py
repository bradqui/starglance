"""Shared by every test."""

import pytest


@pytest.fixture(autouse=True)
def _game50_as_shipped(monkeypatch):
    """Star Citizen 5.0's readings and action API are off unless a test switches them on
    (decision 90), whatever this machine's environment or an earlier test left."""
    from starglance import game50

    monkeypatch.delenv(game50.ENV, raising=False)
    monkeypatch.setattr(game50, "_saved", None)
