"""The reputation you gained (decisions 401.1 to 401.3): which contracts are over, from the
game's log, and what each gives, from the game's files. Every name here is made up."""

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
from starglance.gamelog import Ended
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance.toolhost import ToolHost
from starglance.toolkit import Ask
from starglance.toolstore import NOT_NOW, NotNow, ToolStore

from .test_gamelog import end_complete, marker, told
from .test_tool_contract import new
from .test_tools import T0

THEN = T0 - 60_000
HAUL, GUARD, BOUNTY, GUILD = "yards/haul", "watch/guard", "watch/bounty", "guild/standing"


def track(by: str, work: str) -> dict:
    ranks = [{"name": "Newcomer", "min": 0}, {"name": "Regular", "min": 500}]
    return {"by": by, "work": work, "ranks": [*ranks, {"name": "Trusted", "min": 2000}]}


def contract(title: str, costs=None, **gives: int) -> dict:
    by = {"haul": HAUL, "guard": GUARD, "bounty": BOUNTY, "guild": GUILD}
    given = {by[k]: n for k, n in gives.items()}
    lost = {by[k]: n for k, n in (costs or {}).items()}
    return {"title": title, "by": "", "gives": given, "costs": lost}


READ = {
    "tracks": {
        HAUL: track("Example Yards", "Hauling"),
        GUARD: track("Example Watch", "Security"),
        BOUNTY: track("Example Watch", "Bounties"),
        GUILD: track("Example Guild", "Standing"),
    },
    "contracts": {
        "c-haul": contract("Haul … to …", haul=150, guild=50),
        "c-big": contract("Big haul", costs={"haul": -40}, haul=400),
        "c-patrol": contract("Patrol", guard=100),
        "c-hunt": contract("Hunt", bounty=100),
        "c-hunt-2": contract("Hunt", bounty=250),
        "c-depot": contract("Clear the depot", guard=150),
        "c-depot-2": contract("Clear the depot", haul=150),
        "c-errand": contract("Errand"),
        "c-any": contract("… …", guard=5),
    },
}


class Book:
    def __init__(self, read=True) -> None:
        self.tools = new()
        self.c = self.tools.tool("cargo")
        if read:
            self.tools.reputation.know(READ)
        self.n = 0

    def do(self, action: str, **body) -> dict:
        return getattr(self.c, f"do_{action}")(Ask({"action": action, **body}, None))

    def over(self, title: str, contract=None, tag=None, how="complete", shared=False, t=None):
        self.n += 1
        tags = (f"{tag} Rep", "BP") if tag else ()
        at = THEN + self.n if t is None else t
        self.tools.over(Ended(at, how, title, tags, contract, shared, None))

    @property
    def state(self) -> dict:
        return self.c.state()["reputation"]

    def gained(self) -> dict[str, int]:
        return {t["id"]: t["gained"] for t in self.state["tracks"]}

    def rows(self) -> int:
        return self.tools.store.db.execute("SELECT COUNT(*) FROM records").fetchone()[0]


@pytest.fixture
def book() -> Book:
    return Book()


def test_a_contract_gives_what_the_files_say_by_its_own_id(book):
    book.over("Whatever the game calls it", "c-haul")
    book.over("Haul Tin to Example Station", "c-haul", tag=150)
    assert book.gained() == {HAUL: 300, GUILD: 100}
    first = book.state["tracks"][0]
    assert (first["by"], first["work"], first["n"]) == ("Example Yards", "Hauling", 2)
    assert [c["t"] for c in first["contracts"]] == [THEN + 2, THEN + 1], "the last first"
    assert book.state["read"] and not book.state["unsure"]


def test_the_last_one_played_is_first(book):
    book.over("Big haul", "c-big")
    book.over("Patrol", "c-patrol")
    assert [t["id"] for t in book.state["tracks"]] == [GUARD, HAUL]


def test_without_an_id_its_the_whole_title(book):
    book.over("  big HAUL ")
    book.over("Haul Tin to Example Station", "an-older-id")
    book.over("Patrol the moon", tag=10)
    assert book.gained() == {HAUL: 550, GUILD: 50}
    (left,) = book.state["unsure"]
    assert (left["title"], left["which"], left["rep"]) == ("Patrol the moon", [], 10)


def test_the_tag_says_which_of_one_title_and_wins_over_the_files(book):
    book.over("Hunt", tag=250)
    assert book.gained() == {BOUNTY: 250}
    book.over("Hunt")  # the least of what it could be
    assert book.gained() == {BOUNTY: 350}
    book.over("Haul Tin to Example Station", "c-haul", tag=175)
    assert book.gained()[HAUL] == 175 and book.gained()[GUILD] == 50


def test_a_title_for_two_factions_is_asked_about_once(book):
    book.over("Clear the depot", tag=150)
    book.over("Clear the depot")
    (one,) = book.state["unsure"]
    assert one["n"] == 2 and {w["id"] for w in one["which"]} == {GUARD, HAUL}
    assert not book.gained()
    with pytest.raises(ValueError, match="Faction not found"):
        book.do("faction", title="Clear the depot", track="gone")
    said = book.do("faction", title="clear the depot", track=GUARD)
    assert said["said"] == "clear the depot: for Example Watch."
    book.over("Clear the depot")
    assert book.gained() == {GUARD: 450} and not book.state["unsure"]
    with pytest.raises(ValueError, match="No longer in your records"):
        book.do("faction", title="Clear the depot", track=HAUL)
    book.do("undo", rev=said["undo"])
    assert book.state["unsure"][0]["n"] == 3


def test_a_title_nobody_knows_can_be_given_one_or_left_out(book):
    book.over("Odd job", tag=30)
    book.over("Odder job", tag=20)
    book.do("faction", title="Odd job", track=BOUNTY)
    out = book.do("faction", title="Odder job")
    assert out["said"] == "Odder job: ignored."
    assert book.gained() == {BOUNTY: 30} and not book.state["unsure"]


def test_one_that_failed_costs_what_the_files_say(book):
    book.over("Big haul", "c-big", how="failed")
    book.over("Patrol", "c-patrol", how="failed")
    book.over("Patrol", "c-patrol", how="abandoned")
    assert book.gained() == {HAUL: -40, GUARD: 0}
    guard = next(t for t in book.state["tracks"] if t["id"] == GUARD)
    assert guard["n"] == 0 and {c["how"] for c in guard["contracts"]} == {"failed", "abandoned"}


def test_one_shared_with_you_is_kept_apart(book):
    book.over("Patrol", "c-patrol", shared=True)
    book.over("Patrol", "c-patrol")
    (guard,) = book.state["tracks"]
    assert (guard["gained"], guard["n"], guard["shared"]) == (100, 1, 100)


def test_reading_the_log_again_changes_nothing(book):
    for _ in range(2):
        book.over("Patrol", "c-patrol", t=THEN)
        book.over("Big haul", "c-big", t=THEN)
    assert book.rows() == 2 and book.gained() == {GUARD: 100, HAUL: 400}


def test_what_has_no_reputation_isnt_kept(book):
    """A player's contract can have their name in its title."""
    book.over("Rescue Wingmate")
    book.over("Errand", "c-errand")
    book.over("Rescue Wingmate", "nobody-knows")
    assert book.rows() == 0 and not book.state["tracks"]


def test_before_the_files_are_read_a_title_is_kept_only_with_its_tag():
    book = Book(read=False)
    book.over("Rescue Wingmate")
    book.over("Rescue Kestrel", "c-errand")
    book.over("Patrol", "c-patrol")
    book.over("Hunt", tag=100)
    titles = {r["what"] for r in book.tools.store.db.execute("SELECT what FROM records")}
    assert titles == {"", "Hunt"} and not book.state["read"]
    events = [tuple(r) for r in book.tools.store.db.execute("SELECT * FROM events")]
    assert "Kestrel" not in str(events)
    assert book.state["waiting"] == 3
    book.tools.reputation.know(READ)
    assert book.gained() == {GUARD: 100, BOUNTY: 100}
    guard = next(t for t in book.state["tracks"] if t["id"] == GUARD)
    assert guard["contracts"][0]["title"] == "Patrol", "the files' own"
    assert not book.state["unsure"]


def test_they_arent_among_your_things_and_no_session_counts_them(book):
    book.tools.start("mining")
    book.over("Patrol", "c-patrol")
    sid = book.tools.running
    assert book.c.state()["things"] == [] and not book.c.state()["blueprints"]["unsure"]
    assert book.tools.session(sid)["totals"]["lines"] == []
    book.tools.end()
    book.tools.delete(sid)
    assert book.gained() == {GUARD: 100}


def test_every_faction_can_be_asked_for_which_reads_the_files(book):
    read = []
    desk = SimpleNamespace(contracts=SimpleNamespace(touch=lambda: read.append(1)))
    out = book.c.do_factions(Ask({"action": "factions"}, desk))
    assert read and out["reads"]
    assert [(f["by"], f["work"]) for f in out["all"]] == [
        ("Example Guild", "Standing"),
        ("Example Watch", "Bounties"),
        ("Example Watch", "Security"),
        ("Example Yards", "Hauling"),
    ]


def standing(book: Book, key: str = HAUL) -> dict | None:
    return next((t["standing"] for t in book.state["tracks"] if t["id"] == key), None)


def test_what_you_gain_since_you_said_your_rank_counts_to_the_next(book):
    book.over("Big haul", "c-big")
    assert standing(book)["guess"]
    out = book.do("rank", track=HAUL, rank=1)
    assert out["said"] == "Example Yards: rank set to Regular."
    at = standing(book)
    assert (at["rank"], at["gained"], at["n"], at["left"]) == (1, 0, 0, 1500)
    later = book.tools.clock()
    book.over("Big haul", "c-big", t=later + 1)
    book.over("Big haul", "c-big", t=later + 2, shared=True)
    book.over("Big haul", "c-big", t=later + 3, how="failed")
    at = standing(book)
    assert (at["gained"], at["n"], at["left"], at["should"]) == (360, 1, 1140, None)
    assert book.gained()[HAUL] == 760, "all there is, whatever the rank"
    book.do("undo", rev=out["undo"])
    assert standing(book)["guess"]


def test_enough_for_the_next_rank_is_asked_about_and_never_set(book):
    book.do("rank", track=HAUL, rank=0)
    later = book.tools.clock()
    for n in range(2):
        book.over("Big haul", "c-big", t=later + n + 1)
    at = standing(book)
    assert (at["rank"], at["left"], at["should"]) == (0, 0, 1)
    for n in range(3):
        book.over("Big haul", "c-big", t=later + n + 5)
    assert standing(book)["should"] == 2, "past one of them"
    book.tools.clock.t += 60_000
    out = book.do("rank", track=HAUL, rank=0)
    assert out["said"] == "Example Yards: Newcomer kept. Progress restarts here."
    at = standing(book)
    assert (at["gained"], at["left"], at["should"]) == (0, 500, None)


def test_until_you_say_its_as_if_your_first_contract_was_here(book):
    """A guess from 0 by the files' ranks, worked out and never recorded (decision 525.1)."""
    book.over("Big haul", "c-big", t=T0 - 90 * 86_400_000)  # one from long ago too
    rows = book.rows()
    at = standing(book)
    assert at["guess"] and not at["typed"] and not at["exact"]
    assert (at["rank"], at["now"], at["left"]) == (0, 400, 100)
    book.over("Haul a to b", "c-haul")
    at = standing(book)
    assert (at["rank"], at["now"], at["left"], at["should"]) == (1, 550, 1450, None), "goes up"
    assert book.rows() == rows + 1, "only the contract"


def test_a_guess_never_stands_in_for_what_you_said(book):
    for _ in range(6):
        book.over("Big haul", "c-big")
    assert standing(book)["rank"] == 2
    out = book.do("rank", track=HAUL, rank=0)
    at = standing(book)
    assert (at["rank"], at["now"], at["guess"]) == (0, 0, False), "lower than the guess"
    book.do("undo", rev=out["undo"])
    book.do("rank", track=HAUL, amount=700)
    assert (standing(book)["now"], standing(book)["typed"]) == (700, True)
    book.do("rank", track=HAUL, rank=None)
    assert standing(book)["guess"]


def test_the_rank_that_was_guessed_keeps_its_count(book):
    book.over("Big haul", "c-big")
    book.over("Haul a to b", "c-haul")
    book.do("rank", track=HAUL, rank=1)
    at = standing(book)
    assert (at["rank"], at["now"], at["guess"]) == (1, 550, False)


def test_nothing_is_guessed_from_nothing(book):
    book.over("Big haul", "c-big", how="failed")
    book.over("Patrol", "c-patrol", shared=True)
    assert standing(book) is None and standing(book, GUARD) is None
    ranks = [{"name": "Known", "min": 1000}]
    tracks = {**READ["tracks"], BOUNTY: {**READ["tracks"][BOUNTY], "ranks": ranks}}
    book.tools.reputation.know({**READ, "tracks": tracks})
    book.over("Hunt", "c-hunt")
    assert standing(book, BOUNTY) is None, "below the lowest rank there is"


def test_the_highest_rank_and_one_below_nothing_have_no_distance(book):
    book.do("rank", track=HAUL, rank=2)
    assert standing(book)["left"] is None and standing(book)["should"] is None
    ranks = [{"name": "Hostile", "min": -500}, *READ["tracks"][HAUL]["ranks"]]
    tracks = {**READ["tracks"], HAUL: {**READ["tracks"][HAUL], "ranks": ranks}}
    book.tools.reputation.know({**READ, "tracks": tracks})
    assert standing(book)["rank"] == 3, "by its name, once the files have another below it"
    book.do("rank", track=HAUL, rank=0)
    book.over("Big haul", "c-big", t=book.tools.clock() + 1)
    assert standing(book)["left"] is None and standing(book)["should"] is None


def test_an_estimate_from_the_bar_stays_one(book):
    """It says the rank and is counted on, and is never called what you know (decision 498.1)."""
    out = book.do("rank", track=HAUL, amount=1240, off=10)
    assert out["said"] == "Example Yards: about 1,240 reputation, Regular."
    at = standing(book)
    assert (at["rank"], at["now"], at["left"], at["off"]) == (1, 1240, 760, 10)
    assert not at["typed"] and not at["exact"]
    later = book.tools.clock()
    book.over("Haul a to b", "c-haul", t=later + 1)
    assert (standing(book)["now"], standing(book)["off"]) == (1390, 10)
    book.do("undo", rev=out["undo"])
    assert standing(book)["guess"]
    book.do("rank", track=HAUL, amount=1300)
    assert (standing(book)["typed"], standing(book)["off"]) == (True, None)
    with pytest.raises(ValueError, match="Bad request"):
        book.do("rank", track=HAUL, amount=1240, off=0)


def test_a_reputation_you_type_says_the_rank_and_is_counted_on(book):
    out = book.do("rank", track=HAUL, amount=1650)
    assert out["said"] == "Example Yards: 1,650 reputation, Regular."
    at = standing(book)
    assert (at["rank"], at["now"], at["left"]) == (1, 1650, 350)
    assert at["typed"] and at["exact"]
    later = book.tools.clock()
    book.over("Haul a to b", "c-haul", t=later + 1)
    at = standing(book)
    assert (at["now"], at["left"], at["should"], at["exact"]) == (1800, 200, None, False)
    book.over("Big haul", "c-big", t=later + 2)
    assert (standing(book)["now"], standing(book)["should"]) == (2200, 2)
    book.tools.clock.t += 60_000
    yes = book.do("rank", track=HAUL, rank=2)
    at = standing(book)
    assert (at["rank"], at["now"], at["typed"]) == (2, 2200, False), "what was counted is kept"
    book.do("undo", rev=yes["undo"])
    assert (standing(book)["rank"], standing(book)["now"]) == (1, 2200)
    book.do("rank", track=HAUL, rank=1)
    at = standing(book)
    assert (at["now"], at["left"], at["should"], at["typed"]) == (1650, 350, None, False), "not yet"
    book.tools.clock.t += 60_000
    book.do("rank", track=HAUL, rank=0)
    assert (standing(book)["now"], standing(book)["left"]) == (0, 500), "another rank wins"


def test_one_shared_with_you_makes_a_typed_one_an_estimate(book):
    book.do("rank", track=HAUL, amount=600)
    book.over("Big haul", "c-big", t=book.tools.clock() + 1, shared=True)
    assert (standing(book)["now"], standing(book)["exact"]) == (600, False)


def shared(book: Book, n: int, t: int, title="Big haul", contract="c-big") -> list[str]:
    """So many shared with you, a second apart; the ids of their records."""
    for i in range(n):
        book.over(title, contract, t=t + i * 1000, shared=True)
    rows = book.tools.reputation.all()
    return [x.row["id"] for x in rows if x.shared and t <= x.row["t"] < t + n * 1000]


def of(book: Book, key: str = HAUL) -> dict:
    return next(t for t in book.state["tracks"] if t["id"] == key)


def test_until_you_say_how_many_you_were_its_from_where_to_where(book):
    """Nobody takes it to be two (decision 529.1)."""
    book.do("rank", track=HAUL, amount=1300)
    ids = shared(book, 2, book.tools.clock() + 1)
    at = standing(book)
    assert (at["rank"], at["now"], at["most"], at["reach"]) == (1, 1300, 2100, 2)
    assert (at["gained"], at["n"], at["should"], at["split"]) == (0, 0, None, False)
    assert of(book)["ask"]["ids"] == ids and of(book)["shared"] == 800
    assert book.state["people"] is None
    book.tools.clock.t += 60_000
    book.do("rank", track=HAUL, amount=1100)
    shared(book, 1, book.tools.clock() + 1)
    at = standing(book)
    assert (at["most"], at["reach"]) == (1500, None), "it can't be the next one yet"


def test_what_is_shared_is_split_evenly_once_you_say_how_many_you_were(book):
    book.do("rank", track=HAUL, amount=1300)
    ids = shared(book, 2, book.tools.clock() + 1)
    assert book.do("shared", ids=ids, people=2)["said"] == "2 contracts: split by 2."
    at = standing(book)
    assert (at["now"], at["gained"], at["n"], at["left"]) == (1700, 400, 2, 300)
    assert at["split"] and not at["exact"] and (at["most"], at["reach"]) == (None, None)
    haul = of(book)
    assert haul["shared"] == 0 and "ask" not in haul and haul["gained"] == 400
    assert [(c["rep"], c["yours"], c["people"]) for c in haul["contracts"]] == [(400, 200, 2)] * 2
    assert book.state["people"] == 2, "what's filled in the next time"
    said = book.do("shared", ids=ids[:1], people=3)
    assert said["said"] == "Big haul: split by 3."
    assert standing(book)["now"] == 1633, "400 by 3 is 133"
    last = book.do("shared", ids=ids[:1])
    assert last["said"] == "Big haul: no longer split."
    at = standing(book)
    assert (at["now"], at["most"]) == (1500, 1900) and of(book)["ask"]["ids"] == ids[:1]
    book.do("undo", rev=last["undo"])
    assert (standing(book)["now"], book.state["people"]) == (1633, 3)


def test_what_you_say_of_your_standing_wins_over_a_split(book):
    book.do("rank", track=HAUL, amount=600)
    later = book.tools.clock()
    ids = shared(book, 2, later + 1)
    book.tools.clock.t += 60_000
    book.do("rank", track=HAUL, amount=1240, off=10)
    at = standing(book)
    assert (at["now"], at["most"], at["gained"]) == (1240, None, 0)
    assert of(book)["shared"] == 0 and "ask" not in of(book), "what they gave is in it"
    book.do("shared", ids=ids, people=2)
    assert standing(book)["now"] == 1240


def test_a_captured_rank_keeps_a_split_that_fits_it(book):
    """The bar wasn't read, so only the rank was set: what's counted is better than its start."""
    for people, now, start in ((2, 2150, False), (None, 2000, True)):
        book.tools.clock.t += 60_000
        book.do("rank", track=HAUL, amount=1750)
        ids = shared(book, 2, book.tools.clock() + 1)
        if people:
            book.do("shared", ids=ids, people=people)
        book.tools.clock.t += 60_000
        book.do("rank", track=HAUL, rank=2)
        at = standing(book)
        assert (at["rank"], at["now"], at["start"]) == (2, now, start)


def test_one_answer_is_for_those_that_ended_together(book):
    start = book.tools.clock() + 1
    first = shared(book, 1, start)
    both = shared(book, 2, start + 3_600_000)
    other = shared(book, 1, start + 3_605_000, "Patrol", "c-patrol")
    assert of(book)["ask"] == {"ids": [*both, *other], "t": start + 3_605_000}
    assert of(book, GUARD)["ask"]["ids"] == [*both, *other], "whichever faction they're for"
    book.do("shared", ids=of(book)["ask"]["ids"], people=4)
    assert of(book)["ask"]["ids"] == first and "ask" not in of(book, GUARD)
    assert book.gained() == {HAUL: 200, GUARD: 25}


def test_your_own_can_be_split_by_hand_and_nobody_asks(book):
    """The log doesn't say that you shared it."""
    book.do("rank", track=HAUL, rank=1)
    book.over("Big haul", "c-big", t=book.tools.clock() + 1)
    (one,) = of(book)["contracts"]
    assert (one["yours"], one["people"]) == (400, None) and "ask" not in of(book)
    book.do("shared", ids=[one["id"]], people=2)
    assert (standing(book)["now"], standing(book)["split"]) == (700, True)
    book.do("shared", ids=[one["id"]], people=None)
    assert (standing(book)["now"], standing(book)["split"]) == (900, False)


def test_a_guess_has_the_split_too(book):
    book.over("Big haul", "c-big")
    ids = shared(book, 1, book.tools.clock() + 1)
    at = standing(book)
    assert at["guess"] and (at["now"], at["most"], at["reach"]) == (400, 800, 1)
    book.do("shared", ids=ids, people=2)
    at = standing(book)
    assert at["guess"] and (at["rank"], at["now"], at["most"]) == (1, 600, None)


def test_a_rank_alone_is_where_it_starts(book):
    book.do("rank", track=HAUL, rank=1)
    assert standing(book)["start"]
    book.do("rank", track=HAUL, amount=700)
    assert not standing(book)["start"]
    book.tools.clock.t += 60_000
    book.over("Big haul", "c-big", t=book.tools.clock())
    book.over("Big haul", "c-big", t=book.tools.clock() + 1)
    book.over("Big haul", "c-big", t=book.tools.clock() + 2)
    book.over("Big haul", "c-big", t=book.tools.clock() + 3)
    book.tools.clock.t += 60_000
    book.do("rank", track=HAUL, rank=2)
    assert standing(book)["now"] == 2300 and not standing(book)["start"], "what was counted"


def test_what_cant_be_split_isnt(book):
    book.over("Big haul", "c-big", how="failed", shared=True)
    assert of(book)["gained"] == -40 and "ask" not in of(book), "a cost is whole"
    (lost,) = of(book)["contracts"]
    (one,) = shared(book, 1, book.tools.clock() + 1)
    for body in ({"ids": []}, {"ids": ["gone"]}, {"ids": [lost["id"]]}):
        with pytest.raises(ValueError, match="No longer in your records"):
            book.do("shared", people=2, **body)
    for people in (0, 1, 2.5, 101, float("nan")):
        with pytest.raises(ValueError, match="whole number from 2 to 100"):
            book.do("shared", ids=[one], people=people)
    with pytest.raises(ValueError, match="No changes"):
        book.do("shared", ids=[one])


def ranked(book: Book, *ranks: tuple[str, int]) -> None:
    """The game was updated, and the haulers' ranks are these."""
    haul = {**READ["tracks"][HAUL], "ranks": [{"name": n, "min": m} for n, m in ranks]}
    book.tools.reputation.know({**READ, "tracks": {**READ["tracks"], HAUL: haul}})


def test_a_reputation_below_nothing_can_be_typed(book):
    ranked(book, ("Hostile", -500), ("Newcomer", 0), ("Regular", 500))
    book.do("rank", track=HAUL, rank=0)
    assert (standing(book)["now"], standing(book)["left"]) == (None, None)
    book.do("rank", track=HAUL, amount=-300)
    at = standing(book)
    assert (at["rank"], at["now"], at["left"]) == (0, -300, 300)
    with pytest.raises(ValueError, match="lowest rank starts at -500"):
        book.do("rank", track=HAUL, amount=-501)


def test_after_an_update_a_typed_one_finds_its_rank_by_the_number(book):
    book.do("rank", track=HAUL, amount=1650)
    book.do("rank", track=GUILD, rank=1)
    ranked(book, ("Newcomer", 0), ("Regular", 300), ("Senior", 1500), ("Trusted", 3000))
    at = standing(book)
    assert (at["rank"], at["now"], at["left"]) == (2, 1650, 1350)
    book.do("rank", track=HAUL, rank=1)
    assert (standing(book)["rank"], standing(book)["now"]) == (1, 300)
    ranked(book, ("Newcomer", 0), ("Regular", 400), ("Trusted", 3000))
    assert (standing(book)["rank"], standing(book)["now"]) == (1, 400), "a rank goes by its name"


def test_what_isnt_a_reputation_isnt_taken(book):
    for amount in (1.5, float("nan"), float("inf"), 10**12, True, "600"):
        with pytest.raises(ValueError):
            book.do("rank", track=HAUL, amount=amount)
    assert standing(book) is None


def test_a_rank_counts_with_no_contract_and_can_be_taken_back(book):
    book.do("rank", track=GUILD, rank=1)
    (guild,) = book.state["tracks"]
    assert (guild["id"], guild["n"], guild["contracts"]) == (GUILD, 0, [])
    assert [r["name"] for r in guild["ranks"]] == ["Newcomer", "Regular", "Trusted"]
    assert book.do("rank", track=GUILD)["said"] == "Example Guild: rank not set."
    assert not book.state["tracks"]
    for body in ({"track": GUILD}, {"track": "gone", "rank": 1}, {"track": GUILD, "rank": 9}):
        with pytest.raises(ValueError):
            book.do("rank", **body)
    with pytest.raises(ValueError, match="Which rank"):
        book.do("rank", track=GUILD, rank=True)


def test_what_couldnt_be_written_is_written_later(book, monkeypatch):
    write = ToolStore.write

    def busy(self, *, watching=False):
        raise NotNow.of(NOT_NOW["busy"])  # as the store says it, with its code

    monkeypatch.setattr(ToolStore, "write", busy)
    book.over("Patrol", "c-patrol")
    assert not book.gained()
    monkeypatch.setattr(ToolStore, "write", write)
    book.tools.tick()
    assert book.gained() == {GUARD: 100}


def test_what_the_log_said_before_the_records_were_open_counts():
    def play(pipeline: Pipeline, mission: str, quiet: bool) -> None:
        said = told("Contract Accepted:  Patrol <EM4>[100 Rep]</EM4>: ", 5, mission)
        for line in (*said, end_complete(mission)):
            pipeline.on_log(line, None, quiet)

    async def main():
        pipeline = Pipeline()
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
        play(pipeline, "1a2b3c4d-0000-4000-8000-000000000001", True)
        host = ToolHost(server, "LIVE", in_memory=True)
        host.offer(READ)
        await host.open()
        try:
            state = server.tools.tool("cargo").state()["reputation"]
            assert [t["gained"] for t in state["tracks"]] == [100]
            other = "1a2b3c4d-0000-4000-8000-000000000002"
            kind = "cccccccc-0000-4000-8000-000000000001"
            host.offer({**READ, "contracts": {kind: contract("Big haul", haul=400)}})
            pipeline.on_log(marker(other, kind), None, False)
            for line in told("Contract Accepted:  Anything: ", 6, other):
                pipeline.on_log(line, None, False)
            pipeline.on_log(end_complete(other), None, False)
            state = server.tools.tool("cargo").state()["reputation"]
            assert {t["id"]: t["gained"] for t in state["tracks"]} == {HAUL: 400}
        finally:
            await host.close()

    asyncio.run(main())
