"""The game's own names in the game's language (decision 376.1): places, ships and the
actions' labels, for the player's own pages to show. Everything kept, sent and compared
stays English, so most of these tests are about what does NOT change.

Made-up names and a made-up game folder only: no game data in the repo."""

from __future__ import annotations

import asyncio
import gzip
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from types import SimpleNamespace

import aiohttp
import pytest
from starglance import actions, bindings, gamelang, places
from starglance import report as report_mod
from starglance.capturefile import read_frames
from starglance.direct import Direct, Overlay
from starglance.gamelog import GameLogTail, LogState, destination_name, parse_line
from starglance.localserver import LocalServer, _Client
from starglance.places import Names
from starglance.recent import RecentBuffer
from starglance.replay import FIXTURES_DIR
from starglance.report import Reports
from starglance.runtime import Pipeline
from starglance.uplink import Uplink

from .test_actions import LABELS, PROFILE, FakeSender
from .test_places import ENTER, LANDING, _p4k

FRENCH = "french_(france)"

ENGLISH = {
    "stanton1_lorville": "Lorville",
    "stanton1": "Hurston",
    "stanton2b": "Daymar",
    "stanton": "Stanton",
    "rr_hur_l1": "HUR-L1 Green Glade Station",
    "stanton1_transfer": "Everus Harbor",
    "stanton1_hurdyn_003": "HDMS-Pinewood",
    "stanton_jumppoint_pyro": "Stanton-Pyro Jump Point",
    "pyro5": "Pyro V",
    # Two keys, one English name, two names in the game's language.
    "stanton1_outpost_a": "Checkpoint",
    "stanton2b_outpost_b": "Checkpoint",
    # Two keys, one English name, one name in the game's language.
    "hurston_law": "Hurston Dynamics",
    "hurston_org": "Hurston Dynamics",
    "vehicle_nameaegs_gladius": "Aegis Gladius",
    "vehicle_nameaegs_gladius_short": "Gladius",
    "vehicle_namegrin_utv": "Greycat UTV",
    "vehicle_nameaegs_avenger_dead": "Advocacy Avenger",
}
"""A game's names by key, as ``places.parse_ini`` keeps them."""

LOCAL = {
    "stanton1_lorville": "Lorville-la-Haute",
    "stanton1": "Hurston IV",
    "stanton": "Stanton (étoile)",
    "rr_hur_l1": "Station du Pré HUR-L1",
    "stanton1_transfer": "Havre d'Everus",
    "stanton1_hurdyn_003": "HDMS-Pinède",
    "stanton_jumppoint_pyro": "Passage Stanton-Pyro",
    "stanton1_outpost_a": "Poste de contrôle A",
    "stanton2b_outpost_b": "Poste de contrôle B",
    "hurston_law": "Dynamiques Hurston",
    "hurston_org": "Dynamiques Hurston",
    "vehicle_nameaegs_gladius": "Aegis Glaive",
    "vehicle_nameaegs_gladius_short": "Glaive",
    "vehicle_nameaegs_avenger_dead": "Vengeur du Bureau",
}
"""The same keys in the game's language: about half, as the game's own files have."""

SECRETS = sorted(set(LOCAL.values()))
"""Every name in the game's language: none may be in anything kept or sent."""


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))


def french() -> Names:
    return Names(dict(ENGLISH), dict(LOCAL), FRENCH)


def none_of(names: list[str], text: str) -> None:
    for name in names:
        assert name not in text, name


# ---------------------------------------------------------------- a stranger's text


def test_a_name_from_the_file_is_made_plain_text():
    clean = gamelang.clean
    assert clean("Lorville <EM4>[BP]*</EM4>") == "Lorville [BP]*", "the game's markup is taken out"
    assert clean("<b>Port</b>\\nEverus") == "Port Everus", "and a line break is a space"
    assert clean("Zone\u00a0d\u2019armistice\u202f: ") == "Zone d\u2019armistice :", (
        "one kind of space"
    )
    assert clean("Port\u202e Everus\u200b\x07") == "Port Everus", "nothing that can't be seen"
    assert clean("x" * 81) == "" and clean("x" * 80), "longer than a name isn't one"
    assert clean("y" * 300, gamelang.MAX_TEXT), "a sentence may be longer"
    assert clean("Welcome %s to ~mission(Location)") == "", "a blank isn't a name"
    assert clean("  ") == ""


# ---------------------------------------------------------------- the table


def test_a_name_is_shown_by_the_key_it_came_from():
    n = french()
    assert n.place("Stanton1_Lorville") == "Lorville", "what's given is the English, as ever"
    assert n.body("Stanton1_Lorville") == "Hurston"
    assert n.shown["Lorville"] == "Lorville-la-Haute" and n.shown["Hurston"] == "Hurston IV"
    assert n.body("OOC_Stanton_2b_Daymar") == "Daymar"
    assert "Daymar" not in n.shown, "a name the language lacks stays English"
    assert n.place("RR_JP_StantonPyro") == "Pyro Gateway"
    assert "Pyro Gateway" not in n.shown, "one Starglance puts together has no key"
    assert n.place("RR_HUR_LEO") == "Everus Harbor" and n.shown["Everus Harbor"] == "Havre d'Everus"
    assert n.place("Stanton1_HurdynMining_HDMSPinewood") == "HDMS-Pinewood", "found by its words"
    assert n.shown["HDMS-Pinewood"] == "HDMS-Pinède"


def test_two_keys_with_one_english_name_go_by_the_key():
    n = french()
    assert n.place("Stanton1_Outpost_A") == "Checkpoint"
    assert n.shown["Checkpoint"] == "Poste de contrôle A"
    assert n.place("Stanton2b_Outpost_B") == "Checkpoint"
    assert n.shown["Checkpoint"] == "Poste de contrôle B", "the one you're at now"
    n.seen("Checkpoint")
    assert n.shown["Checkpoint"] == "Poste de contrôle B", "a name alone never outvotes a key"


def test_two_planets_with_one_english_name_never_set_the_table_flapping():
    # A planet is asked for at every reading: the first to give a name keeps it.
    english = {"stanton5": "Twin", "pyro7": "Twin"}
    n = Names(english, {"stanton5": "Jumeau A", "pyro7": "Jumeau B"}, FRENCH)
    told = []
    n.on_shown = lambda: told.append(n.shown["Twin"])
    for _ in range(5):
        assert n.body("Stanton5_Somewhere") == "Twin" and n.body("OOC_Pyro_7_Twin") == "Twin"
    assert told == ["Jumeau A"]


def test_a_destination_is_shown_by_its_key_too():
    n = french()
    assert destination_name("LOC_RR_S1_L1", n) == "HUR-L1 Green Glade Station"
    assert n.shown["HUR-L1 Green Glade Station"] == "Station du Pré HUR-L1"
    assert destination_name("rs_ext_stan-pyro_jp1", n) == "Stanton-Pyro Jump Point"
    assert n.shown["Stanton-Pyro Jump Point"] == "Passage Stanton-Pyro"
    before = dict(n.shown)
    assert destination_name("hurdyn_cluster_003_sand_red", n) == "Hurston Dynamics cluster 3"
    assert destination_name("navpoint_dynamic", n) == "Nav point"
    assert n.shown == before, "what has no key stays English"
    assert destination_name("LOC_RR_S1_L1") == "HUR-L1", "and without the game's files, as before"


def test_a_name_without_its_key_is_shown_only_where_the_files_leave_no_doubt():
    n = Names(dict(ENGLISH), dict(LOCAL), FRENCH)
    n.shown.clear()
    n.seen("Hurston Dynamics")
    assert n.shown == {"Hurston Dynamics": "Dynamiques Hurston"}, "every key says the same"
    n.seen("Checkpoint")
    assert "Checkpoint" not in n.shown, "two keys, two names: which one isn't known"
    n.seen("Daymar")
    n.seen("Nowhere in the files")
    n.seen(None)
    assert list(n.shown) == ["Hurston Dynamics"]


def test_the_ships_are_shown_by_their_own_keys():
    n = french()
    assert places.ship_names(n) == ["Aegis Gladius", "Greycat UTV"], "the list is the English one"
    assert n.shown == {"Aegis Gladius": "Aegis Glaive"}, "and only ships players fly"
    n.ship("AEGS_Gladius", "Gladius")  # the ship you're in, named from its class
    assert n.shown["Gladius"] == "Glaive", "by its class's short name"
    n.ship("GRIN_UTV", "Utv")
    assert "Utv" not in n.shown, "a language without it"


def test_a_ships_short_name_is_only_taken_like_for_like():
    def shown(english: str, local: str, model: str) -> dict:
        key = "vehicle_namersi_made_up_short"
        n = Names({key: english}, {key: local}, FRENCH)
        n.ship("RSI_Made_Up", model)
        return n.shown

    assert shown("Made Up", "Inventé", "Made Up") == {"Made Up": "Inventé"}
    assert shown("Made UP", "Inventé", "Made Up") == {"Made Up": "Inventé"}, "but for its capitals"
    assert shown("Made U.", "Inventé", "Made Up") == {}, "the name made here isn't the game's"
    assert shown("Made Up", "Made", "Made Up") == {}, "cut short for a narrow screen"
    assert shown("Made Up", "M. Up", "Made Up") == {}, "or abbreviated"
    n = Names({"vehicle_namersi_x_pu_ai_short": "X Pu Ai"}, {"vehicle_namersi_x_pu_ai_short": "Y"})
    n.ship("RSI_X_PU_AI", "X Pu Ai")
    assert n.shown == {}, "not a ship players fly"


def test_the_table_says_when_it_grows_and_never_grows_without_bounds(monkeypatch):
    n = french()
    grew = []
    n.on_shown = lambda: grew.append(len(n.shown))
    n.place("Stanton1_Lorville")
    n.place("Stanton1_Lorville")
    n.body("Stanton1_Lorville")
    n.body("Stanton1_Lorville")
    assert grew == [2, 3], "once for each new name, not at every look"
    monkeypatch.setattr(places, "MAX_SHOWN", 3)
    n.place("RR_HUR_LEO")
    assert "Everus Harbor" not in n.shown and grew == [2, 3]


def test_names_in_english_have_no_table_and_cost_nothing():
    n = Names(dict(ENGLISH))
    told = []
    n.on_shown = lambda: told.append(1)
    n.place("Stanton1_Lorville")
    n.body("Stanton1_Lorville")
    n.seen("Hurston Dynamics")
    n.ship("AEGS_Gladius", "Gladius")
    destination_name("LOC_RR_S1_L1", n)
    assert n.shown == {} and n.language is None and not told and n._texts is None
    assert Names(dict(ENGLISH), {}, FRENCH).language is None, "a language that changes nothing"


# ---------------------------------------------------------------- the game's files


def _ini(words: dict[str, str]) -> bytes:
    return "".join(f"{k}={v}\n" for k, v in words.items()).encode("utf-8-sig")


def _game(tmp_path, cfg: str | None = None, loose: dict[str, str] | None = None, lang=FRENCH):
    game = tmp_path / "LIVE"
    game.mkdir(exist_ok=True)
    if not (game / "Data.p4k").is_file():
        _p4k(
            game / "Data.p4k",
            {
                "Data\\Libs\\Config\\defaultProfile.xml": PROFILE.encode(),
                "Data\\Localization\\english\\global.ini": _ini(ENGLISH) + LABELS.encode(),
                f"Data\\Localization\\{FRENCH}\\global.ini": _ini(LOCAL) + LABELS_FR.encode(),
            },
        )
    if cfg is not None:
        (game / "user.cfg").write_text(cfg, encoding="utf-8")
    if loose is not None:
        folder = game / "data" / "Localization" / lang
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "global.ini").write_bytes(_ini(loose))
    return game


LABELS_FR = """
ui_cg_cockpit=Véhicules - Cockpit
ui_ready=Vol / Systèmes prêts
ui_doors=Ouvrir/Fermer les portes <EM1>(bascule)</EM1>
ui_gear=Landing System (Toggle)
ui_atc=Demander l'atterrissage
ui_boom=Autodestruction
"""
"""The actions' labels in the game's language: some, one the same as the English."""

CFG = f"g_language = {FRENCH}\n"


def kept() -> list[str]:
    return sorted(p.name for p in (Path(paths_home()) / "names").glob("*"))


def paths_home() -> str:
    import os

    return os.environ["STARGLANCE_HOME"]


def test_a_game_in_english_reads_nothing_more_and_keeps_nothing_more(tmp_path, monkeypatch):
    game = _game(tmp_path)
    monkeypatch.setattr(gamelang, "read", lambda *a: pytest.fail("read a language file"))
    monkeypatch.setattr(gamelang, "strings", lambda *a: pytest.fail("read a language file"))
    names = places.load(game)
    assert names.place("Stanton1_Lorville") == "Lorville"
    assert names.local == {} and names.shown == {} and names.language is None
    assert names.source == "" and gamelang.mark(game) == ""
    assert [n.split("-")[0] for n in kept()] == ["names"], "the one file it always kept"
    assert Pipeline().game_names() is None


def test_the_games_own_language_is_read_from_its_archive_and_kept(tmp_path, monkeypatch):
    game = _game(tmp_path, CFG)
    names = places.load(game)
    assert names.language == FRENCH and names.source == gamelang.mark(game) != ""
    assert names.local["stanton1_lorville"] == "Lorville-la-Haute"
    assert "stanton2b" not in names.local, "what the language lacks"
    assert names.place("Stanton1_Lorville") == "Lorville", "the name itself is still English"
    assert [n.split("-")[0] for n in kept()] == ["local", "names"]
    monkeypatch.setattr(places, "p4k_entries", lambda p: pytest.fail("opened the archive again"))
    again = places.load(game)
    assert again.local == names.local


def test_the_players_own_file_wins_and_a_new_one_is_read_again(tmp_path):
    game = _game(tmp_path, CFG, {"stanton1_lorville": "Lorville <EM4>[ville]</EM4>"})
    names = places.load(game)
    assert names.local["stanton1_lorville"] == "Lorville [ville]", "theirs, as plain text"
    assert names.local["stanton1"] == "Hurston IV", "and the game's own for the rest"
    before = names.source
    loose = game / "data" / "Localization" / FRENCH / "global.ini"
    loose.write_bytes(_ini({"stanton1_lorville": "La Ville", "stanton1": "x" * 200}))
    names = places.load(game)
    assert names.source != before and names.local["stanton1_lorville"] == "La Ville"
    assert "stanton1" not in names.local, "too long to be a name: the English one stays"
    assert [n.split("-")[0] for n in kept()] == ["local", "names"], "the old one is gone"


def test_an_english_add_on_gives_only_what_it_rewords(tmp_path, monkeypatch):
    game = _game(tmp_path, None, {**ENGLISH, "stanton1_lorville": "[HUB] Lorville"}, lang="english")
    monkeypatch.setattr(
        places, "p4k_find", lambda p, *names: pytest.fail("nothing of the archive is needed")
    )
    (Path(paths_home()) / "names").mkdir(parents=True)
    cache = places.cache_file(game / "Data.p4k")
    cache.write_bytes(gzip.compress(json.dumps(ENGLISH).encode()))
    names = places.load(game)
    assert names.local == {"stanton1_lorville": "[HUB] Lorville"} and names.language == "english"


def test_a_language_that_cant_be_read_leaves_the_names_english(tmp_path, monkeypatch):
    game = _game(tmp_path, CFG)
    monkeypatch.setattr(gamelang, "read", lambda *a: (_ for _ in ()).throw(OSError("gone")))
    names = places.load(game)
    assert names.place("Stanton1_Lorville") == "Lorville" and names.local == {}
    assert names.source == gamelang.mark(game), "and isn't tried again until it changes"


def test_status_says_the_language_and_whether_a_file_of_yours_is_used(tmp_path):
    game = _game(tmp_path)
    assert gamelang.in_words(game) == "english, no language file of your own"
    game = _game(tmp_path, CFG, {"stanton1": "x"})
    said = gamelang.in_words(game)
    assert said.startswith(f"{FRENCH}, with your own language file (") and "global.ini" in said


# ---------------------------------------------------------------- nothing but a message


def frames(n: int = 120) -> list[tuple[int, dict]]:
    return list(read_frames(FIXTURES_DIR / "cruise-nav-scm.jsonl.gz"))[:n]


def flown(names: Names | None, *, log: bool = True) -> tuple[Pipeline, list[tuple[str, object]]]:
    """A pipeline that has read some frames and landed at Lorville, and all it told."""
    pipeline = Pipeline()
    told: list[tuple[str, object]] = []
    pipeline.subscribe(lambda kind, payload: told.append((kind, payload)))
    if names is not None:
        pipeline.set_names(names)
    for t, raw in frames():
        pipeline.on_frame(raw, t)
        if log and pipeline.latest is not None and not pipeline._log.landing_id:
            pipeline.on_log(ENTER, t)
            pipeline.on_log(LANDING, t)
    return pipeline, told


def test_the_table_is_a_message_of_its_own_and_the_snapshot_stays_english():
    pipeline, told = flown(french())
    snap = pipeline.latest
    assert snap.location.landing == "Lorville" and snap.location.body == "Hurston"
    table = pipeline.game_names()
    assert table["language"] == FRENCH
    assert table["names"]["Lorville"] == "Lorville-la-Haute"
    assert table["names"]["Hurston"] == "Hurston IV"
    assert table["names"]["Aegis Gladius"] == "Aegis Glaive"
    said = [p for kind, p in told if kind == "game_names"]
    assert said[0]["names"] == {"Aegis Gladius": "Aegis Glaive"}, "on being read"
    assert said[-1] == table and 2 <= len(said) <= 4, "then only as it gains a name"
    for kind, payload in told:
        if kind in ("snapshot", "event"):
            none_of(SECRETS, payload.model_dump_json(by_alias=True))
    places_entered = [p for kind, p in told if kind == "event" and p.kind == "place_enter"]
    assert [e.data for e in places_entered] == [{"name": "Lorville"}]


def test_the_ship_youre_in_is_shown_by_its_class():
    theirs = flown(None, log=False)[0].latest.ship
    key = f"vehicle_name{theirs.cls.lower()}_short"
    pipeline, _told = flown(Names({key: theirs.model}, {key: "Nom court"}, FRENCH), log=False)
    ship = pipeline.latest.ship
    assert pipeline.game_names()["names"] == {ship.model: "Nom court"}
    none_of(["Nom court"], pipeline.latest.model_dump_json(by_alias=True))


def test_a_game_in_english_sends_no_table_at_all():
    pipeline, told = flown(Names(dict(ENGLISH)))
    assert pipeline.latest.location.landing == "Lorville"
    assert pipeline.game_names() is None
    assert not [kind for kind, _p in told if kind == "game_names"]
    pipeline, told = flown(None)
    assert pipeline.game_names() is None and "game_names" not in {k for k, _p in told}


def test_going_back_to_english_takes_the_table_away():
    pipeline, told = flown(french())
    pipeline.set_names(Names(dict(ENGLISH)))
    assert told[-1] == ("game_names", {"language": None, "names": {}})
    assert pipeline.game_names() is None
    old = french()
    pipeline.set_names(old)
    pipeline.set_names(french())
    count = len(told)
    old.place("Stanton1_Lorville")
    assert len(told) == count, "names no longer in use say nothing"


def test_star_citizen_50s_own_names_are_shown_where_the_files_have_them():
    hierarchy = [
        {"id": "Stanton", "display_name": "Stanton System"},
        {"id": "Stanton1", "display_name": "Hurston"},
        {"id": "Stanton1_Lorville", "display_name": "Lorville"},
    ]
    state = {
        "location": {"hierarchy": hierarchy, "jurisdiction": {"display_name": "Hurston Dynamics"}}
    }
    names = french()
    out = Overlay(names).location(None, Direct.read({"actor": {"state": state}}), 1)
    assert (out.system, out.body, out.landing) == ("Stanton", "Hurston", "Lorville"), "as sent"
    assert out.jurisdiction == "Hurston Dynamics"
    assert names.shown["Lorville"] == "Lorville-la-Haute", "by its id's key"
    assert names.shown["Hurston"] == "Hurston IV"
    assert names.shown["Stanton"] == "Stanton (étoile)", "by its name, where no key doubts it"
    assert names.shown["Hurston Dynamics"] == "Dynamiques Hurston"
    english = Names(dict(ENGLISH))
    same = Overlay(english).location(None, Direct.read({"actor": {"state": state}}), 1)
    assert same == out and english.shown == {}


def test_the_logs_system_is_shown_by_its_name():
    s = LogState()
    s.names = french()
    s.loc["system"] = "Stanton"
    assert s.location(1, False).system == "Stanton"
    assert s.names.shown["Stanton"] == "Stanton (étoile)"


def test_this_pcs_pages_and_paired_devices_get_it():
    def told(**kw):
        c = _Client(None, **kw)
        c.push("game_names", {"language": FRENCH, "names": {"Lorville": "Lorville-la-Haute"}})
        return [json.loads(m) for m in c.messages]

    message = {"type": "game_names", "language": FRENCH, "names": {"Lorville": "Lorville-la-Haute"}}
    assert told() == [message]
    assert told(remote=True) == [message], "a paired device shows the same cockpit"


def _first_messages(pipeline: Pipeline) -> list[dict]:
    async def go():
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
        await server.start()
        got = []
        try:
            page = f"http://127.0.0.1:{server.port}"
            async with aiohttp.ClientSession() as http, http.ws_connect(f"{page}/ws") as ws:
                while True:
                    msg = json.loads((await asyncio.wait_for(ws.receive(), 5)).data)
                    got.append(msg)
                    if msg["type"] == "snapshot":
                        return got
        finally:
            await server.stop()

    return asyncio.run(go())


def test_a_page_that_connects_gets_the_table_before_its_first_reading():
    pipeline, _told = flown(french())
    got = _first_messages(pipeline)
    kinds = [m["type"] for m in got]
    assert kinds.index("game_names") == len(kinds) - 2 and kinds[-1] == "snapshot"
    table = got[-2]
    assert table["names"]["Lorville"] == "Lorville-la-Haute" and table["language"] == FRENCH
    assert got[-1]["location"]["landing"] == "Lorville", "and the reading is in English"
    history = next(m for m in got if m["type"] == "history")
    none_of(SECRETS, json.dumps(history))


def test_a_page_of_a_game_in_english_gets_none():
    pipeline, _told = flown(Names(dict(ENGLISH)))
    assert "game_names" not in [m["type"] for m in _first_messages(pipeline)]


def test_a_hub_never_hears_of_it():
    pipeline = Pipeline()
    uplink = Uplink(pipeline, "https://fleet.example.org", "token", {"status", "location"})
    table = {"language": FRENCH, "names": dict.fromkeys(ENGLISH.values(), "x")}
    before = {k: repr(v) for k, v in vars(uplink).items()}
    uplink._on_pipeline("game_names", table)
    assert {k: repr(v) for k, v in vars(uplink).items()} == before, "nothing to send, no wake"
    assert not uplink._events and not uplink._wake.is_set() and not any(uplink.sent.values())


def test_nothing_of_it_is_in_the_recent_buffer_or_a_report(tmp_path, monkeypatch):
    game = tmp_path / "LIVE"
    game.mkdir()
    (game / "Game.log").write_text(ENTER + "\n" + LANDING + "\n", encoding="utf-8")
    pipeline = Pipeline()
    reports = Reports(
        pipeline,
        install=SimpleNamespace(game_log=game / "Game.log", channel="LIVE"),
        buffer=RecentBuffer(tmp_path / "recent"),
    )
    pipeline.on_schema(b"protoset-bytes", "reflection")
    pipeline.set_names(french())
    from starglance.runtime import now_ms

    for i, (_t, raw) in enumerate(frames(60)):
        t = now_ms()
        pipeline.on_frame(raw, t)
        if i == 10:
            pipeline.on_log(ENTER, t)
            pipeline.on_log(LANDING, t)
    assert pipeline.game_names()["names"]["Lorville"] == "Lorville-la-Haute"
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    monkeypatch.setattr(report_mod, "downloads_dir", lambda: downloads)
    monkeypatch.setattr(report_mod, "show_in_folder", lambda _p: None)
    preview = asyncio.run(reports.preview({"what": "The names"}))
    assert "Lorville" in json.dumps(preview["texts"]), "the English name is there"
    none_of(SECRETS, json.dumps(preview, ensure_ascii=False))
    saved = Path(reports.save(preview["id"])["path"])
    with zipfile.ZipFile(saved) as z:
        for name in z.namelist():
            data = z.read(name)
            text = (gzip.decompress(data) if name.endswith(".gz") else data).decode(
                "utf-8", "replace"
            )
            none_of(SECRETS, text)
            assert "game_names" not in text
    recent = reports.buffer.read(0, now_ms() + 60_000)
    assert any("frame" in r for r in recent) and any("event" in r for r in recent)
    none_of([*SECRETS, "game_names"], json.dumps(recent, ensure_ascii=False))


def test_a_new_game_session_reads_the_notices_again(tmp_path):
    import threading

    path = tmp_path / "Game.log"
    path.write_text(LANDING + "\n" + ENTER + "\n", encoding="utf-8")
    reads, lines, new = [], [], threading.Event()

    def notices():
        reads.append(1)
        return None

    tail = GameLogTail(path, lambda text, quiet: lines.append(text), new.set, notices=notices)
    tail.POLL_S = 0.02
    tail.start()
    try:
        for _ in range(250):
            if len(lines) == 2:
                break
            new.wait(0.02)
        assert reads == [1] and len(lines) == 2
        path.write_text(LANDING + "\n", encoding="utf-8")  # the game was started again
        assert new.wait(5), "a new session"
        assert reads == [1, 1], "its language is looked at again, then and only then"
    finally:
        tail.stop()
    assert parse_line(LANDING) is not None


# ---------------------------------------------------------------- the actions' labels


def profile(local: dict[str, str] | None = None) -> dict:
    root = ET.fromstring(PROFILE)
    wanted = bindings._labels_wanted(root)
    return bindings.parse_profile(root, bindings.read_labels(LABELS, wanted), local)


def french_labels() -> dict[str, str]:
    wanted = bindings._labels_wanted(ET.fromstring(PROFILE))
    return gamelang.read_keys(LABELS_FR.encode(), frozenset(wanted))


def test_an_action_has_its_label_in_the_games_language_beside_the_english():
    acts = {a["name"]: a for a in profile(french_labels())["actions"]}
    ready = acts["v_flightready"]
    assert ready["label"] == "Flight / Systems Ready", "the English is what everything goes by"
    assert ready["label_local"] == "Vol / Systèmes prêts"
    assert ready["category"] == "Vehicles - Cockpit"
    assert ready["category_local"] == "Véhicules - Cockpit"
    doors = acts["v_toggle_all_doors"]["label_local"]
    assert doors == "Ouvrir/Fermer les portes (bascule)", "as plain text"
    gear = acts["v_toggle_landing_system"]
    assert "label_local" not in gear, "the same as the English: nothing to add"
    assert "category_local" not in gear and "description_local" not in ready


def test_a_game_in_english_keeps_the_file_every_version_wrote():
    plain = profile()
    assert plain == profile({}) and "_local" not in json.dumps(plain)
    b = bindings.Bindings(Path("nowhere"), plain)
    assert b.actions["v_flightready"].label_local == ""


def acting(tmp_path, defaults: dict) -> actions.Actions:
    d = tmp_path / "StarCitizen" / "LIVE"
    b = bindings.Bindings(d, defaults)
    return actions.Actions(
        install_dir=d, sender=FakeSender(), in_front=lambda: None, load=lambda _d: b
    )


def test_the_catalog_has_them_for_this_pcs_pages_and_never_for_a_hub(tmp_path):
    cat = acting(tmp_path, profile(french_labels())).catalog()
    names = {a["name"]: a for a in cat["actions"]}
    assert names["v_flightready"]["label"] == "Flight / Systems Ready"
    assert names["v_flightready"]["label_local"] == "Vol / Systèmes prêts"
    assert names["v_flightready"]["category_local"] == "Véhicules - Cockpit"
    assert "label_local" not in names["v_toggle_landing_system"]
    assert "label_local" not in names["sg_screenshot"], "Starglance's own has none"
    order = [(a["category"].casefold(), a["label"].casefold()) for a in cat["actions"]]
    assert order == sorted(order), "the order is the English one"
    hub = actions.english_only(cat)
    assert hub["report"] == cat["report"] and len(hub["actions"]) == len(cat["actions"])
    none_of(["Vol /", "Véhicules", "_local"], json.dumps(hub, ensure_ascii=False))
    plain = acting(tmp_path, profile()).catalog()
    assert actions.english_only(plain) == plain and "_local" not in json.dumps(plain)


def test_what_a_fleet_is_sent_is_the_english_catalog(tmp_path):
    from starglance.control import AgentControl

    control = AgentControl.__new__(AgentControl)
    control._actions = lambda: acting(tmp_path, profile(french_labels()))
    control.fleet_allows = lambda hub: (True, False)
    for hub in (None, "https://fleet.example.org"):
        info = asyncio.run(control.actions_info(hub))
        assert len(info["catalog"]["actions"]) > 5
        none_of(["Vol /", "Véhicules", "_local"], json.dumps(info, ensure_ascii=False))


def test_the_defaults_are_read_in_the_games_language_and_kept_apart(tmp_path, monkeypatch):
    game = _game(tmp_path)
    plain = bindings.load_defaults(game)
    english_cache = bindings.cache_file(game / "Data.p4k")
    assert english_cache.is_file() and "_local" not in json.dumps(plain)
    assert english_cache.name.count("-") == 2, "the name it always had"

    (game / "user.cfg").write_text(CFG, encoding="utf-8")
    data = bindings.load_defaults(game)
    acts = {a["name"]: a for a in data["actions"]}
    assert acts["v_flightready"]["label_local"] == "Vol / Systèmes prêts"
    assert acts["v_flightready"]["label"] == "Flight / Systems Ready"
    cache = bindings.cache_file(game / "Data.p4k", gamelang.mark(game))
    assert cache.is_file() and FRENCH in cache.name
    monkeypatch.setattr(places, "p4k_entries", lambda p: pytest.fail("opened the archive again"))
    assert bindings.load_defaults(game) == data
    assert bindings.load(game).actions["v_atc_request"].label_local == "Demander l'atterrissage"


def test_the_players_own_file_rewords_a_label(tmp_path):
    game = _game(tmp_path, CFG, {"ui_ready": "Prêt au vol", "ui_boom": "x" * 90})
    acts = {a["name"]: a for a in bindings.load_defaults(game)["actions"]}
    assert acts["v_flightready"]["label_local"] == "Prêt au vol"
    assert acts["v_atc_request"]["label_local"] == "Demander l'atterrissage", "the game's own"
    assert "label_local" not in acts["v_self_destruct"], "too long for a label: English"


def test_labels_that_cant_be_read_in_the_language_are_the_english_ones(tmp_path, monkeypatch):
    game = _game(tmp_path, CFG)
    monkeypatch.setattr(gamelang, "strings", lambda *a: (_ for _ in ()).throw(OSError("gone")))
    data = bindings.load_defaults(game)
    assert data is not None and "_local" not in json.dumps(data)
    assert {a["name"]: a for a in data["actions"]}["v_flightready"]["label"]


def test_the_labels_follow_the_games_language_at_a_new_session_only(tmp_path):
    game = _game(tmp_path)
    loads = []

    def load(d):
        loads.append(gamelang.mark(d))
        return bindings.load(d)

    a = actions.Actions(install_dir=game, sender=FakeSender(), in_front=lambda: None, load=load)
    a.language_again()
    assert loads == [], "nothing is read before somebody asks"
    assert "label_local" not in a.catalog()["actions"][0]
    a.language_again()
    a.check_again()
    assert loads == [""] and a.reads == 0, "the same language: left alone"
    (game / "user.cfg").write_text(CFG, encoding="utf-8")
    a.check_again()
    assert loads == [""], "never on the timer: the game reads its language when it starts"
    a.language_again()
    assert len(loads) == 2 and loads[1].startswith(FRENCH) and a.reads == 1, "pages are told"
    names = {x["name"]: x for x in a.catalog()["actions"]}
    assert names["v_flightready"]["label_local"] == "Vol / Systèmes prêts"
    a.language_again()
    assert len(loads) == 2
