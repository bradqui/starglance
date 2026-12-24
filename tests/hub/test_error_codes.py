"""Every error the hub gives has a code beside its English (spec decision 331.1).

The hub's source is read for every place an error is made, so one no test reaches is held
too: each has a literal code of the right shape, no code is the start of another, a code
has one sentence and a sentence one code, and every field a sentence names is given as a
value. The whole list is ``hub/starglance_hub/error_codes.json``, ``{code: template}``,
which this test holds equal to the source; a page's language file is held to that file.

After adding or changing an error, write the file again and look at what changed::

    uv run python -m tests.hub.test_error_codes

A code that a release has had is never renamed: a line that changes its code in that file
is a rename, and wants a reason a reviewer accepts.
"""

from __future__ import annotations

import ast
import asyncio
import importlib
import json
import pkgutil
import re
from dataclasses import dataclass
from pathlib import Path
from string import Formatter

import aiohttp
import pytest
import starglance_hub
from aiohttp.test_utils import TestServer
from starglance_hub import errors, ops
from starglance_hub.fleet import ProtocolError
from starglance_hub.looks import LookError
from starglance_hub.ops import OpError

from .test_fleetyards import FakeFleetYards, call
from .test_hub import agent_socket, browser, link_agent, post, running_hub, sign_in, until

HUB = Path(starglance_hub.__file__).parent
CATALOG = HUB / "error_codes.json"

MAKERS: dict[str, tuple[int, tuple[str, ...]]] = {
    # What makes an error: where its sentence is among the arguments (its code follows),
    # and the keywords that aren't values for the sentence.
    "said": (0, ()),
    "_json_error": (1, ()),
    "Coded": (0, ()),
    "OpError": (1, ()),
    "ProtocolError": (0, ("code", "fatal")),
    "FleetYardsError": (0, ()),
    "BadReport": (0, ()),
    "LookError": (0, ()),
    "NoAdminLeft": (0, ()),
    "CsrError": (0, ()),
}

SAME_CODE: dict[str, str] = {}
"""Codes that may have two English sentences, each with why. None so far: where two
sentences said nearly the same (``membership suspended`` from a PC's key, ``Your membership
is suspended.`` to the person), each got its own code."""

NOT_A_SENTENCE = {
    "{detail}": "what a library said, passed on as it is where the hub has always answered "
    "with just that (bad JSON on the agents' socket, a rank's key Python can't read): each "
    "place has its own code, so a language can say what it was that couldn't be read",
}
"""Templates that are only a value. The rule that a sentence has one code isn't for them."""

PASSED_ON = {
    # A dict with an "error" that isn't made here: where, the value, and why it's fine.
    ("app.py", 'cache.get("error")'): "FleetYards' status: the sentence kept in the cache, "
    "with error_code and error_values kept beside it",
    ("fleetyards.py", 'cache.get("error")'): "the same, for the Hangar",
    ("fleetyards.py", 'told.get("error")'): "what the cache keeps, from an error's own said",
}

PLAIN_TEXT = {
    # Answers that aren't JSON, so have nowhere to carry a code: where, and why.
    ("app.py", "json.dumps(body)"): "_answer itself: the JSON of an error that has its code",
    ("app.py", '"<h1>Starglance hub</h1><p>The web UI isn\'t built.</p>"'): "a hub without "
    "its page: for whoever set it up",
    ("auth.py", 'f"Discord refused the sign-in ({resp.status})."'): "a browser on its way "
    "back from Discord, where the hub's own message pages are HTML too",
    ("auth.py", 'f"Discord didn\'t answer ({resp.status})."'): "the same",
    ("auth.py", '"Discord sign-in isn\'t set up on this hub."'): "the same",
    ("auth.py", "html"): "the hub's message pages (sign-in), which are HTML",
    ("names/service.py", '"Expected JSON."'): "the name service's plain 400, read by the "
    "app as a failure whatever it says",
    ("names/service.py", '"Expected a JSON object."'): "the same",
}


@dataclass(frozen=True)
class Site:
    """One place an error is made."""

    where: str
    template: str
    code: str
    values: tuple[str, ...]


def sources() -> dict[str, ast.Module]:
    """The hub's modules, parsed; errors.py aside, which is the mechanism itself."""
    out = {}
    for path in sorted(HUB.rglob("*.py")):
        name = path.relative_to(HUB).as_posix()
        if name != "errors.py":
            out[name] = ast.parse(path.read_text(encoding="utf-8"), filename=name)
    return out


def constants(trees: dict[str, ast.Module]) -> dict[str, str]:
    """Sentences kept under a name at the top of a module (``FROM_DEVICE``), by that name."""
    found: dict[str, str] = {}
    for tree in trees.values():
        for node in tree.body:
            if (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)
            ):
                found[node.targets[0].id] = node.value.value
    return found


def _name(func: ast.expr) -> str | None:
    if isinstance(func, ast.Name):
        return func.id
    return func.attr if isinstance(func, ast.Attribute) else None


def _calls(tree: ast.Module):
    """Every call in a module, but those inside a maker's own definition (``_json_error``
    hands its arguments to ``said``: that's the mechanism, not an error being made)."""

    def walk(node: ast.AST):
        for child in ast.iter_child_nodes(node):
            if (
                isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
                and child.name in MAKERS
            ):
                continue
            if isinstance(child, ast.Call):
                yield child
            yield from walk(child)

    yield from walk(tree)


def _template_problems(template: str) -> list[str]:
    """A template takes named fields and nothing else: no ``{0}``, no ``{x!r}`` or
    ``{x:>4}``, no doubled braces, so any language's page can fill it in."""
    if "{{" in template or "}}" in template:
        return ["has doubled braces: put a literal brace in a value"]
    try:
        parts = list(Formatter().parse(template))
    except ValueError as exc:
        return [f"isn't a template ({exc})"]
    out = []
    for _, field, spec, conversion in parts:
        if field is None:
            continue
        if not field.isidentifier():
            out.append(f"field {field!r} isn't a plain name")
        if spec or conversion:
            out.append(f"field {field!r} has a format or a conversion")
    return out


def scan() -> tuple[list[Site], list[str]]:
    """Every place the hub makes an error, and whatever is wrong with any of them."""
    trees = sources()
    named = constants(trees)
    sites: list[Site] = []
    problems: list[str] = []
    for file, tree in trees.items():
        for made in _calls(tree):
            maker = _name(made.func)
            if maker not in MAKERS:
                continue
            at, not_values = MAKERS[maker]
            where = f"{file}:{made.lineno}"
            if any(isinstance(a, ast.Starred) for a in made.args) or len(made.args) != at + 2:
                problems.append(f"{where}: {maker} takes its sentence and its code, written out")
                continue
            sentence, code = made.args[at], made.args[at + 1]
            if isinstance(sentence, ast.Name) and sentence.id in named:
                template = named[sentence.id]
            elif isinstance(sentence, ast.Constant) and isinstance(sentence.value, str):
                template = sentence.value
            else:
                problems.append(
                    f"{where}: the sentence is a literal with named fields (never an f-string, "
                    "never str(exc)): what's filled in goes in as values"
                )
                continue
            if not (isinstance(code, ast.Constant) and isinstance(code.value, str)):
                problems.append(f"{where}: the code is a literal")
                continue
            if any(kw.arg is None for kw in made.keywords):
                problems.append(f"{where}: values are given by name, not as **something")
                continue
            values = tuple(sorted(kw.arg for kw in made.keywords if kw.arg not in not_values))
            for problem in _template_problems(template):
                problems.append(f"{where}: {template!r} {problem}")
            if set(values) != set(errors.fields(template)):
                problems.append(
                    f"{where}: {template!r} names {sorted(set(errors.fields(template)))} "
                    f"and is given {list(values)}"
                )
            sites.append(Site(where, template, code.value, values))
    return sites, problems


def catalog() -> dict[str, str]:
    """The whole list, ``{code: English template}``, in the codes' order."""
    sites, _ = scan()
    return dict(sorted({s.code: s.template for s in sites}.items()))


def write() -> None:
    CATALOG.write_text(
        json.dumps(catalog(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )


# ---------------------------------------------------------------- what the source says


def test_every_error_has_a_code_and_its_values():
    sites, problems = scan()
    assert not problems, "\n".join(problems)
    # The scan found the hub's errors, and not a handful: a change that hides them from it
    # (a new way to make one) fails here before it passes everything else by finding none.
    assert len(sites) > 300 and len({s.code for s in sites}) > 200
    files = {s.where.split(":")[0] for s in sites}
    assert {"app.py", "ops.py", "fleet.py", "fleetyards.py", "names/service.py"} <= files


def test_codes_have_the_right_shape():
    sites, _ = scan()
    wrong = sorted({s.code for s in sites if not errors.CODE.fullmatch(s.code)})
    assert not wrong, f"lowercase words joined by dots, area.what: {wrong}"


def test_no_code_is_the_start_of_another():
    codes = sorted(catalog())
    inside = [(a, b) for a in codes for b in codes if b.startswith(a + ".")]
    assert not inside, f"a code can't also be the start of others: {inside}"


def test_a_code_has_one_sentence_and_a_sentence_one_code():
    sites, _ = scan()
    sentences: dict[str, set[str]] = {}
    codes: dict[str, set[str]] = {}
    for s in sites:
        sentences.setdefault(s.code, set()).add(s.template)
        codes.setdefault(s.template, set()).add(s.code)
    two = {c: sorted(t) for c, t in sentences.items() if len(t) > 1 and c not in SAME_CODE}
    assert not two, f"one code, different sentences: {two}"
    assert not set(SAME_CODE) - {c for c, t in sentences.items() if len(t) > 1}, "not needed"
    split = {t: sorted(c) for t, c in codes.items() if len(c) > 1 and t not in NOT_A_SENTENCE}
    assert not split, f"the same sentence has the same code wherever it's raised: {split}"


def test_the_catalog_file_is_the_source():
    kept = json.loads(CATALOG.read_text(encoding="utf-8"))
    now = catalog()
    gone, new = sorted(set(kept) - set(now)), sorted(set(now) - set(kept))
    changed = sorted(c for c in set(kept) & set(now) if kept[c] != now[c])
    assert kept == now and list(kept) == list(now), (
        "hub/starglance_hub/error_codes.json isn't what the hub's source says "
        f"(gone: {gone}; new: {new}; another sentence: {changed}). Write it again with "
        "`uv run python -m tests.hub.test_error_codes` and look at the difference: a code "
        "a release has had is never renamed."
    )


def test_the_api_document_lists_real_codes():
    """docs/HUB_API.md's table of the codes a key can meet: each is a code the hub has, with
    the same English."""
    text = (HUB.parents[1] / "docs" / "HUB_API.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| \d{3} \| `([a-z0-9_.]+)` \| (.+?) \| ", text, re.M)
    assert len(rows) >= 9, "the table under Errors"
    now = catalog()
    assert {code: now.get(code) for code, _ in rows} == dict(rows)


def test_every_error_class_is_known_here():
    """An exception that carries a sentence to an answer is a Coded, and the scan knows its
    name: a new one can't be made where this test doesn't look."""
    for module in pkgutil.walk_packages(starglance_hub.__path__, "starglance_hub."):
        if not module.name.endswith("__main__"):
            importlib.import_module(module.name)

    def all_of(cls: type) -> set[type]:
        return {cls} | {s for sub in cls.__subclasses__() for s in all_of(sub)}

    # (The agent's errors are Coded too, by the same mechanism: decision 336.1.)
    ours = ("starglance_hub.", "starglance_shared.")
    names = {c.__name__ for c in all_of(errors.Coded) if c.__module__.startswith(ours)}
    assert names <= set(MAKERS), f"add to MAKERS: {sorted(names - set(MAKERS))}"
    assert set(MAKERS) - names == {"said", "_json_error"}


def _source(file: str, node: ast.AST) -> str:
    text = (HUB / file).read_text(encoding="utf-8")
    return ast.get_source_segment(text, node) or ""


def test_no_error_goes_out_another_way():
    """Nothing answers with a sentence the scan can't see: no ``{"error": ...}`` written
    out by hand, no message on the agents' socket without its code beside it, and no
    plain-text answer but the ones listed with their reason."""
    by_hand, bare, plain = [], [], []
    seen_passed, seen_plain = set(), set()
    for file, tree in sources().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                keys = {
                    k.value: v
                    for k, v in zip(node.keys, node.values, strict=True)
                    if isinstance(k, ast.Constant) and isinstance(k.value, str)
                }
                if "error" in keys:
                    what = (file, _source(file, keys["error"]))
                    seen_passed.add(what)
                    if what not in PASSED_ON:
                        by_hand.append(f"{file}:{node.lineno}: {what[1]}")
                kind = keys.get("type")
                if isinstance(kind, ast.Constant) and kind.value == "error":
                    spread = [v for k, v in zip(node.keys, node.values, strict=True) if k is None]
                    if not any(
                        isinstance(v, ast.Call) and _name(v.func) == "beside" for v in spread
                    ):
                        bare.append(f"{file}:{node.lineno}")
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == "text" and (_name(node.func) or "").startswith(("HTTP", "Resp")):
                        what = (file, _source(file, kw.value))
                        seen_plain.add(what)
                        if what not in PLAIN_TEXT:
                            plain.append(f"{file}:{node.lineno}: {what[1]}")
    assert not by_hand, f"make it with said(), so it has a code: {by_hand}"
    assert not bare, f"an error message on a socket carries **beside(...): {bare}"
    assert not plain, f"an answer in plain text has no code: make it JSON, or list why: {plain}"
    assert seen_passed == set(PASSED_ON) and seen_plain == set(PLAIN_TEXT), "no longer there"


# ---------------------------------------------------------------- what an answer carries


def test_said_fills_the_template_and_keeps_the_values():
    assert errors.said("no such op", "op.not_found") == {
        "error": "no such op",
        "code": "op.not_found",
    }
    assert errors.said("this key lacks the '{scope}' scope", "key.scope", scope="invites") == {
        "error": "this key lacks the 'invites' scope",
        "code": "key.scope",
        "values": {"scope": "invites"},
    }
    # A value is put in as it is, braces and all.
    told = errors.said("catalog is {shape}", "actions.bad_catalog", shape="{actions: [...]}")
    assert told["error"] == "catalog is {actions: [...]}"
    assert errors.beside(told) == {
        "error_code": "actions.bad_catalog",
        "error_values": {"shape": "{actions: [...]}"},
    }
    assert errors.beside(errors.said("no such op", "op.not_found")) == {
        "error_code": "op.not_found"
    }
    assert errors.fields("That reading is a number, {low} to {high}.") == ["low", "high"]
    with pytest.raises(KeyError):
        errors.said("Up to {most} slots.", "op.too_many_slots")


def test_an_exception_keeps_its_code():
    exc = OpError(400, "Up to {most} slots.", "op.too_many_slots", most=60)
    assert (exc.status, str(exc)) == (400, "Up to 60 slots.")
    assert exc.said == {
        "error": "Up to 60 slots.",
        "code": "op.too_many_slots",
        "values": {"most": 60},
    }
    # The agents' socket has a `code` of its own (what the agent does about it), which stays.
    old = ProtocolError("delta without a patch", "message.no_patch")
    assert (old.code, old.fatal, old.said["code"]) == ("bad_message", False, "message.no_patch")
    look = LookError("{key} is a list, at most {most}", "looks.bad_list", key="themes", most=40)
    assert isinstance(look, ValueError) and str(look) == "themes is a list, at most 40"


def test_answers_carry_the_code_beside_the_english(tmp_path):
    """Through a real hub: a plain error, one with a value, one an exception carried from
    the ops' rules, one from the middleware, and one on the agents' socket."""

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as admin:
            url = hub.cfg.hub_url
            async with aiohttp.ClientSession() as anon:
                resp = await anon.get(f"{url}/api/v1/fleet")
                assert resp.status == 401
                assert await resp.json() == {"error": "unknown API key", "code": "key.unknown"}
                resp = await anon.get(f"{url}/api/me")
                assert await resp.json() == {"error": "sign in first", "code": "signin.needed"}
                resp = await anon.post(f"{url}/api/join", json={"code": "nope", "name": "Rook"})
                assert resp.status == 403, "a write without our Origin"
                assert await resp.json() == {
                    "error": "cross-site request refused",
                    "code": "request.cross_site",
                }
                resp = await post(anon, hub, "/api/join", {"code": "nope", "name": "Rook"})
                assert resp.status == 410
                assert await resp.json() == {
                    "error": "This invite has expired or was already used.",
                    "code": "invite.used",
                }

            await sign_in(admin, hub, "Kestrel")
            made = await post(admin, hub, "/api/admin/keys", {"name": "Bot", "scopes": ["read"]})
            key = (await made.json())["key"]
            async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {key}"}) as bot:
                resp = await bot.post(f"{url}/api/v1/invites", json={})
                assert resp.status == 403
                assert await resp.json() == {
                    "error": "this key lacks the 'invites' scope",
                    "code": "key.scope",
                    "values": {"scope": "invites"},
                }

            resp = await post(admin, hub, "/api/ops/999/start")
            assert resp.status == 404
            assert await resp.json() == {"error": "no such op", "code": "op.not_found"}
            plan = {"title": "Night run", "kind": "sightseeing", "starts_at": 0, "length_min": 60}
            resp = await post(admin, hub, "/api/ops", plan)
            assert resp.status == 400
            body = await resp.json()
            assert body["code"] == "op.bad_kind" and body["error"].startswith("kind is one of ")
            assert body["error"] == f"kind is one of {body['values']['options']}"

            token = await link_agent(hub, admin)
            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as agent:
                await until(agent, lambda d: d["type"] == "welcome")
                await agent.send_json({"type": "sing"})
                error = await until(agent, lambda d: d["type"] == "error")
                assert error == {
                    "type": "error",
                    "code": "bad_message",
                    "message": "unknown message type 'sing'",
                    "error_code": "message.unknown_type",
                    "error_values": {"kind": "'sing'"},
                }
                await agent.send_str("not json")
                error = await until(agent, lambda d: d["type"] == "error")
                assert error["code"] == "bad_json" and error["error_code"] == "message.unreadable"
                assert error["error_values"] == {"detail": error["message"]}
                (pc,) = await (await admin.get(f"{url}/api/me/agents")).json()
                gone = await post(admin, hub, f"/api/me/agents/{pc['id']}/revoke")
                assert gone.status == 200
                error = await until(agent, lambda d: d["type"] == "error")
                assert error == {
                    "type": "error",
                    "code": "revoked",
                    "message": "This PC was unlinked.",
                    "error_code": "pc.unlinked",
                }

    asyncio.run(main())


def test_a_limit_is_a_value_and_a_count_doesnt_change_the_words(tmp_path):
    """A number the hub checks against is a value in its sentence, filled from the same
    constant, so another language says it in its own place; and no sentence needs another
    form of a word for one than for several."""
    kills = ops._auto({"kind": "kills", "value": ops.MAX_KILLS})
    assert kills == {"kind": "kills", "value": 999}
    with pytest.raises(OpError) as too_many:
        ops._auto({"kind": "kills", "value": ops.MAX_KILLS + 1})
    assert too_many.value.said == {
        "error": "Kills is a number, 1 to 999.",
        "code": "objective.bad_kills",
        "values": {"limit": 999},
    }
    assert str(ops._too_long("notes", 1000)) == "Notes are at most 1000 characters."

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as admin:
            await sign_in(admin, hub, "Kestrel")
            plan = {"title": "", "kind": "combat", "starts_at": 0, "length_min": 60}
            resp = await post(admin, hub, "/api/ops", plan)
            assert (resp.status, await resp.json()) == (
                400,
                {
                    "error": "Give the op a title (up to 60 characters).",
                    "code": "op.bad_title",
                    "values": {"limit": 60},
                },
            )
            status, body = await call(admin, hub, "PUT", "/api/admin/ranks", {"ranks": [{}] * 21})
            assert (status, body) == (
                400,
                {
                    "error": "ranks is a list (up to 20).",
                    "code": "rank.bad_list",
                    "values": {"limit": 20},
                },
            )
            token = await link_agent(hub, admin)
            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as agent:
                await until(agent, lambda d: d["type"] == "welcome")
                await agent.send_json({"type": "snapshot", "state": "none"})
                error = await until(agent, lambda d: d["type"] == "error")
                count = error["error_values"]["count"]
                assert error["error_code"] == "message.invalid" and count >= 1
                assert error["message"] == f"invalid snapshot (errors: {count})"

    asyncio.run(main())


def test_fleetyards_status_keeps_the_code_with_the_sentence(tmp_path):
    """FleetYards' status has an `error` of its own, a sentence the admin page and the Hangar
    show: its code and values are kept beside it, and go when it does."""

    async def main():
        fake = FakeFleetYards()
        server = TestServer(fake.app())
        await server.start_server()
        api = str(server.make_url("")).rstrip("/")
        try:
            async with running_hub(tmp_path, fleetyards_api=api) as (hub, _srv), browser() as ace:
                await sign_in(ace, hub, "Ace")
                status, body = await call(
                    ace, hub, "PUT", "/api/admin/settings", {"fleetyards_fleet": "nope"}
                )
                assert status == 400 and body == {
                    "error": "FleetYards doesn't know that fleet, or it isn't public.",
                    "code": "fleetyards.unknown_fleet",
                }
                status, _ = await call(
                    ace, hub, "PUT", "/api/admin/settings", {"fleetyards_fleet": "acme"}
                )
                assert status == 200
                for _ in range(50):
                    if hub.fleetyards.cache().get("fleet_at"):
                        break
                    await asyncio.sleep(0.05)
                fake.up = False
                _, state = await call(ace, hub, "POST", "/api/admin/fleetyards/refresh")
                assert (state["error"], state["error_code"], state["error_values"]) == (
                    "FleetYards answered 503.",
                    "fleetyards.answered",
                    {"status": 503},
                )
                hangar = await (await ace.get(f"{hub.cfg.hub_url}/api/fleetyards")).json()
                assert hangar["error_code"] == "fleetyards.answered"
                fake.up = True
                _, state = await call(ace, hub, "POST", "/api/admin/fleetyards/refresh")
                assert (state["error"], state["error_code"], state["error_values"]) == (
                    None,
                    None,
                    None,
                )
        finally:
            await server.close()

    asyncio.run(main())


if __name__ == "__main__":
    write()
    print(f"Wrote {len(catalog())} codes to {CATALOG}")
