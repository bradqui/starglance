"""The blueprints you have (decisions 400.1 to 400.3): what the game's log says, what the player
says, and which recipe each is. Every name here is made up."""

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
from starglance.gamelog import Received
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance.toolhost import ToolHost
from starglance.toolkit import Ask
from starglance.toolstore import ToolStore

from .test_gamelog import note
from .test_tool_contract import new
from .test_tools import T0

THEN = T0 - 60_000
"""When the log says things; the records' clock is at T0."""


def recipe(name: str, metal="Tin", kind="WeaponPersonal", start=False, of=()) -> dict:
    parts = [{"name": "Core", "pick": 1, "of": [{"name": metal, "id": "", "scu": 1, "min": 0}]}]
    how = {"from": list(of), "start": start, "event": False}
    return {"name": name, "kind": [kind, ""], "maker": "", "s": 60, "pick": 1, "parts": parts} | {
        "how": how
    }


RECIPES = {
    "rifle": recipe("Test Rifle"),
    "dusk": recipe("Test Rifle Dusk"),
    "helmet": recipe("Test Helmet", kind="Char_Armor_Helmet"),
    "legs-a": recipe("Test Legs", kind="Char_Armor_Legs"),
    "legs-b": recipe("Test Legs", kind="Char_Armor_Legs"),  # the same again
    "core": recipe("Test Core", kind="PowerPlant"),
    "jet": recipe("Test Core", "Copper", kind="Char_Armor_Torso"),  # another thing, one name
    "lamp": recipe("Test Lamp", kind="Oddity", start=True),
}


class Book:
    """The Ledger's blueprints as a page has them."""

    def __init__(self, read=True) -> None:
        self.tools = new()
        self.c = self.tools.tool("cargo")
        if read:
            self.tools.blueprints.know(RECIPES)

    def do(self, action: str, **body) -> dict:
        return getattr(self.c, f"do_{action}")(Ask({"action": action, **body}, None))

    def log(self, *names: str, t: int = THEN) -> None:
        self.tools.received(*(Received(t + i, n, "Me") for i, n in enumerate(names)))

    @property
    def state(self) -> dict:
        return self.c.state()["blueprints"]

    def have(self) -> list[str]:
        return [b["id"] for b in self.state["have"] if b["by"] != "start"]

    def unsure(self) -> list[tuple]:
        return [(u["name"], [w["id"] for w in u["which"]]) for u in self.state["unsure"]]

    def rows(self) -> int:
        return self.tools.store.db.execute("SELECT COUNT(*) FROM records").fetchone()[0]


@pytest.fixture
def book() -> Book:
    return Book()


def test_a_name_in_the_log_is_the_recipe_of_that_whole_name(book):
    book.log("Test Rifle", "test  helmet ")
    assert book.have() == ["helmet", "rifle"], "and not the rifle in another color"
    by = {b["id"]: b for b in book.state["have"]}
    helmet = by["helmet"]
    assert (helmet["section"], helmet["category"]) == ("Armor", "Helmets")
    assert (helmet["t"], helmet["by"]) == (THEN + 1, "seen")
    assert book.state["read"] and not book.unsure()


def test_reading_the_log_again_changes_nothing_and_the_first_time_stays(book):
    book.log("Test Rifle")
    book.log("Test Rifle")
    assert book.rows() == 1
    book.log("Test Rifle", t=THEN + 5000)  # really got again
    (rifle,) = (b for b in book.state["have"] if b["id"] == "rifle")
    assert rifle["t"] == THEN


def test_everybody_has_the_ones_from_the_start_and_they_arent_kept(book):
    (lamp,) = book.state["have"]
    assert (lamp["id"], lamp["by"], lamp["t"]) == ("lamp", "start", None)
    assert book.tools.blueprints.has("lamp") and book.rows() == 0
    with pytest.raises(ValueError, match="[Aa]lready"):
        book.do("learned", ids=["lamp"])
    with pytest.raises(ValueError, match="No longer in your records"):
        book.do("unlearned", ids=["lamp"])


def test_two_alike_of_one_name_are_one_and_two_that_differ_are_asked_about(book):
    book.log("Test Legs", "Test Core")
    assert book.have() == ["legs-a"] and book.tools.blueprints.has("legs-b")
    assert book.unsure() == [("Test Core", ["core", "jet"])]
    said = book.do("which", name="Test Core", id="jet")
    assert said["said"] == "Test Core blueprint added."
    assert set(book.have()) == {"legs-a", "jet"} and not book.unsure()
    book.log("Test Core", t=book.tools.clock() + 1000)
    assert book.unsure(), "the next one can be the other"
    book.do("undo", rev=book.c.rev)
    assert "jet" not in book.have() and book.unsure()


def test_a_name_the_files_dont_have_is_kept_and_found_once_they_do():
    book = Book(read=False)
    book.log("Test Rifle", "Fusil de test")
    assert not book.state["read"] and len(book.unsure()) == 2
    book.tools.blueprints.know(RECIPES)
    assert book.have() == ["rifle"] and book.unsure() == [("Fusil de test", [])]
    book.do("which", name="Fusil de test", id="helmet")
    assert set(book.have()) == {"rifle", "helmet"}
    book.do("unlearned", ids=["helmet"])
    book.log("Fusil de test", t=book.tools.clock() + 1000)
    assert "helmet" in book.have() and not book.unsure(), "answered once"


def test_one_you_say_you_havent_got_stays_away_until_its_got_again(book):
    book.log("Test Rifle")
    out = book.do("unlearned", ids=["rifle"])
    assert out["said"] == "Test Rifle blueprint removed."
    book.log("Test Rifle")
    book.log("Test Rifle", t=THEN - 9000)  # an older log, read later
    assert not book.have()
    book.log("Test Rifle", t=book.tools.clock() + 1000)
    assert book.have() == ["rifle"]


def test_received_has_every_time_the_log_said_it(book):
    """What the Ledger's page Received lists (decision 493.1)."""

    def rows(since=0):
        found = book.tools.blueprints.received_rows(since)
        return [(r["name"], r["print"]) for r in found["rows"]], found["past"]

    book.log("Test Rifle", "Test Core", "Test Helmet")
    book.do("learned", ids=["dusk"])
    assert rows() == ([("Test Helmet", "helmet"), ("Test Core", None), ("Test Rifle", "rifle")], 0)
    assert rows(THEN + 1)[1] == 1 and len(rows(THEN + 1)[0]) == 2, "the days that are shown"
    book.do("which", name="Test Core", id="jet")
    assert rows()[0][1] == ("Test Core", "jet")
    book.do("unlearned", ids=["rifle"])
    assert [name for name, _ in rows()[0]] == ["Test Helmet", "Test Core"], "it wasn't one"
    for name in ("Test Rifle", "No Such Thing"):
        book.log(name, t=T0)
    assert rows()[0][:2] == [("No Such Thing", None), ("Test Rifle", "rifle")]
    book.do("unlearned", name="No Such Thing")
    assert [name for name, _ in rows()[0]] == ["Test Rifle", "Test Helmet", "Test Core"]
    state = book.c.state()["bought"]["prints"]
    assert set(state["rows"][0]) == {"id", "how", "t", "name", "print"}


def test_an_unknown_name_can_be_let_go(book):
    book.log("Nothing Known")
    book.do("unlearned", name="Nothing Known")
    assert not book.unsure()
    book.do("undo", rev=book.c.rev)
    assert book.unsure() == [("Nothing Known", [])]


def test_many_are_ticked_at_once_and_undone_as_one(book):
    out = book.do("learned", ids=["rifle", "helmet", "legs-b", "legs-a"])
    assert out["said"] == "3 blueprints added."
    assert set(book.have()) == {"rifle", "helmet", "legs-a"}
    assert {b["by"] for b in book.state["have"]} == {"entered", "start"}
    with pytest.raises(ValueError, match="[Aa]lready"):
        book.do("learned", ids=["rifle"])
    book.do("undo", rev=out["undo"])
    assert not book.have() and book.rows() == 0
    for body in ({}, {"ids": ["gone"]}):
        with pytest.raises(ValueError):
            book.do("learned", **body)


def test_they_arent_among_your_things_and_no_session_counts_them(book):
    book.tools.start("mining")
    book.log("Test Rifle")
    sid = book.tools.running
    assert book.c.state()["things"] == []
    assert book.tools.session(sid)["totals"]["lines"] == []
    book.tools.end()
    book.tools.delete(sid)
    assert book.have() == ["rifle"], "earned in a session that's deleted"


def test_the_list_to_tick_from_says_whether_a_source_is_known(book):
    read = []
    desk = SimpleNamespace(recipes=SimpleNamespace(touch=lambda: read.append(1)))
    out = book.c.do_blueprints(Ask({"action": "blueprints"}, desk))
    assert read and out["reads"] and len(out["all"]) == 7
    assert [b["name"] for b in out["all"] if b["source"]] == ["Test Lamp"]
    assert book.c.do_recipe(Ask({"action": "recipe", "id": "legs-b"}))["recipe"]["s"] == 60


def test_what_couldnt_be_written_is_written_later(book, monkeypatch):
    from starglance.toolstore import NOT_NOW, NotNow

    write = ToolStore.write

    def busy(self, *, watching=False):
        raise NotNow.of(NOT_NOW["busy"])  # as the store says it, with its code

    monkeypatch.setattr(ToolStore, "write", busy)
    book.log("Test Rifle")
    assert not book.have()
    monkeypatch.setattr(ToolStore, "write", write)
    book.tools.tick()
    assert book.have() == ["rifle"]


def test_what_the_log_said_before_the_records_were_open_counts():
    async def main():
        pipeline = Pipeline()
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
        pipeline.on_log(note("Received Blueprint: Test Rifle: "), None, True)
        host = ToolHost(server, "LIVE", in_memory=True)
        host.craft(RECIPES)
        await host.open()
        try:
            for action in ("Next", "StartFade", "Remove"):  # the game writes each three times
                pipeline.on_log(note("Received Blueprint: Test Helmet: ", action), None, True)
            state = server.tools.tool("cargo").state()["blueprints"]
            assert {b["id"] for b in state["have"]} == {"rifle", "helmet", "lamp"}
            assert not pipeline.recent, "history isn't news"
            pipeline.on_new_log()
            assert not pipeline.blueprints
        finally:
            await host.close()

    asyncio.run(main())


def test_a_helmet_and_a_torso_piece_by_one_name_are_two_blueprints():
    """Made alike or not (decision 440.1): the log gives a name only, so it's asked which."""
    book = Book(read=False)
    slate = {
        "helm": recipe("Test Slate", kind="Char_Armor_Helmet"),
        "chest": recipe("Test Slate", kind="Char_Armor_Torso"),
    }
    book.tools.blueprints.know({**RECIPES, **slate})
    known = {b["id"]: b for b in book.tools.blueprints.everything()}
    assert [known[i]["category"] for i in slate] == ["Helmets", "Torso"]
    assert known["helm"]["twin"] and known["chest"]["twin"] and "twin" not in known["helmet"]
    assert "legs-b" not in known and "twin" not in known["legs-a"], "the same again"
    book.log("Test Slate")
    assert book.unsure() == [("Test Slate", ["helm", "chest"])] and book.have() == []
    book.do("which", name="Test Slate", id="helm")
    assert book.have() == ["helm"]


# ---------------------------------------------------------------- a blueprint as a line of a list


class Lists(Book):
    """With Requisitions, and no price lists."""

    def __init__(self, read=True) -> None:
        super().__init__(read)
        self.s = self.tools.tool("shopping")

    def ask(self, action: str, **body) -> dict:
        return getattr(self.s, f"do_{action}")(Ask({"action": action, **body}, None))

    def get(self, item: str, **body) -> dict:
        return self.ask("add", item=item, amount=1, way="blueprint", **body)

    @property
    def list(self) -> dict:
        return self.s.state()["lists"][0]


GUILD = [{"by": "Example Guild", "rank": "", "need": 0, "jobs": [], "more": False}]


def test_a_blueprint_on_a_list_is_met_when_its_learned():
    book = Lists()
    out = book.get("rifle", name="Weekend")
    assert out["said"] == "Test Rifle blueprint added to Weekend."
    (line,) = book.list["lines"]
    assert (line["kind"], line["ref"], line["amount"], line["left"]) == ("blueprint", "rifle", 1, 1)
    book.log("Test Rifle")
    assert (book.list["lines"][0]["left"], book.list["met"]) == (0, 1), "it stays, as done"
    book.do("unlearned", ids=["rifle"])
    assert (book.list["lines"][0]["left"], book.list["met"]) == (1, 0), "taken back, open again"
    book.do("learned", ids=["rifle"])
    assert book.list["met"] == 1
    book.s.do_undo(Ask({"action": "undo", "rev": out["undo"]}, None))
    assert book.s.state()["lists"] == []


def test_a_blueprint_line_is_no_line_for_its_item():
    book = Lists()
    lid = book.get("rifle", name="Weekend")["list"]
    with book.tools.store.write() as db:
        book.tools.ledger.add(
            db, "item", "Test Rifle", what_id="uuid:rifle", amount=1, t=T0, source="entered"
        )
    (line,) = book.list["lines"]
    assert (line["have"], line["left"]) == ([], 1), "having the item isn't knowing how"
    assert book.s.wants(("rifle", "Test Rifle"), "count") == []
    for action in ("got", "way", "amount", "crafted", "use"):
        with pytest.raises(ValueError, match="Bad request"):
            book.ask(action, need=line["id"], amount=1)
    assert book.ask("remove", need=line["id"])["said"].startswith("Test Rifle blueprint removed")
    assert book.list["lines"] == [] and book.list["id"] == lid


def test_what_cant_go_on_a_list_as_a_blueprint_says_why():
    book = Lists()
    lid = book.get("legs-b", name="Weekend")["list"]
    book.log("Test Helmet")
    for item, why in [
        ("legs-a", "already on Weekend"),
        ("helmet", "Already added"),
        ("lamp", "Already added"),
        ("nothing", "Blueprint not found"),
    ]:
        with pytest.raises(ValueError, match=why):
            book.get(item, list=lid)
    assert len(book.list["lines"]) == 1


def test_the_plan_says_who_gives_it():
    book = Lists()
    book.tools.blueprints.know({**RECIPES, "bow": recipe("Test Bow", of=GUILD)})
    lid = book.get("bow", name="Weekend")["list"]
    (line,) = book.list["lines"]
    plan = book.ask("plan", list=lid)
    assert plan["gives"] == {line["id"]: {"from": GUILD, "start": False, "event": False}}
    assert (plan["offers"], plan["items"], plan["stops"]) == ({}, {}, 0)
    book.do("learned", ids=["bow"])
    assert book.ask("plan", list=lid)["gives"] == {}


def test_a_crafts_missing_blueprint_is_said_only_when_its_sure():
    book = Lists()
    missing = book.tools.blueprints.missing
    assert missing("rifle", "Test Rifle", "Personal Weapons") == "rifle"
    assert missing("legs-b", "Test Legs", "Legs") == "legs-a"
    assert missing("4711", "test rifle", "Personal Weapons") == "rifle", "a shop's own number"
    assert missing("4711", "Test Core", "Torso") == "jet", "of two by one name, its kind"
    assert missing("4711", "Test Core", "Elsewhere") is None
    assert missing("lamp", "Test Lamp", "") is None, "everybody has it"
    assert missing("4711", "Unheard of", "") is None
    book.log("Test Core", "Test Rifle")
    assert missing("core", "Test Core", "Power Plants") is None, "it may be the one in the log"
    assert missing("rifle", "Test Rifle", "Personal Weapons") is None
    assert Lists(read=False).tools.blueprints.missing("rifle", "Test Rifle", "") is None
