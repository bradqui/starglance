"""The page has the words for what the agent and the hub say in English as data (spec
decision 374.4).

Some of what a player reads isn't an error with a code but a table's sentence, sent with an
id beside it: how an action went (``actions.MESSAGES`` by status, and the three a hub
answers itself), what each sharing category is (``control.SHARE_LABEL`` and ``SHARE_HELP``
by category), the note after switching telemetry on, the name of Starglance's own action.
The page says each by that id, from a key of its language files, and falls back to what
came. So the English file is held to the tables here, as ``test_error_words.py`` holds it
to the codes:

- every sentence has its key, so nothing is left in English by an oversight;
- the key's English is the sentence, word for word, so a page nobody chose a language for
  reads exactly as before;
- every such key has a sentence behind it, so no translator is given one nothing says;
- French has each of them.

And two things the agent names in English with nothing beside them, which the page tells by
their exact text: who did it when it wasn't a player (from an agent that sends no kind) and
a quantum destination the game has no name for.
"""

from __future__ import annotations

import json
from pathlib import Path

from starglance import actions, control, direct, gamelog, switch
from starglance_hub import app as hub_app
from starglance_shared import SHARE_CATEGORIES

from tests.test_error_words import as_message

ROOT = Path(__file__).parents[1]
PREFIXES = ("act.status.", "act.hub.", "agent.share.", "agent.restart.", "actinfo.own.")
"""Keys that are a table's sentence, and nothing else."""
LANG = ROOT / "web" / "src" / "lang"
FORMAT = ROOT / "web" / "src" / "lib" / "format.ts"


def words(tag: str = "en") -> dict[str, str]:
    return json.loads((LANG / f"{tag}.json").read_text(encoding="utf-8"))


def under(prefix: str) -> dict[str, str]:
    """The English keys that start with ``prefix``, by what follows it."""
    return {k[len(prefix) :]: text for k, text in words().items() if k.startswith(prefix)}


def expected() -> dict[str, str]:
    """Every key these tables stand behind, with the sentence it must be."""
    out = {f"act.status.{status}": text for status, text in actions.MESSAGES.items() if text}
    out |= {f"act.hub.{status}": text for status, text in hub_app.ACTION_MESSAGES.items()}
    out |= {f"agent.share.{c}.label": control.SHARE_LABEL[c] for c in SHARE_CATEGORIES}
    out |= {f"agent.share.{c}.hint": control.SHARE_HELP[c] for c in SHARE_CATEGORIES}
    out["agent.restart.note"] = switch.RESTART_NOTE
    out |= {f"actinfo.own.{name}.label": a.label for name, a in actions.OWN.items()}
    return out


def test_the_english_is_the_sentence() -> None:
    english = words()
    assert len(expected()) > 40
    missing = sorted(set(expected()) - set(english))
    assert not missing, f"add these to web/src/lang/en.json, the sentence as the English: {missing}"
    wrong = {
        key: {"sent": text, "en.json": english[key]}
        for key, text in expected().items()
        if english[key] != as_message(text)
    }
    assert not wrong, f"the page's English differs from what the agent or the hub sends: {wrong}"


def test_every_key_has_a_sentence() -> None:
    have = {key for key in words() if key.startswith(PREFIXES)}
    extra = sorted(have - set(expected()))
    assert not extra, f"nothing sends these: take them out of every language's file: {extra}"


def test_french_has_each() -> None:
    french = words("fr")
    assert not sorted(set(expected()) - set(french))


def test_a_status_is_a_key_s_last_part() -> None:
    """The page builds the key from the status as it came, so a status is lowercase letters,
    digits and underscores, and the action's key is the only value a sentence takes."""
    for status, text in (actions.MESSAGES | hub_app.ACTION_MESSAGES).items():
        assert status.isascii() and status.replace("_", "").isalnum() and status.islower(), status
        assert text.replace("{keys}", "").count("{") == 0, status


def test_the_hub_s_own_are_the_ones_the_page_takes_for_its_own() -> None:
    """Through a hub the page reads "offline" and "timeout" as the hub's, and "too fast" by
    the 429 it came with (``web/src/lib/actions/status.ts``)."""
    assert set(hub_app.ACTION_MESSAGES) == {"offline", "too_fast", "timeout"}
    assert "timeout" not in actions.MESSAGES


def test_what_locks() -> None:
    """Why somebody may not use Actions, and what each sharing switch sends, are worded by a
    supplied language only (decision 345.1)."""
    notes = json.loads((LANG / "notes.json").read_text(encoding="utf-8"))
    locked = {key for key, note in notes.items() if note.get("locked")}
    refusals = ("paused", "device_off", "guarded", "not_secure", "fleet_off", "fleet_guarded")
    for status in (*refusals, "not_granted"):
        assert f"act.status.{status}" in locked, status
    for c in SHARE_CATEGORIES:
        assert {f"agent.share.{c}.label", f"agent.share.{c}.hint"} <= locked, c


def test_who_did_it_has_its_words() -> None:
    """``by_kind`` and ``target_kind`` say what isn't a player; the page has a sentence for
    each kind in every event that names one, and knows the words an agent without the
    kinds sends."""
    assert set(gamelog.WHO) == {"npc", "turret", "unknown"}
    page = FORMAT.read_text(encoding="utf-8")
    for kind, said in gamelog.WHO.items():
        assert gamelog.who_kind({"npc": "NPC_x", "turret": "PDC", "unknown": ""}[kind]) == kind
        assert f'"{said}": "{kind}"' in page or f'{said}: "{kind}"' in page, said
    for key, text in under("event.by.").items():
        assert key in ("kill", "vehicle_destroyed", "ship_lost", "death")
        # (Each wording, as English always read: the event's sentence with the agent's words.)
        assert all(f"{said}}}" in text for said in gamelog.WHO.values()), key
    assert len(under("event.by.")) == 4


def test_the_made_up_destinations_have_their_words() -> None:
    made_up = [*gamelog._PLAIN.values(), direct.UNNAMED]
    assert sorted(under("place.route.name.").values()) == sorted(made_up)
    page = FORMAT.read_text(encoding="utf-8")
    for name in made_up:
        assert f'"{name}": "place.route.name.' in page, name
