"""What this PC hands its fleets of the player's own layouts and themes (decision 306.1):
nothing until they've answered, only what the answer allows, and never one kept to itself."""

from __future__ import annotations

import json

import pytest
from starglance import fleetlink, kept, lanview, looks

SIDES = {"dark": {}, "light": {}}


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    kept.layouts.save([{"id": "l1", "parts": []}, {"id": "l2", "parts": [], "private": True}])
    kept.themes.save([{"id": "t-1", **SIDES}, {"id": "t-2", **SIDES, "private": True}])
    looks.save_showing({"theme": "t-1", "shows": ["l1"]})
    return tmp_path


def test_nothing_goes_until_they_answer():
    assert looks.for_hub(None) is None
    assert looks.for_hub("off") == {"level": "off"}
    assert looks.for_hub("something newer") == {"level": "off"}


@pytest.mark.parametrize("level", ["me", "fleet", "save"])
def test_one_kept_to_themselves_never_goes(level):
    out = looks.for_hub(level)
    assert out["level"] == level
    assert [one["id"] for one in out["layouts"]] == ["l1"]
    assert [one["id"] for one in out["themes"]] == ["t-1"]
    assert "private" not in json.dumps(out)


def test_a_file_that_cant_be_read_isnt_none(home):
    (home / "layouts.json").unlink()
    (home / "layouts.json").mkdir()
    with pytest.raises(OSError):
        looks.for_hub("fleet")


def test_too_much_leaves_the_last_ones_home_and_never_what_shows():
    big = [{"id": f"l{i}", "parts": [], "x": "y" * 120_000} for i in range(1, 9)]
    kept.layouts.save(big)
    looks.save_showing({"theme": "t-1", "shows": ["l8"]})
    out = looks.for_hub("fleet")
    ids = [one["id"] for one in out["layouts"]]
    assert "l8" in ids and "l1" in ids and "l7" not in ids
    assert len(json.dumps(out, separators=(",", ":"))) <= looks.MAX_BYTES


def test_showing_is_small_and_an_object():
    assert looks.save_showing({"theme": "SL"}) and not looks.save_showing({"theme": "SL"})
    for bad in ([], "x", {"card": "x" * looks.MAX_SHOWING}):
        with pytest.raises(looks.ShowingError):
            looks.save_showing(bad)


def test_the_answer_is_kept_and_goes_with_the_member(monkeypatch):
    first = {"token": "x", "agent_id": 1, "member": {"id": "m1", "name": "Rook"}, "org": "Org"}
    fleet = fleetlink._save_link("https://fleet.example.org", first)
    assert fleet.looks is None, "asked, not assumed"
    settings = fleetlink.load_settings()
    settings.fleets[0].looks = "fleet"
    fleetlink.save_settings(settings)
    assert fleetlink.load_settings().fleets[0].looks == "fleet"
    # Linked again as the same member it stays; as another, they're asked again.
    assert fleetlink._save_link("https://fleet.example.org", first).looks == "fleet"
    other = {**first, "member": {"id": "m2", "name": "Ace"}}
    assert fleetlink._save_link("https://fleet.example.org", other).looks is None


def test_only_this_pc_decides():
    paths = {path for _, path, *_ in lanview.FULL_ROUTES}
    assert not paths & {"/api/agent/looks", "/api/looks/showing", "/api/fleet/looks"}
