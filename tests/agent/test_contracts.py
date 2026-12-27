"""The game's contracts, from a database made up here (decision 401.1)."""

import pytest
from starglance.contracts import extract

from .gamedb_file import GameDbFile


def ptrs(of: str) -> tuple:
    return ("list", ("pointer", of))


class World(GameDbFile):
    def __init__(self) -> None:
        super().__init__()
        self.said: dict[str, str] = {}
        t = self.type
        t("SReputationStandingParams", {"displayName": "key", "minReputation": "int32"})
        t("Map", {"standings": ("list", ("ref", "SReputationStandingParams"))})
        t("SReputationScopeParams", {"displayName": "key", "standingMap": ("class", "Map")})
        t("SReputationRewardAmount", {"reputationAmount": "int32"})
        t("FactionReputation", {"displayName": "key", "hideInDelpihApp": "bool"})
        t(
            "Amounts",
            {
                "factionReputation": ("ref", "FactionReputation"),
                "reputationScope": ("ref", "SReputationScopeParams"),
                "reward": ("ref", "SReputationRewardAmount"),
            },
        )
        t("Result", {})
        t("Pay", {"missionResults": ("list", "bool"), "money": "int32"}, "Result")
        fields = {
            "missionResults": ("list", "bool"),
            "contractResultReputationAmounts": ptrs("Amounts"),
        }
        t("Reputation", fields, "Result")
        t("Results", {"contractResults": ptrs("Result")})
        t("Said", {"param": "enum", "value": "key"})
        t("Params", {"stringParamOverrides": ("list", ("class", "Said"))})
        t("Sub", {"id": "guid"})
        t(
            "Contract",
            {
                "id": "guid",
                "notForRelease": "bool",
                "workInProgress": "bool",
                "paramOverrides": ("class", "Params"),
                "subContracts": ptrs("Sub"),
                "minStanding": ("ref", "SReputationStandingParams"),
                "maxStanding": ("ref", "SReputationStandingParams"),
                "contractResults": ("class", "Results"),
            },
        )
        t(
            "Handler",
            {
                "notForRelease": "bool",
                "workInProgress": "bool",
                "factionReputation": ("ref", "FactionReputation"),
                "contractParams": ("class", "Params"),
                "contracts": ptrs("Contract"),
                "introContracts": ptrs("Contract"),
            },
        )
        t("ContractGenerator", {"generators": ptrs("Handler")})

    def key(self, text: str) -> str:
        self.said[f"T_{len(self.said)}"] = text
        return f"@T_{len(self.said) - 1}"

    def faction(self, name: str, hidden=False) -> str:
        said = {"displayName": self.key(name), "hideInDelpihApp": hidden}
        return self.record(f"F.{name}", "FactionReputation", said)

    def scope(self, name: str, *ranks: tuple[str, int]) -> tuple[str, list[str]]:
        ids = [
            self.record(
                f"R.{name}.{rank}",
                "SReputationStandingParams",
                {"displayName": self.key(rank), "minReputation": least},
            )
            for rank, least in ranks
        ]
        said = {"displayName": self.key(name), "standingMap": {"standings": ids}}
        return self.record(f"S.{name}", "SReputationScopeParams", said), ids

    def gives(self, *rows: tuple[str, str, int], result: int = 0) -> tuple:
        amounts = [
            {
                "factionReputation": faction,
                "reputationScope": scope,
                "reward": self.record("A", "SReputationRewardAmount", {"reputationAmount": n}),
            }
            for faction, scope, n in rows
        ]
        when = [i == result for i in range(5)]
        return "Reputation", {"missionResults": when, "contractResultReputationAmounts": amounts}

    def text(self, **said: str) -> dict:
        rows = [{"param": k, "value": self.key(v)} for k, v in said.items()]
        return {"stringParamOverrides": rows}

    def read(self) -> dict:
        return extract(self.bytes(), "\n".join(f"{k}={v}" for k, v in self.said.items()))


def cid(n: int) -> str:
    return f"cccccccc-0000-4000-8000-{n:012d}"


@pytest.fixture
def world() -> World:
    return World()


def test_what_a_contract_gives_and_with_whom(world):
    yards, guild = world.faction("Example Yards"), world.faction("Example Guild")
    secret = world.faction("Example Secret", hidden=True)
    haul, ranks = world.scope("Hauling", ("Trusted", 900), ("Newcomer", 0), ("Hostile", -500))
    standing, _ = world.scope("Standing", ("Member", 0), ("Officer", 100))
    liking, _ = world.scope("Liking", ("<= PLACEHOLDER =>", 0), ("<= PLACEHOLDER =>", 50))
    done = world.gives(
        (yards, haul, 150), (guild, standing, 50), (yards, liking, 25), (secret, haul, 5)
    )
    job = {
        "id": cid(1),
        "paramOverrides": world.text(Title="Haul ~mission(Cargo) to ~mission(Place)"),
        "subContracts": [{"id": cid(2)}],
        "minStanding": ranks[0],
        "contractResults": {
            "contractResults": [
                ("Pay", {"missionResults": [True], "money": 5}),
                None,
                done,
                world.gives((yards, haul, -40), result=2),
            ]
        },
    }
    plain = {"id": cid(3), "contractResults": {"contractResults": [("Pay", {"money": 5})]}}
    hidden = {**job, "id": cid(4), "notForRelease": True, "subContracts": []}
    usual = world.text(Title="The usual", Contractor="Somebody else")
    generators = [
        {"factionReputation": yards, "contractParams": usual, "contracts": [job, hidden, plain]},
        None,
        {"workInProgress": True, "contracts": [{**plain, "id": cid(5)}]},
    ]
    world.record("Jobs", "ContractGenerator", {"generators": generators})
    read = world.read()
    hauling, guilds = f"{yards}/{haul}", f"{guild}/{standing}"
    assert read["tracks"] == {
        hauling: {
            "by": "Example Yards",
            "work": "Hauling",
            "ranks": [
                {"name": "Hostile", "min": -500},
                {"name": "Newcomer", "min": 0},
                {"name": "Trusted", "min": 900},
            ],
        },
        guilds: {
            "by": "Example Guild",
            "work": "Standing",
            "ranks": [{"name": "Member", "min": 0}, {"name": "Officer", "min": 100}],
        },
    }, "not what's hidden, nor what has no named ranks"
    one = read["contracts"][cid(1)]
    assert one == {
        "title": "Haul … to …",
        "by": "Example Yards",
        "gives": {hauling: 150, guilds: 50},
        "costs": {hauling: -40},
        "from": {"track": hauling, "rank": 2},
        "to": None,
    }
    assert read["contracts"][cid(2)] == one, "a form of it"
    assert set(read["contracts"]) == {cid(1), cid(2), cid(3)}
    assert read["contracts"][cid(3)]["title"] == "The usual"
    assert not read["contracts"][cid(3)]["gives"]


def test_the_giver_is_named_when_theres_no_faction(world):
    job = {"id": cid(1), "paramOverrides": world.text(Contractor="Example Rescue")}
    world.record("Jobs", "ContractGenerator", {"generators": [{"contracts": [job]}]})
    read = world.read()
    assert read["contracts"][cid(1)]["by"] == "Example Rescue" and read["left"] == 1
