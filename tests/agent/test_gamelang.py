"""The game's language (gamelang.py, decision 329.1): a notice the log holds in another
language is turned back into the English one by the game's own keys, and read as before.

The tables here are made up: a few of the game's keys with wording of our own, never the
game's files (they aren't ours to ship)."""

from __future__ import annotations

import pytest
from starglance import gamelang
from starglance.gamelang import Notices, language, loose_file, read_keys
from starglance.gamelog import GameLogTail, parse_line, parse_notification
from starglance.redact import players_in

from .test_gamelog import note
from .test_places import _p4k

ENGLISH = {
    "hud_enter_green_zone": "Entering Armistice Zone - Combat Prohibited",
    "hud_leave_green_zone": "Leaving Armistice Zone - Caution Advised",
    "hud_law_enteredjurisdiction": "Entered %ls Jurisdiction",
    "hud_monitored_space_enter": "Entered Monitored Space",
    "text_hostility_entermonitoredarea": "Entered Monitored Space",
    "hud_monitored_space_leave": "Exited Monitored Space",
    "hud_enter_impounding_zone": "Restricted Area - Vehicles Will Be Impounded",
    "hud_leave_impounding_zone": "Leaving Restricted Area",
    "hud_enter_trespassing_area": "Entering Private Property",
    "notification_calibration_oncalibrationstart_title": (
        "Quantum Travel Calibration Started By ~quantumLink(PlayerName)"
    ),
    "mobiglas_ui_missionevent_activated": "Contract Accepted:  %s",
    "mobiglas_ui_missionevent_complete": "Contract Complete: %s",
    "mobiglas_ui_objectiveevent_activated": "New Objective: %s",
    "text_uec_reward_text": "Awarded %i aUEC",
    "atc_gatewayqueue_end": "Hangar Request Completed",
    "crafting_hud_notification_received_blueprint": "Received Blueprint: %s",
    "hud_actorstatus_injurywarning_severity_injury": "Minor Injury Detected",
    "hud_actorstatus_injurywarning_bodypart_leftarm": "Left arm",
    "hud_actorstatus_injurywarning_hospitallevel_1": "Tier 3 Treatment Required",
    "hints_actorstatusmedbed_title": "Medical Bed",
    "hints_actorstatusmedbedenter": (
        "The bed has restored your health and reset your BDL. Use the "
        "Treatment tab to heal injuries."
    ),
    "hints_quantum_travel_title": "Quantum Travel",
    "hints_quantum_travel2": (
        "Your destination is obstructed and Quantum Travel cannot be initiated."
    ),
    "hints_actorstatusdowned_title": "Incapacitated",
    "comms_local_player_joined_auto": "You have joined %s.",
    "comms_local_player_left": "You have left the %s.",
    "comms_suffix_ship_channel": "channel '%S'",
}
FRENCH = {
    "hud_enter_green_zone": "Zone d'armistice - Combats interdits",
    "hud_leave_green_zone": "Fin de la zone d'armistice - Soyez prudent",
    # another order, and a colon of its own
    "hud_law_enteredjurisdiction": ("Juridiction en vigueur\xa0: %ls"),
    "hud_monitored_space_enter": "CommLink à portée",
    "text_hostility_entermonitoredarea": "CommLink en place",
    "hud_monitored_space_leave": "CommLink hors de portée",
    "hud_enter_impounding_zone": (
        "! FRENCH_(FRANCE) TRANSLATION NOT FOUND FOR LOCID: hud_enter_impounding_zone !"
    ),
    "hud_leave_impounding_zone": "Sortie de la zone interdite",
    "notification_calibration_oncalibrationstart_title": (
        "~quantumLink(PlayerName) a lancé le calibrage quantique"
    ),
    "mobiglas_ui_missionevent_activated": "Contrat accepté\xa0: %s",
    "mobiglas_ui_objectiveevent_activated": "Nouvel objectif\xa0: %s",
    "text_uec_reward_text": "Gain de %i\xa0aUEC",
    "atc_gatewayqueue_end": "Hangar attribué",
    "hud_actorstatus_injurywarning_severity_injury": "Blessure légère repérée",
    "hud_actorstatus_injurywarning_bodypart_leftarm": "Bras gauche",
    # (No French for the treatment tier, the contract's completion or the blueprint: the game
    # shows the English ones.)
    "hints_actorstatusmedbed_title": "Lit de soins",
    "hints_actorstatusmedbedenter": (
        "Lit de soins\\nLe lit vous a rendu la santé et a remis votre N.T.S. à "
        "zéro.\\nL'onglet Traitement soigne vos blessures."
    ),
    "hints_quantum_travel_title": "Voyage quantique",
    "hints_quantum_travel2": (
        "Votre destination est bloquée et le voyage quantique ne peut pas commencer."
    ),
    "hints_actorstatusdowned_title": "À terre",
    "comms_local_player_joined_auto": "Vous avez rejoint le %s.",
    "comms_local_player_left": "Vous avez quitté le %s.",
    "comms_suffix_ship_channel": "canal «\xa0%S\xa0»",
}
fr = Notices(FRENCH, ENGLISH)


@pytest.mark.parametrize(
    ("french", "english"),
    [
        ("Zone d'armistice - Combats interdits: ", "Entering Armistice Zone - Combat Prohibited: "),
        (
            "Fin de la zone d'armistice - Soyez prudent: ",
            "Leaving Armistice Zone - Caution Advised: ",
        ),
        (
            "Juridiction en vigueur\xa0: Hurston Dynamics: ",
            "Entered Hurston Dynamics Jurisdiction: ",
        ),
        ("CommLink à portée: ", "Entered Monitored Space: "),
        ("CommLink en place: ", "Entered Monitored Space: "),
        ("CommLink hors de portée: ", "Exited Monitored Space: "),
        ("Sortie de la zone interdite: ", "Leaving Restricted Area: "),
        (
            "! FRENCH_(FRANCE) TRANSLATION NOT FOUND FOR LOCID: hud_enter_impounding_zone !: ",
            "Restricted Area - Vehicles Will Be Impounded: ",
        ),
        (
            "Wingmate a lancé le calibrage quantique: ",
            "Quantum Travel Calibration Started By Wingmate: ",
        ),
        (
            "Contrat accepté\xa0:  Reprendre la station <EM4>[150 Rep] [BP]*</EM4>: ",
            "Contract Accepted: Reprendre la station <EM4>[150 Rep] [BP]*</EM4>: ",
        ),
        (
            "Nouvel objectif\xa0: Rejoindre le point de rendez-vous: ",
            "New Objective: Rejoindre le point de rendez-vous: ",
        ),
        ("Gain de 12\u202f500\xa0aUEC: ", "Awarded 12500 aUEC: "),
        ("Hangar attribué: ", "Hangar Request Completed: "),
        (
            "Blessure légère repérée - Bras gauche - Tier 3 Treatment Required : ",
            "Minor Injury Detected - Left arm - Tier 3 Treatment Required : ",
        ),
        ("À terre: Demandez de l'aide.", "Incapacitated: Demandez de l'aide."),
        (
            "Vous avez rejoint le canal «\xa0Cutlass Black : Wingmate\xa0».",
            "You have joined channel 'Cutlass Black : Wingmate'.",
        ),
        (
            "Vous avez quitté le canal «\xa0Cutlass Black : Wingmate\xa0».",
            "You have left the channel 'Cutlass Black : Wingmate'.",
        ),
    ],
)
def test_a_notice_in_french_reads_as_the_english_one(french, english):
    assert parse_notification(fr.english(french)) == parse_notification(english)
    assert parse_notification(english) is not None
    assert parse_line(note(french), fr) == parse_line(note(english))
    assert parse_line(note(french)) is None  # which is what happened before


@pytest.mark.parametrize(
    "logged",
    [
        "Lit de soins: Lit de soins Le lit vous a rendu la santé et a remis votre N.T.S. à zéro. "
        "L'onglet Traitement soigne vos blessures.",
        "Lit de soins: Le lit vous a rendu la santé et a remis votre N.T.S. à zéro.",
    ],
)
def test_a_notice_with_a_sentence_under_its_title_is_known_by_both(logged):
    # Some languages' files carry the title as the sentence's first line: either way reads.
    assert parse_notification(fr.english(logged)).kind == "healed"
    blocked = (
        "Voyage quantique: Votre destination est bloquée "
        "et le voyage quantique ne peut pas commencer. "
    )
    assert parse_notification(fr.english(blocked)).kind == "blocked"


def test_what_isnt_one_of_the_games_strings_in_that_language_is_left_alone():
    for text in (
        "Contract Complete: Retake <EM4>[150 Rep]</EM4>: ",  # no French for it: the game's English
        "Entering Armistice Zone - Combat Prohibited: ",
        "Received Blueprint: Karna Rifle: ",
        "Zone d'armistice - Combats interditsX: ",  # not that string, only its start
        "Wingmate vous salue: ",
        "",
    ):
        assert fr.english(text) == text
    assert parse_notification(fr.english("Contract Complete: Retake: ")).kind == "contract_complete"


def test_a_language_that_changes_nothing_needs_nothing():
    assert not Notices(ENGLISH, ENGLISH)
    assert not Notices({}, ENGLISH)
    assert not Notices(FRENCH, {})
    assert fr


def test_an_add_on_in_english_that_rewords_a_notice_is_read_too():
    # A file in the game's folder can redefine any string, in English as well (StarStrings).
    words = Notices({**ENGLISH, "atc_gatewayqueue_end": "Hangar Request Completed [GO]"}, ENGLISH)
    assert (
        parse_notification(words.english("Hangar Request Completed [GO]: ")).kind == "hangar_ready"
    )
    assert (
        parse_notification(words.english("Entering Armistice Zone - Combat Prohibited: ")).kind
        == "armistice"
    )


def test_a_handle_in_a_notice_that_isnt_english_is_found_for_a_report():
    line = note("Vous avez rejoint le canal «\xa0Cutlass Black : Wingmate\xa0».")
    assert players_in([line], "TestPilot") == []  # the gap this closes
    assert players_in([line], "TestPilot", fr) == ["Wingmate"]


# -- which language, and its files


def test_the_games_language_is_what_user_cfg_says(tmp_path):
    assert language(tmp_path) == "english"  # no user.cfg
    cfg = tmp_path / "user.cfg"
    cfg.write_text("r_displayinfo = 1\n", encoding="utf-8")
    assert language(tmp_path) == "english"
    cfg.write_text(
        "g_language = german_(germany)\nG_Language = French_(France)\n", encoding="utf-8"
    )
    assert language(tmp_path) == "french_(france)"  # the last one, as in the game
    cfg.write_text('g_language = "korean_(south_korea)"\n', encoding="utf-8-sig")
    assert language(tmp_path) == "korean_(south_korea)"
    for odd in ("..\\..\\windows", "french/../english", "fr ench", "x" * 5 + ":y"):
        cfg.write_text(f"g_language = {odd}\n", encoding="utf-8")
        assert language(tmp_path) == "english", odd  # only ever a folder's name


def test_the_players_own_file_is_found_however_its_folders_are_spelled(tmp_path):
    assert loose_file(tmp_path, "french_(france)") is None
    folder = tmp_path / "data" / "Localization" / "french_(france)"
    folder.mkdir(parents=True)
    assert loose_file(tmp_path, "french_(france)") is None
    (folder / "global.ini").write_text("x=y\n", encoding="utf-8")
    assert loose_file(tmp_path, "french_(france)") == folder / "global.ini"
    assert loose_file(tmp_path, "english") is None


def test_only_the_strings_starglance_reads_are_kept():
    ini = (
        "hud_enter_green_zone,P=Zone d'armistice\nitem_NameSomething=Un objet\n"
        "HUD_Leave_Green_Zone = Fin de zone \nnot a line\n"
    )
    want = {"hud_enter_green_zone": "Zone d'armistice", "hud_leave_green_zone": "Fin de zone"}
    assert read_keys(ini.encode("utf-8-sig")) == want
    assert read_keys(ini.encode("utf-16")) == want


def _ini(words: dict[str, str]) -> bytes:
    return "".join(f"{k}={v}\n" for k, v in words.items()).encode("utf-8-sig")


def _game(
    tmp_path,
    monkeypatch,
    cfg: str | None,
    loose: dict[str, str] | None = None,
    lang="french_(france)",
):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    game = tmp_path / "LIVE"
    game.mkdir(exist_ok=True)
    _p4k(
        game / "Data.p4k",
        {
            "Data\\Localization\\english\\global.ini": _ini(ENGLISH),
            "Data\\Localization\\french_(france)\\global.ini": _ini(
                {"hud_enter_green_zone": "Zone d'armistice du jeu"}
            ),
        },
    )
    if cfg is not None:
        (game / "user.cfg").write_text(cfg, encoding="utf-8")
    if loose is not None:
        folder = game / "data" / "Localization" / lang
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "global.ini").write_bytes(_ini(loose))
    return game


def test_a_game_in_english_opens_nothing(tmp_path, monkeypatch):
    game = _game(tmp_path, monkeypatch, None)
    monkeypatch.setattr(
        "starglance.places.p4k_entries", lambda p: pytest.fail("opened the archive")
    )
    assert gamelang.load(game) is None
    assert gamelang.load(tmp_path / "nowhere") is None


def test_the_games_own_french_is_read_from_its_archive_and_kept(tmp_path, monkeypatch):
    game = _game(tmp_path, monkeypatch, "g_language = french_(france)\n")
    words = gamelang.load(game)
    assert (
        words.english("Zone d'armistice du jeu: ") == "Entering Armistice Zone - Combat Prohibited:"
    )
    kept = list((tmp_path / "home" / "names").glob("notices-*.json"))
    assert len(kept) == 1
    assert "item_" not in kept[0].read_text(encoding="utf-8")
    monkeypatch.setattr(
        "starglance.places.p4k_entries", lambda p: pytest.fail("opened the archive again")
    )
    assert gamelang.load(game).english("Zone d'armistice du jeu: ").startswith("Entering Armistice")


def test_the_players_own_file_wins_and_a_new_one_is_read_again(tmp_path, monkeypatch):
    game = _game(
        tmp_path,
        monkeypatch,
        "g_language = french_(france)\n",
        {"hud_leave_green_zone": "Fin de zone"},
    )
    words = gamelang.load(game)
    # Its own string, and the game's French for what it doesn't redefine.
    assert words.english("Fin de zone: ").startswith("Leaving Armistice")
    assert words.english("Zone d'armistice du jeu: ").startswith("Entering Armistice")
    loose = game / "data" / "Localization" / "french_(france)" / "global.ini"
    loose.write_bytes(
        _ini(
            {"hud_leave_green_zone": "Vous quittez la zone", "hud_enter_green_zone": "Vous entrez"}
        )
    )
    words = gamelang.load(game)
    assert words.english("Vous entrez: ").startswith("Entering Armistice")
    assert len(list((tmp_path / "home" / "names").glob("notices-*.json"))) == 1


def test_an_english_add_on_is_read_and_one_that_changes_no_notice_is_nothing(tmp_path, monkeypatch):
    game = _game(
        tmp_path,
        monkeypatch,
        None,
        {**ENGLISH, "atc_gatewayqueue_end": "Hangar Ready"},
        lang="english",
    )
    assert gamelang.load(game).english("Hangar Ready: ") == "Hangar Request Completed:"
    game = _game(tmp_path, monkeypatch, None, dict(ENGLISH), lang="english")
    assert gamelang.load(game) is None


def test_a_game_whose_files_cant_be_read_is_read_as_english(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    game = tmp_path / "LIVE"
    game.mkdir()
    (game / "user.cfg").write_text("g_language = french_(france)\n", encoding="utf-8")
    (game / "Data.p4k").write_bytes(b"not an archive")
    assert gamelang.load(game) is None


def test_the_follower_reads_what_the_log_already_holds_by_the_games_language(tmp_path):
    import threading

    path = tmp_path / "Game.log"
    path.write_text(
        note("Zone d'armistice - Combats interdits: ")
        + "\n"
        + note("Entering Armistice Zone - Combat Prohibited: ")
        + "\n",
        encoding="utf-8",
    )
    got, done = [], threading.Event()

    def line(text, quiet):
        got.append(text)
        if len(got) == 2:
            done.set()

    tail = GameLogTail(path, line, notices=lambda: fr)
    tail.start()
    try:
        assert done.wait(5)
    finally:
        tail.stop()
    assert [parse_line(x, fr).kind for x in got] == ["armistice", "armistice"]
