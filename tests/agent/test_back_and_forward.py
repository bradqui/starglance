"""Going back from a beta, and forward again, loses nothing: what a newer version saved and
this one doesn't know stays in the files as it was."""

import json

from starglance import fleetlink, kept, lanview, paths, words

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


def test_the_apps_language_stays_and_keeps_what_it_doesnt_know(tmp_path, monkeypatch):
    """The language of the app's own menus (spec decision 344.4) is one more key of the
    agent's settings file: a version from before it leaves it alone when it saves a fleet,
    and choosing one keeps everything a newer version wrote there."""
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    lang = tmp_path / "dist" / "lang"
    lang.mkdir(parents=True)
    for tag in ("en", "fr"):
        (lang / f"{tag}.json").write_text("{}")
    monkeypatch.setenv("STARGLANCE_WEB_DIST", str(tmp_path / "dist"))
    file = paths.settings_file()
    newer = {"hub_url": HUB, "new_switch": True}
    file.write_text(json.dumps({"fleets": [newer], "language": "fr", "later": {"a": 1}}))

    s = fleetlink.load_settings()
    s.get(HUB).share["mission"] = False
    fleetlink.save_settings(s)
    saved = json.loads(file.read_text(encoding="utf-8"))
    assert saved["language"] == "fr" and saved["later"] == {"a": 1}
    assert words.chosen() == "fr"

    words.choose("en")
    saved = json.loads(file.read_text(encoding="utf-8"))
    assert saved["language"] == "en" and saved["later"] == {"a": 1}
    assert saved["fleets"][0]["new_switch"] is True and saved["fleets"][0]["hub_url"] == HUB
    words.choose("")
    saved = json.loads(file.read_text(encoding="utf-8"))
    assert "language" not in saved and saved["later"] == {"a": 1} and len(saved["fleets"]) == 1


def test_the_players_own_languages_keep_what_this_version_doesnt_know(tmp_path, monkeypatch):
    """The player's own languages (spec decision 345.2) are a file like their layouts': what
    a newer version wrote beside the list, and in a language, is there after this one saves."""
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    file = kept.languages.file()
    assert file == tmp_path / "languages.json"
    ours = {"id": "g-1", "name": "Ours", "base": "fr", "words": {"kit.done": "Rangé"}}
    newer = {**ours, "id": "g-2", "voice": {"pitch": 2}, "words": {"kit.done": "Fini"}}
    file.write_text(json.dumps({"languages": [ours, newer], "later": {"a": 1}}), encoding="utf-8")

    assert kept.languages.load() == [ours, newer]
    kept.languages.save([newer])  # (the page sends back what it didn't know: own.ts)
    saved = json.loads(file.read_text(encoding="utf-8"))
    assert saved == {"languages": [newer], "later": {"a": 1}}
