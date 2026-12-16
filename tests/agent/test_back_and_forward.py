"""Going back from a beta, and forward again, loses nothing: what a newer version saved and
this one doesn't know stays in the files as it was."""

import json

from starglance import fleetlink, lanview, paths

HUB, OTHER = "https://a.example.org", "https://b.example.org"


def test_a_fleets_newer_settings_stay(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    file = paths.settings_file()
    newer = {"hub_url": HUB, "share": {"combat": False, "hologram": False}, "new_switch": True}
    file.write_text(json.dumps({"fleets": [newer, {"hub_url": OTHER, "new_switch": True}]}))
    s = fleetlink.load_settings()
    s.get(HUB).share["mission"] = False
    s.remove(OTHER)
    fleetlink.save_settings(s)
    (saved,) = json.loads(file.read_text(encoding="utf-8"))["fleets"]
    assert saved["new_switch"] is True
    # A category switched off there never comes back on by going back and forth.
    assert saved["share"]["hologram"] is False
    assert saved["share"]["combat"] is False and saved["share"]["mission"] is False
    assert "hologram" not in fleetlink.load_settings().get(HUB).share

    # Left and joined again: nothing of the old link is taken over.
    s = fleetlink.load_settings()
    s.add(OTHER)
    fleetlink.save_settings(s)
    assert "new_switch" not in json.loads(file.read_text(encoding="utf-8"))["fleets"][1]


def test_paired_devices_newer_settings_stay(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    device = {"id": "ab", "name": "Safari on iPad", "key_hash": "x", "paired": 1, "seen": 1}
    file = lanview.settings_file()
    file.write_text(json.dumps({"enabled": True, "later": 5, "devices": [{**device, "mood": 1}]}))
    s = lanview.load_settings()
    s.devices[0].seen = 2
    s.devices.append(lanview.Device(**{**device, "id": "cd"}))
    lanview.save_settings(s)
    saved = json.loads(file.read_text(encoding="utf-8"))
    assert saved["later"] == 5 and saved["devices"][0]["mood"] == 1
    assert saved["devices"][0]["seen"] == 2 and "mood" not in saved["devices"][1]
    s.devices.clear()
    lanview.save_settings(s)
    assert json.loads(file.read_text(encoding="utf-8"))["devices"] == []
