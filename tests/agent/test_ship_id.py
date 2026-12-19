"""Which ship, when the game only says which model (Star Citizen 5.0; decision 257.1)."""

from __future__ import annotations

from pathlib import Path

from starglance.gamelog import LogState, parse_line, private
from starglance.replay import Recording
from starglance.runtime import Pipeline
from starglance_shared.shipid import has_entity, is_made, ship_words, whole_id

REAL = Path(__file__).parents[2] / "fixtures" / "5.0"
TS = "<2026-12-19T01:02:03.004Z> "
F8C = {"ship_id": "ANVL_Lightning_F8C", "cls": "ANVL_Lightning_F8C", "model": "Lightning F8C"}
LOGIN = (
    f"{TS}[Notice] <AccountLoginCharacterStatus_Character> Character: createdAt 1 - updatedAt 2 "
    "- geid 880000000001 - accountId 42 - name TestPilot - state STATE_CURRENT [Login]"
)


def channel(owner: str, ship: str = "Anvil F8C Lightning") -> dict:
    return {"ship": ship, "owner": owner, "since": 1}


def test_the_games_own_id_is_kept():
    given = "ORIG_m80_944712252115"
    assert whole_id(given, "ORIG_m80", "M80", me="Rook", aboard=channel("Ace")) == given


def test_two_people_in_one_model_are_two_ships_and_one_crew_is_one():
    rook = whole_id(**F8C, me="Rook", aboard=channel("Rook"), shard="s1")
    ace = whole_id(**F8C, me="Ace", aboard=channel("Ace"), shard="s1")
    assert rook != ace
    crew = whole_id(**F8C, me="Kestrel", aboard=channel("ROOK"), shard="s1")
    assert crew == rook, "aboard Rook's: the owner's ship, however the name is written"
    assert whole_id(**F8C, me="Rook", shard="s1") == rook, "no channel yet: your own"
    assert whole_id(**F8C, me="Rook", aboard=channel("Rook"), shard="s2") != rook
    stale = whole_id(**F8C, me="Rook", aboard=channel("Ace", "RSI Galaxy"), shard="s1")
    assert stale == rook, "a channel of another ship says nothing about this one"


def test_a_made_id_reads_like_the_games():
    made = whole_id(**F8C, me="Rook")
    assert made.startswith("ANVL_Lightning_F8C_0") and has_entity(made) and is_made(made)
    assert "Rook" not in made and not is_made("ORIG_m80_944712252115")
    assert ship_words("Constellation Mk5 Centaurus") <= ship_words(
        "RSI Constellation Mk V Centaurus"
    )


def test_a_real_50_session_has_one_ship_from_seat_to_channel():
    """The seat comes before the channel's notice: the id may settle then, but it's still
    the ship you're in, so no change of ship is announced."""
    rec = Recording.load([REAL / "ship-power-modes.jsonl.gz"])
    p, ids, kinds = Pipeline(), [], []
    p.subscribe(lambda kind, e: kinds.append(e.kind) if kind == "event" else None)
    for i in range(len(rec.positions)):
        t = int(rec.positions[i] * 1000)
        for line, quiet in rec.logs.get(i, []):
            p.on_log(line, t, quiet)
        p.on_frame(rec.decode(i), t)
        if p.latest and p.latest.ship:
            ids.append(p.latest.ship.id)
    assert ids and all(is_made(i) and i.startswith("ANVL_Lightning_F8C_") for i in ids)
    assert len(set(ids)) <= 2 and "ship_change" not in kinds and "mode_change" in kinds


def lost(cls: str, owner: str, driver: str) -> str:
    return (
        f"{TS}[Notice] <Vehicle Destroyed> Vehicle '{cls}_901777103633' [901777103633] class "
        f"'{cls}' (owner player [{owner}], driver [{driver}]) destroyed: reason [Combat] level "
        "[0] -> [2] flags [4066] killer 'Wingmate' [880000000009] authority [0] [Vehicle]"
    )


def test_your_own_loss_is_told_by_your_player_id():
    me, other = "880000000001", "880000000002"
    s = LogState()

    def kinds(line: str) -> list[str]:
        ev = parse_line(line)
        assert ev is not None
        return [e.kind for e in s.on_log(ev, 1, "ANVL_Lightning_F8C_00000000000001", F8C["cls"])]

    assert kinds(lost("ANVL_Lightning_F8C", me, me)) == ["vehicle_destroyed"], "not known yet"
    assert kinds(LOGIN) == [] and s.player_id == me
    assert kinds(lost("ANVL_Lightning_F8C", me, "0")) == ["ship_lost"], "yours, already out of it"
    assert kinds(lost("RSI_Galaxy", other, me)) == ["ship_lost"], "someone's, you at the controls"
    assert kinds(lost("RSI_Galaxy", me, "0")) == ["vehicle_destroyed"], "a parked one of yours"
    assert kinds(lost("ANVL_Lightning_F8C", other, other)) == ["vehicle_destroyed"]
    assert s.session.ships_lost == 2


def test_the_line_with_your_account_is_never_kept():
    assert private(LOGIN) and not private(lost("RSI_Galaxy", "0", "0"))
    p, seen = Pipeline(), []
    p._record = lambda rec, t=None: seen.append(rec)  # type: ignore[method-assign]
    p.on_log(LOGIN, 1)
    p.on_log(lost("RSI_Galaxy", "0", "0"), 2)
    logs = [r["log"] for r in seen if "log" in r]
    assert len(logs) == 1 and "accountId" not in str(seen)
