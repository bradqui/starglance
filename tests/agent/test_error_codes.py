"""Every error the agent gives a page has a code beside its English (spec decision 336.1).

As the hub's (decision 331.1, ``tests/hub/test_error_codes.py``): the agent's source is read
for every place an error is made, so one no test reaches is held too. Each has a literal
code of the right shape, no code is the start of another, a code has one sentence and a
sentence one code, and every field a sentence names is given as a value. The whole list is
``agent/starglance/error_codes.json``, ``{code: template}``, which this test holds equal to
the source. It has the words of the statuses and notices that carry a code beside them too
(a state's ``message``, what a device did). **The agent's codes and the hub's are one list
to a page,** so the two files are held against each other here: a code both have means the
same sentence, and neither's code is the start of one of the other's.

After adding or changing an error, write the file again and look at what changed::

    uv run python -m tests.agent.test_error_codes

A code that a release has had is never renamed: a line that changes its code in that file
is a rename, and wants a reason a reviewer accepts.
"""

from __future__ import annotations

import ast
import asyncio
import importlib
import json
import pkgutil
from dataclasses import dataclass
from pathlib import Path
from string import Formatter

import aiohttp
import pytest
import starglance
from aiohttp import web
from aiohttp.test_utils import TestServer
from starglance import errors, fleetlink, lanview, runtime, toolstore
from starglance.fleetlink import LinkError
from starglance.localserver import LocalServer, _Client
from starglance.runtime import Pipeline
from starglance.selfupdate import UpdateError
from starglance.toolkit import Refused
from starglance_shared import errors as shared_errors

AGENT = Path(starglance.__file__).parent
CATALOG = AGENT / "error_codes.json"
HUB_CATALOG = AGENT.parents[1] / "hub" / "starglance_hub" / "error_codes.json"

MAKERS: dict[str, tuple[int, tuple[str, ...]]] = {
    # What makes an error: where its sentence is among the arguments (its code follows),
    # and the keywords that aren't values for the sentence.
    "said": (0, ()),
    "refusal": (1, ()),
    "Coded": (0, ()),
    "Invalid": (0, ()),
    "Sentence": (0, ()),
    "LinkError": (0, ()),
    "UpdateError": (0, ()),
    "NameServiceError": (0, ()),
    "KeptError": (0, ()),
    "DeckError": (0, ()),
    "ShowingError": (0, ()),
    "PassphraseError": (0, ()),
    "CfgWriteError": (0, ()),
    "NoScreenshot": (0, ()),
    "ReadOnly": (0, ()),
    "NotNow": (0, ()),
    "Refused": (1, ()),
    # What a tool says it did (errors.did): a sentence and its code, made the same way.
    "did": (0, ()),
}

SAME_NAME = {
    ("publiclists.py", "Refused"): "its own: UEX said to wait (a 429), which is never an "
    "answer to a page; what the page is told of it is the lists' state",
    ("publiclists.py", "refusal"): "uex.refusal: which of UEX's own refusals a body is",
    ("toolbought.py", "said"): "Purchases.said: what the player said of what's tracked, the "
    "latest of each. Its errors are made with Invalid",
    ("toolcargo.py", "said"): "the same, and Reputation.said, asked from the Ledger: its "
    "errors and lines are made with Invalid and did",
    ("toolreputation.py", "said"): "Reputation.said: what the player said of their rank. It "
    "has no error of its own",
    ("toolsold.py", "said"): "Purchases.said again: its errors are made with Invalid, and "
    "the one name it makes up with did",
}
"""A name that is a maker's somewhere and means something else in one file, and why."""

KEYED = {
    "CantOpen": "it says one of toolstore.WHY's sentences, by its key; each of those is "
    "made with said()",
}
"""Errors that aren't made with a sentence where they're raised, and why that's fine."""

NOT_A_SENTENCE = {
    "{detail}": "what a library or Windows said, passed on as it is where the agent has "
    "always answered with just that (JSON that can't be read, a file Windows won't give, "
    "a version number that isn't one): each place has its own code, so a language can say "
    "what it was that couldn't be done",
}
"""Templates that are only a value. The rule that a sentence has one code isn't for them."""

SAME_WORDS_AS_THE_HUB = {
    "Too big.": "the hub's is its name service's answer to a certificate request "
    "(nameservice.too_big); the agent's is about your pages of Actions",
}
"""Sentences the agent and the hub both have under different codes, each with why: they
don't say the same thing. Any other sentence both have has the hub's code here."""

SERVERS = ("localserver.py", "lanview.py")

PASSED_ON = {
    # A dict with an "error" that isn't made by said(): where, the value, and why it's fine.
    ("localserver.py", "NO_SESSION"): "the one answer that had a code before there were "
    "codes: no_session, which pages in use read (decision 101), stays as it is",
    ("control.py", "str(exc)"): "a link offer's state: the LinkError's sentence, with "
    "**beside(exc.said) in the same dict",
    ("selfupdate.py", "self.error"): "the updater's status: the sentence kept with what "
    "said() made, error_code and error_values beside it",
    ("selfupdate.py", "self.check_error"): "an UpdateError.of() for a sentence that was "
    "set without its code (nothing in the agent does)",
    ("lanview.py", "self.error"): "Show on other devices' state, with error_code beside it",
    ("publiclists.py", 'told["error"] if told else None'): "the public lists' state (the "
    "Market, decision 287.1): from said(), with **beside(told)",
    ("lanview.py", "self.secure.error if self.secure else None"): "the secure name's "
    "state, the same way",
    ("toolsessions.py", 'told["error"]'): "a tool's part that can't be shown: from said(), "
    "with **beside(told)",
    ("uplink.py", 'data.get("message")'): "a hub's own message, handed to carried() with "
    "the code the hub gave it",
    ("errors.py", "sentence"): "back(): a status's sentence and its code, as an answer",
    ("errors.py", "template"): "Sentence: a LinkError or UpdateError made with words alone, "
    "by a test's stand-in or a tool of someone's own; the agent's source never does (the "
    "scan wants a code after every sentence)",
}

PLAIN_TEXT = {
    # Answers that aren't JSON, so have nowhere to carry a code: where, and why.
    ("localserver.py", '"Local access only."'): "the guard, before a page is known to be "
    "ours: a browser on another address, which no cockpit page shows",
    ("localserver.py", '"Cross-origin access refused."'): "the same: another website",
    ("localserver.py", '"Local changes come from the cockpit page."'): "the same: a "
    "request with a cookie and no Origin, which no page of ours makes",
    (
        "localserver.py",
        '"<h1>Starglance agent</h1><p>The web UI isn\'t built. Run "\n'
        '                "<code>npm install && npm run build</code> in <code>web/</code>.</p>"\n'
        "                '<p>Live data: <a href=\"/api/state\">/api/state</a></p>'",
    ): "an agent without its page: for whoever runs it from source",
    ("lanview.py", '"Use this PC\'s address (its IP or name)."'): "the guard: a browser "
    "that came by another name",
    ("lanview.py", '"Cross-origin access refused."'): "the guard: another website",
    (
        "lanview.py",
        "_PAGE.format(error=err, code=escape(code), **_page_words(lang or words.ENGLISH))",
    ): "the pairing page, which is HTML of the agent's own, shown before a device has the "
    "cockpit page: its words are keys of the language files (decision 374.2)",
}

PAIRING_PAGE = {
    # The pairing page's own lines (HTML, shown before the cockpit page is) have no code:
    # each is a key of the language files, said in the language the device's browser asks
    # for (``pair.error.``, decision 374.2; tests/agent/test_pair_page.py), and handed to
    # the page already worded. Never a sentence written where the page is made.
    "error",
}

ASKED = (
    "actions.py",
    "buying.py",
    "contracts.py",
    "control.py",
    "crew.py",
    "fitting.py",
    "fleetlink.py",
    "gamecfg.py",
    "gamedb.py",
    "gamefacts.py",
    "gamepass.py",
    "goods.py",
    "hotkey.py",
    "itemtext.py",
    "kept.py",
    "lanview.py",
    "loadout.py",
    "localserver.py",
    "looks.py",
    "loot.py",
    "mounts.py",
    "partstats.py",
    "publiclists.py",
    "readscreen.py",
    "screenshots.py",
    "recipes.py",
    "report.py",
    "securename.py",
    "selfupdate.py",
    "shipfacts.py",
    "spacedock.py",
    "toolblueprints.py",
    "toolbought.py",
    "toolcapture.py",
    "toolcargo.py",
    "toolchanges.py",
    "toolfinder.py",
    "toolhost.py",
    "toolkit.py",
    "toolledger.py",
    "toolmaterials.py",
    "toolmining.py",
    "toolrefinery.py",
    "toolrefineryscreen.py",
    "toolregistry.py",
    "toolreputation.py",
    "toolsales.py",
    "toolsalescreen.py",
    "toolrankscreen.py",
    "toolsessions.py",
    "toolboarded.py",
    "toolships.py",
    "toolshots.py",
    "toolshopping.py",
    "toolsold.py",
    "toolspacedock.py",
    "toolstore.py",
    "uplink.py",
    "words.py",
)
"""The modules whose exceptions the servers answer with (``_agent_call``, the tools'
routes), every tool's among them, and those that read the public lists and the game's files
for a tool's page: none of them raises a sentence without a code, but the ones in ``BARE``."""

BARE: dict[tuple[str, str], str] = {
    ("publiclists.py", "ClientError"): "a status UEX answered with, caught where the list is "
    "fetched: the page is told the lists' state, that UEX can't be reached "
    "(lists.uex_unreachable)",
    ("gamedb.py", "DbError"): "the game's own database, read and found wrong: caught where "
    "it's read (gamefacts.GameReading) and logged; a page only ever sees that nothing was read",
    ("gamefacts.py", "P4kError"): "the same, for a file the game's archive lacks",
    ("mounts.py", "ClientError"): "a status FleetYards answered with, caught where a ship's "
    "mounts are fetched: the page is told why there are none, with its code "
    "(mounts.unreachable)",
    ("mounts.py", "ValueError"): "an answer of FleetYards' in another shape, caught in the "
    "same place and told the same way; only its kind goes to the log",
}
"""A plain exception with words in one of those modules (the file, the kind), and why no
page sees it: its words go to the log, which stays English."""

VALUE_NAMES = {"scu": "scu", "1": "tenth", "auec": "auec", "rep": "reputation"}
"""How a number is written is in its name (what the name ends in: what makes the value), so a
page knows without a table: ``scu`` is an amount in SCU, written to two places, and up to three
under 1; a name that ends in ``1`` (``mb1``) is written to one; ``auec`` is money and ``rep``
reputation, each a whole number grouped in thousands. Any other number is a count, a limit or an
amount as short as it is (``errors.plain``), written as it is."""


@dataclass(frozen=True)
class Site:
    """One place an error is made."""

    where: str
    template: str
    code: str
    values: tuple[str, ...]


def sources() -> dict[str, ast.Module]:
    """The agent's modules, parsed. (The mechanism itself is in the shared package;
    ``errors.py`` here makes the two errors that are only a library's words.)"""
    return {
        path.relative_to(AGENT).as_posix(): ast.parse(
            path.read_text(encoding="utf-8"), filename=path.name
        )
        for path in sorted(AGENT.rglob("*.py"))
    }


def constants(tree: ast.Module) -> dict[str, str]:
    """Sentences kept under a name at the top of a module (``TOO_OLD``), by that name."""
    found: dict[str, str] = {}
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
    """Every call in a module, but those inside a maker's own definition (``refusal`` hands
    its arguments to ``said``: that's the mechanism, not an error being made)."""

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
    """Every place the agent makes an error, and whatever is wrong with any of them."""
    sites: list[Site] = []
    problems: list[str] = []
    for file, tree in sources().items():
        named = constants(tree)
        for made in _calls(tree):
            maker = _name(made.func)
            if maker not in MAKERS or (file, maker) in SAME_NAME:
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
            for kw in made.keywords:
                by = _name(kw.value.func) if isinstance(kw.value, ast.Call) else None
                ending = next((e for e in VALUE_NAMES if (kw.arg or "").endswith(e)), None)
                made_by = VALUE_NAMES.get(ending) if ending is not None else None
                if (by in VALUE_NAMES.values() or ending is not None) and made_by != by:
                    problems.append(
                        f"{where}: {kw.arg}: a value's name ends in what it's made by "
                        f"({VALUE_NAMES}), so a page knows how to write it"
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


def hub_catalog() -> dict[str, str]:
    return json.loads(HUB_CATALOG.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- what the source says


def test_every_error_has_a_code_and_its_values():
    sites, problems = scan()
    assert not problems, "\n".join(problems)
    # The scan found the agent's errors, and not a handful: a change that hides them from it
    # (a new way to make one) fails here before it passes everything else by finding none.
    assert len(sites) > 200 and len({s.code for s in sites}) > 180
    files = {s.where.split(":")[0] for s in sites}
    assert {"localserver.py", "lanview.py", "control.py", "fleetlink.py", "toolmining.py"} <= files


def test_codes_have_the_right_shape():
    sites, _ = scan()
    wrong = sorted({s.code for s in sites if not errors.CODE.fullmatch(s.code)})
    assert not wrong, f"lowercase words joined by dots, area.what: {wrong}"


def test_no_code_is_the_start_of_another():
    """Among the agent's own, and with the hub's: a page looks both up in one list."""
    codes = sorted(set(catalog()) | set(hub_catalog()))
    inside = [(a, b) for a in codes for b in codes if b.startswith(a + ".")]
    assert not inside, f"a code can't also be the start of others: {inside}"


def test_a_code_has_one_sentence_and_a_sentence_one_code():
    sites, _ = scan()
    sentences: dict[str, set[str]] = {}
    codes: dict[str, set[str]] = {}
    for s in sites:
        sentences.setdefault(s.code, set()).add(s.template)
        codes.setdefault(s.template, set()).add(s.code)
    two = {c: sorted(t) for c, t in sentences.items() if len(t) > 1}
    assert not two, f"one code, different sentences: {two}"
    split = {t: sorted(c) for t, c in codes.items() if len(c) > 1 and t not in NOT_A_SENTENCE}
    assert not split, f"the same sentence has the same code wherever it's raised: {split}"


def test_the_agent_and_the_hub_share_one_list_of_codes():
    """A code both have means the same sentence on both, and where the agent says what the
    hub says in the same words it uses the hub's code."""
    ours, theirs = catalog(), hub_catalog()
    two = {c: (ours[c], theirs[c]) for c in set(ours) & set(theirs) if ours[c] != theirs[c]}
    assert not two, f"one code, one sentence for the agent and another for the hub: {two}"
    assert set(ours) & set(theirs) >= {"wing.bad_action", "request.not_json", "member.suspended"}
    by_words = {t: c for c, t in theirs.items()}
    other = {
        t: (c, by_words[t])
        for c, t in ours.items()
        if t in by_words and by_words[t] != c and t not in NOT_A_SENTENCE
    }
    assert set(other) == set(SAME_WORDS_AS_THE_HUB), (
        f"the hub says the same in the same words: use its code, or list why not: {other}"
    )


def test_the_catalog_file_is_the_source():
    kept = json.loads(CATALOG.read_text(encoding="utf-8"))
    now = catalog()
    gone, new = sorted(set(kept) - set(now)), sorted(set(now) - set(kept))
    changed = sorted(c for c in set(kept) & set(now) if kept[c] != now[c])
    assert kept == now and list(kept) == list(now), (
        "agent/starglance/error_codes.json isn't what the agent's source says "
        f"(gone: {gone}; new: {new}; another sentence: {changed}). Write it again with "
        "`uv run python -m tests.agent.test_error_codes` and look at the difference: a code "
        "a release has had is never renamed."
    )


def test_every_error_class_is_known_here():
    """An exception that carries a sentence to an answer is a Coded, and the scan knows its
    name: a new one can't be made where this test doesn't look."""
    for module in pkgutil.walk_packages(starglance.__path__, "starglance."):
        if not module.name.endswith(("__main__", ".app")):
            importlib.import_module(module.name)

    def all_of(cls: type) -> set[type]:
        return {cls} | {s for sub in cls.__subclasses__() for s in all_of(sub)}

    names = {c.__name__ for c in all_of(errors.Coded) if c.__module__.startswith("starglance.")}
    assert names <= set(MAKERS) | set(KEYED), f"add to MAKERS: {sorted(names - set(MAKERS))}"
    assert set(MAKERS) - names == {"said", "refusal", "Coded", "did"}
    assert set(KEYED) <= names
    # What a keyed one says is made with said(), so it's in the list.
    listed = catalog()
    for told in (*toolstore.WHY.values(), *toolstore.NOT_NOW.values()):
        assert listed[told["code"]] == told["error"]


def test_statuses_and_notices_have_their_words_in_the_list():
    """A state's message and what a device did carry a code beside the English: the words
    are in the list with the errors, and every notice there is has one."""
    listed = catalog()
    for sentence, told in runtime.WORDS.items():
        assert listed[told["code"]] == sentence
    assert runtime.GameState().message_code == runtime.WORDS[runtime.STARTING]["code"]
    did = {what for *_, what in lanview.FULL_ROUTES if what} | {
        "started a session",
        "ended a session",
    }
    assert did == set(lanview.DID), "every notice has a code"
    for sentence, code in lanview.DID.items():
        assert listed[code] == sentence


def _source(file: str, node: ast.AST) -> str:
    text = (AGENT / file).read_text(encoding="utf-8")
    return ast.get_source_segment(text, node) or ""


def test_no_error_goes_out_another_way():
    """Nothing answers with a sentence the scan can't see: no ``{"error": ...}`` written
    out by hand, no error message on a socket without its code beside it, no answer in
    plain text but the ones listed with their reason, and in the modules whose exceptions
    the servers answer with, no exception raised with words and no code."""
    by_hand, bare, plain, raised, pairing = [], [], [], [], []
    seen_passed, seen_plain, seen_bare, seen_pairing = set(), set(), set(), set()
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
            if isinstance(node, ast.Call) and file in SERVERS:
                for kw in node.keywords:
                    if kw.arg == "text" and (_name(node.func) or "").startswith(("HTTP", "Resp")):
                        what = (file, _source(file, kw.value))
                        seen_plain.add(what)
                        if what not in PLAIN_TEXT:
                            plain.append(f"{file}:{node.lineno}: {what[1]}")
                    if kw.arg == "error" and _name(node.func) == "_page":
                        what = _source(file, kw.value)
                        seen_pairing.add(what)
                        if what not in PAIRING_PAGE:
                            pairing.append(f"{file}:{node.lineno}: {what}")
            if isinstance(node, ast.Raise) and file in ASKED and isinstance(node.exc, ast.Call):
                kind = _name(node.exc.func) or ""
                worded = any(
                    isinstance(a, ast.JoinedStr)
                    or (isinstance(a, ast.Constant) and isinstance(a.value, str))
                    for a in node.exc.args
                )
                if worded and kind not in MAKERS and kind.endswith(("Error", "Exception")):
                    seen_bare.add((file, kind))
                    if (file, kind) not in BARE:
                        raised.append(f"{file}:{node.lineno}: {kind}")
    assert not by_hand, f"make it with said(), so it has a code: {by_hand}"
    assert not bare, f"an error message on a socket carries **beside(...): {bare}"
    assert not plain, f"an answer in plain text has no code: make it JSON, or list why: {plain}"
    assert not pairing, f"the pairing page says something new: {pairing}"
    assert not raised, f"an exception a page may be answered with has a code: {raised}"
    assert seen_passed == set(PASSED_ON) and seen_plain == set(PLAIN_TEXT), "no longer there"
    assert seen_bare == set(BARE) and seen_pairing == PAIRING_PAGE, "no longer there"


def test_every_tool_is_held_to_its_codes():
    """Every tool's module is among those whose exceptions are held (``ASKED``), so a new
    tool can't say something plain unseen: none of Tools waits any more."""
    tools = {file for file in sources() if file.startswith("tool")}
    assert tools <= set(ASKED), f"add to ASKED: {sorted(tools - set(ASKED))}"
    assert set(ASKED) <= set(sources()), "no longer a module"


# ---------------------------------------------------------------- what an answer carries


def test_the_mechanism_is_the_hubs():
    """One mechanism, in the shared package: the hub's module and the agent's hand out the
    same functions and the same base class."""
    from starglance_hub import errors as hub_errors

    for name in ("CODE", "Coded", "beside", "carried", "fields", "said"):
        assert getattr(hub_errors, name) is getattr(shared_errors, name)
        assert getattr(errors, name) is getattr(shared_errors, name)
    assert issubclass(errors.Invalid, ValueError) and issubclass(errors.Invalid, errors.Coded)


def test_beside_names_the_field_the_sentence_is_in():
    told = errors.said("Hub error {status}", "uplink.hub_error", status=503)
    assert errors.beside(told, "message") == {
        "message_code": "uplink.hub_error",
        "message_values": {"status": 503},
    }
    assert errors.beside(told) == {
        "error_code": "uplink.hub_error",
        "error_values": {"status": 503},
    }
    assert errors.beside({"error": "an older hub's words"}) == {}
    status = {"problem": told["error"], **errors.beside(told, "problem")}
    assert errors.back(status, "problem") == told
    assert errors.back({"problem": None}, "problem") is None
    assert errors.back({"problem": "words alone"}, "problem") == {"error": "words alone"}


def test_a_hubs_error_is_carried_as_it_came():
    """Its sentence, and its code and values when it gave them; nothing that isn't a code
    or a value is taken from it."""
    theirs = {"error": "Up to 60 slots.", "code": "op.too_many_slots", "values": {"most": 60}}
    assert errors.carried({**theirs, "more": 1}) == theirs
    assert errors.carried({"error": "an older hub"}) == {"error": "an older hub"}
    assert errors.carried({"error": "x", "code": "Not A Code"}) == {"error": "x"}
    assert errors.carried({"error": "x", "code": "a.b", "values": {"n": [1]}}) == {
        "error": "x",
        "code": "a.b",
    }
    assert errors.carried({"error": "x", "values": {"n": 1}}) == {"error": "x"}
    for nothing in ({}, {"error": ""}, {"error": 5}, None, "no", [theirs]):
        assert errors.carried(nothing) is None
    exc = LinkError.of(errors.carried(theirs))
    assert isinstance(exc, LinkError) and str(exc) == "Up to 60 slots." and exc.said == theirs
    assert errors.wrong(exc) == theirs
    again = errors.recast(UpdateError, exc)
    assert isinstance(again, UpdateError) and again.said == theirs
    refused = Refused.saying(404, theirs)
    assert (refused.status, str(refused), refused.said) == (404, "Up to 60 slots.", theirs)


def test_a_library_s_words_are_a_value():
    assert errors.wrong(ValueError("Expecting value: line 1")) == {
        "error": "Expecting value: line 1",
        "code": "request.invalid",
        "values": {"detail": "Expecting value: line 1"},
    }
    assert errors.failed(TimeoutError())["error"] == "TimeoutError"
    assert errors.failed(TimeoutError(), named=False)["error"] == ""
    assert errors.failed(OSError("the disk said no"))["code"] == "request.failed"


class FakeHub:
    """A hub that refuses everything, as a current one does (a code beside the sentence)
    or as one from before codes did."""

    def __init__(self) -> None:
        self.coded = True
        self.calls: list[str] = []

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_route("*", "/{tail:.*}", self.refuse)
        return app

    async def refuse(self, request: web.Request) -> web.Response:
        self.calls.append(request.path)
        if request.path == "/api/agent/wing":
            body = {"error": "no such wing", "code": "wing.not_found"}
        else:
            body = {
                "error": "Up to 60 slots.",
                "code": "op.too_many_slots",
                "values": {"most": 60},
            }
        if not self.coded:
            body = {"error": body["error"]}
        return web.json_response(body, status=404 if "wing" in request.path else 400)


class OneUplink:
    """What control asks of an uplink, sent to the fake hub by the real fleetlink."""

    def __init__(self, hub_url: str) -> None:
        self.hub_url, self.token, self.member_id = hub_url, "pc-token", "m1"
        self.status = {"org": "Example Org"}

    async def wing(self, action, wing):
        return await fleetlink.wing_action(self.hub_url, self.token, action, wing)

    async def op(self, body):
        return await fleetlink.op_action(self.hub_url, self.token, body)

    async def login_link(self, *, device=False):
        return await fleetlink.login_link(self.hub_url, self.token, device=device)


def test_answers_carry_the_code_beside_the_english():
    """Through the real server on 127.0.0.1: an error of its own, one with a value, one an
    exception carried from the settings' code, and a hub's error passed on with the hub's
    code and values, or with none from an older hub."""
    from starglance.control import AgentControl

    async def main():
        fake = FakeHub()
        hub = TestServer(fake.app())
        await hub.start_server()
        hub_url = str(hub.make_url("")).rstrip("/")
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        url = f"http://127.0.0.1:{server.port}"
        page = {"Origin": url}
        try:
            async with aiohttp.ClientSession(headers=page) as http:

                async def post(path, body, **kw):
                    async with http.post(f"{url}{path}", json=body, **kw) as r:
                        return r.status, await r.json()

                assert await post("/api/fleet/wing", {"action": "join", "wing": 3}) == (
                    404,
                    {"error": "not linked to a fleet", "code": "fleetlink.not_linked"},
                )
                assert await post("/api/app/show", {}) == (
                    404,
                    {"error": "not the app", "code": "app.not_the_app"},
                )
                pages = [{"items": []}] * 41
                assert await post("/api/actions/deck", {"deck": {"pages": pages}}) == (
                    400,
                    {
                        "error": "At most 40 pages.",
                        "code": "actions.too_many_pages",
                        "values": {"most": 40},
                    },
                )
                assert await post("/api/layouts", {"layouts": {}}) == (
                    400,
                    {"error": "Layouts are a list.", "code": "layouts.not_list"},
                )
                assert await post("/api/themes", {"themes": [{}] * 41}) == (
                    400,
                    {
                        "error": "There can be 40 themes at most.",
                        "code": "themes.too_many",
                        "values": {"most": 40},
                    },
                )
                assert await post("/api/languages", {"languages": [{}] * 9}) == (
                    400,
                    {
                        "error": "There can be 8 languages at most.",
                        "code": "languages.too_many",
                        "values": {"most": 8},
                    },
                )
                words = {"kit.done": "x" * 4001}
                assert await post(
                    "/api/languages", {"languages": [{"name": "Ours", "words": words}]}
                ) == (
                    400,
                    {
                        "error": "A language's words are text, 4000 characters at most each.",
                        "code": "languages.bad_words",
                        "values": {"most": 4000},
                    },
                )
                assert await post("/api/agent/language", {"language": "tlh"}) == (
                    400,
                    {
                        "error": "Starglance doesn't come in that language.",
                        "code": "app.language_not_supplied",
                    },
                )
                async with http.post(f"{url}/api/layouts", data="{not json") as r:
                    body = await r.json()
                    assert r.status == 400 and body["code"] == "request.invalid"
                    assert body["values"] == {"detail": body["error"]}

                control = AgentControl(server.pipeline, server, install=None, announce=str)
                assert await post("/api/agent/join", "text", headers={"Content-Type": "a/b"}) == (
                    415,
                    {"error": "expected JSON", "code": "request.not_json"},
                )
                assert await post("/api/fleet/wing", {"action": "sing"}) == (
                    400,
                    {"error": "action is join, leave or fly", "code": "wing.bad_action"},
                )
                status, body = await post("/api/fleet/op", {"action": "sing"})
                assert (status, body["code"]) == (400, "op.unknown_action")
                assert body["error"] == f"action is one of {body['values']['options']}"
                assert await post("/api/agent/game-folder", {"path": ""}) == (
                    400,
                    {"error": "Choose a folder.", "code": "game.no_folder"},
                )
                assert await post("/api/agent/telemetry", {"channel": "EPTU", "on": True}) == (
                    400,
                    {
                        "error": "No EPTU install found.",
                        "code": "game.no_install",
                        "values": {"channel": "EPTU"},
                    },
                )

                # A hub's own error, through the agent: the hub's sentence, code and values.
                control.uplinks[hub_url] = OneUplink(hub_url)
                assert await post("/api/fleet/wing", {"action": "join", "wing": 3}) == (
                    400,
                    {"error": "no such wing", "code": "wing.not_found"},
                )
                assert await post("/api/fleet/op", {"action": "plan", "plan": {}}) == (
                    400,
                    {
                        "error": "Up to 60 slots.",
                        "code": "op.too_many_slots",
                        "values": {"most": 60},
                    },
                )
                assert await post("/api/fleet/open", {}) == (
                    502,
                    {
                        "error": "Up to 60 slots.",
                        "code": "op.too_many_slots",
                        "values": {"most": 60},
                    },
                )
                fake.coded = False  # a hub from before there were codes: its sentence alone
                assert await post("/api/fleet/wing", {"action": "join", "wing": 3}) == (
                    400,
                    {"error": "no such wing"},
                )
                assert fake.calls.count("/api/agent/wing") == 2
        finally:
            await server.stop()
            await hub.close()

    asyncio.run(main())


def test_a_hub_that_names_no_error_and_one_that_cant_be_reached():
    async def main():
        async def blank(_request):
            return web.json_response({}, status=503)

        app = web.Application()
        app.router.add_route("*", "/{tail:.*}", blank)
        hub = TestServer(app)
        await hub.start_server()
        hub_url = str(hub.make_url("")).rstrip("/")
        try:
            with pytest.raises(LinkError) as refused:
                await fleetlink.op_action(hub_url, "pc-token", {"action": "signup"})
            assert refused.value.said == {
                "error": "The hub refused (503).",
                "code": "hub.refused",
                "values": {"status": 503},
            }
        finally:
            await hub.close()
        with pytest.raises(LinkError) as gone:
            await fleetlink.op_action(hub_url, "pc-token", {"action": "signup"})
        told = gone.value.said
        assert told["code"] == "hub.unreachable"
        assert told["error"] == f"Can't reach the hub: {told['values']['reason']}"
        redirected = fleetlink.unreachable(fleetlink.Redirected("https://elsewhere.example.org"))
        assert redirected == {
            "error": "Can't reach the hub: The hub tried to redirect to "
            "'https://elsewhere.example.org'.",
            "code": "hub.redirected",
            "values": {"where": "'https://elsewhere.example.org'"},
        }

    asyncio.run(main())


def test_statuses_keep_their_words_and_carry_the_code_beside_them():
    """An uplink's message, the agent's state, the updater's error, a tool that can't be
    shown: the status and its English are what they were, with ``message_code`` or
    ``error_code`` (and the values) beside them, and none once the words are gone."""
    from starglance.selfupdate import Updater
    from starglance.uplink import Uplink

    async def main():
        pipeline = Pipeline()
        seen: list[dict] = []
        uplink = Uplink(
            pipeline, "https://fleet.example.org", "pc-token", set(), on_status=seen.append
        )
        uplink._set_status(
            state="offline", told=errors.said("Hub error {status}", "uplink.hub_error", status=503)
        )
        assert seen[-1] == {
            "state": "offline",
            "hub": "https://fleet.example.org",
            "member": None,
            "message": "Hub error 503",
            "message_code": "uplink.hub_error",
            "message_values": {"status": 503},
        }
        uplink._set_status(state="offline", told=fleetlink.unreachable(OSError("no route")))
        assert seen[-1]["message"] == "Can't reach the hub: no route"
        assert seen[-1]["message_code"] == "hub.unreachable"
        uplink._set_status(state="connecting", message=None)
        assert seen[-1] == {
            "state": "connecting",
            "hub": "https://fleet.example.org",
            "member": None,
            "message": None,
        }

        state = pipeline.state.as_dict()
        assert (state["message"], state["message_code"]) == ("Starting", "state.starting")
        pipeline.on_disconnect(runtime.SWITCHED_OFF, "off")
        state = pipeline.state.as_dict()
        assert state["reason"] == "off" and state["message"] == runtime.SWITCHED_OFF
        assert state["message_code"] == "telemetry.switched_off" and "message_values" not in state
        pipeline.on_disconnect(
            errors.said("Game connection lost ({status})", "state.connection_lost", status="X")
        )
        state = pipeline.state.as_dict()
        assert state["message"] == "Game connection lost (X)"
        assert state["message_values"] == {"status": "X"}
        pipeline.set_state(message="words of a test's own")
        assert "message_code" not in pipeline.state.as_dict()

        updater = Updater(pipeline)
        assert "error_code" not in updater.status() and updater.status()["error"] is None
        updater.didnt_start("99.0.0")
        status = updater.status()
        assert status["state"] == "error" and status["error_code"] == "update.didnt_start"
        assert status[
            "error"
        ] == "Starglance {new} didn't start, so you're back on {current}.".format(
            **status["error_values"]
        )
        updater._set("idle")
        assert "error_code" not in updater.status()

    asyncio.run(main())


def test_a_limit_in_a_sentence_is_a_value():
    """A number a tool checks against is a value, filled from the constant it checks, so the
    English reads as it did and another language puts the number where it belongs."""
    from starglance import toolmining
    from starglance.toolsessions import ToolSessions
    from starglance.toolstore import ToolStore

    m = ToolSessions(ToolStore(None), notify=lambda *_: None).tool("mining")
    kind = m.bag_type_save("MOLE bag", 12)
    with pytest.raises(errors.Invalid) as slots:
        m.ship_add("Prospector", "MISC Prospector", "mining", toolmining.MAX_SLOTS + 1, kind)
    assert slots.value.said == {
        "error": "Pod slots: 0 to 12.",
        "code": "mining.bad_slots",
        "values": {"most": 12},
    }
    m.ship_add("Prospector", "MISC Prospector", "mining", toolmining.MAX_SLOTS, kind)
    with pytest.raises(errors.Invalid) as bags:
        m.bags_add(kind, toolmining.MAX_BAGS_AT_ONCE + 1)
    assert bags.value.said == {
        "error": "Add 1 to 64 pods at a time.",
        "code": "mining.bad_bag_count",
        "values": {"most": 64},
    }
    assert toolmining._bad_quality("Gold").said == {
        "error": "Gold: quality is a number, 0 to 1000.",
        "code": "mining.bad_quality",
        "values": {"what": "Gold", "most": 1000},
    }
    assert toolmining._bad_quality("").said == {
        "error": "A line: quality is a number, 0 to 1000.",
        "code": "mining.bad_quality_unnamed",
        "values": {"most": 1000},
    }


def test_what_a_tool_refuses_has_a_code_and_its_values():
    """Every tool's errors, as its route answers them: a whole sentence for each way a thing
    can be wrong, what's filled in as values, and an amount as a number a page can write its
    own way (its name ends in ``scu``)."""
    from .test_tool_contract import ask, cargo_samples, new, refinery_samples, shopping_samples

    def refused(tools, tool, body) -> dict:
        with pytest.raises(errors.Invalid) as exc:
            ask(tools, tool, body)
        return exc.value.said

    tools = new()
    start = next(refinery_samples(tools))
    too_much = {**start, "lines": [{**start["lines"][0], "amount": 12}]}
    told = refused(tools, "refinery", too_much)
    assert told == {
        "error": "Prospector has 9.00 SCU of Gold 640.",
        "code": "tools.ship_has",
        "values": {"ship": "Prospector", "scu": 9.0, "what": "Gold 640"},
    }
    assert json.loads(json.dumps(told))["values"]["scu"] == 9.0, "a number, on the wire too"
    assert refused(tools, "refinery", {**start, "minutes": "soon"}) == {
        "error": "Time: a number.",
        "code": "refinery.bad_time",
    }
    assert refused(tools, "refinery", {**start, "lines": [{"what": "", "amount": "x"}]}) == {
        "error": "A line: a number.",
        "code": "tools.not_a_number_unnamed",
    }
    assert refused(tools, "refinery", {"action": "cancel", "id": "nope"})["code"] == (
        "refinery.no_job"
    )

    # What's in something that's moved or leaves: one thing by its name, or how many.
    samples = cargo_samples(tools)
    for body in samples:
        ask(tools, "cargo", body)
        if body["action"] == "move":
            break
    things = {t["what"]: t for t in tools.tool("cargo").state()["things"] if t["free"]}
    hauler = things["Example Hauler"]["id"]
    assert refused(tools, "cargo", {"action": "move", "id": hauler, "place": "Lorville"}) == {
        "error": "There's Example Shield in Example Hauler. Does it go along, or stay where it is?",
        "code": "cargo.aboard_goes_along_one",
        "values": {"thing": "Example Shield", "holder": "Example Hauler"},
    }
    # A ship is never lost or sold here: one that's destroyed stays yours (decision 380.2).
    assert refused(tools, "cargo", {"action": "lost", "id": hauler}) == {
        "error": "A ship that's destroyed is still yours: say Destroyed.",
        "code": "cargo.ship_say_destroyed",
    }
    assert refused(tools, "cargo", {"action": "sold", "id": hauler, "price": 5})["code"] == (
        "cargo.ship_not_sold"
    )
    # One you no longer have: all that's in it is asked about, as how many of what.
    ask(tools, "cargo", {"action": "add", "name": "Example Cooler", "into": hauler})
    assert refused(tools, "cargo", {"action": "forget", "id": hauler}) == {
        "error": "There's 3 items in Example Hauler. Is that gone too, or do you have it?",
        "code": "cargo.aboard_gone_too_items",
        "values": {"items": 3, "holder": "Example Hauler"},
    }
    shield = things["Example Shield"]["id"]
    assert refused(tools, "cargo", {"action": "sold", "id": shield, "price": -1}) == {
        "error": "Example Shield: how many aUEC did you get?",
        "code": "sales.bad_price",
        "values": {"what": "Example Shield"},
    }

    # An Undo that came too late is one sentence, whichever part of it found out.
    cargo = tools.tool("cargo")
    assert refused(tools, "cargo", {"action": "undo", "rev": cargo.rev - 1}) == {
        "error": "Something else changed since, so that can't be undone.",
        "code": "tools.changed_since",
    }
    with tools.store.write() as db, pytest.raises(errors.Invalid) as late:
        tools.ledger.put_back(db, hauler, None, {"holdings": []})
    assert late.value.said["code"] == "tools.changed_since"

    lists = new()
    for body in shopping_samples(lists):
        ask(lists, "shopping", body)
        if body["action"] == "got":
            break
    need = lists.tool("shopping").state()["lists"][0]["lines"][0]
    assert refused(lists, "shopping", {"action": "amount", "need": need["id"], "amount": 0}) == {
        "error": "How many? A whole number from 1 to 9999.",
        "code": "tools.bad_count",
        "values": {"most": 9999},
    }
    told = refused(lists, "shopping", {"action": "quality", "need": "nope", "quality": 5})
    assert told == {"error": "That line is gone.", "code": "shopping.line_gone"}


def test_spacedock_and_a_list_for_a_ship_refuse_with_codes():
    """A loadout's own mistakes, the rules of what goes where (``loadout.fit``), and a list
    asked for a ship that isn't there: each a sentence with its code, a name or a limit as a
    value."""
    from types import SimpleNamespace

    from starglance.toolkit import Ask

    from .test_loadouts import Bay

    bay = Bay()

    def refused(action: str, **body) -> dict:
        with pytest.raises(errors.Invalid) as exc:
            bay.do(action, **body)
        return exc.value.said

    lid = bay.fit("left/gun", "gun_b")["loadout"]
    assert refused("fit", cls="KITE", at=["left/gun"], part="shield_b", id=lid) == {
        "error": "Shield B doesn't go there.",
        "code": "spacedock.part_doesnt_go_there",
        "values": {"part": "Shield B"},
    }
    assert refused("fit", cls="KITE", at=["left/gun"], part="no_such_part", id=lid) == {
        "error": "That doesn't go there.",
        "code": "spacedock.doesnt_go_there",
    }
    assert refused("fit", cls="KITE", at=["nowhere"], part="gun_b")["code"] == (
        "spacedock.no_such_place"
    )
    assert refused("fit", cls="KITE", at=[], part="gun_b")["code"] == "spacedock.where_to"
    assert refused("rename", id=lid, name="Loadout 1") == {
        "error": "Nothing is changed.",
        "code": "mining.nothing_changed",
    }
    bay.do("new", cls="KITE")
    assert refused("rename", id=lid, name="loadout 2") == {
        "error": "There's another loadout called loadout 2.",
        "code": "spacedock.name_taken",
        "values": {"name": "loadout 2"},
    }
    assert refused("fitted", id=lid)["code"] == "spacedock.which_ship"
    assert refused("delete", id="nope") == {
        "error": "That loadout isn't there any more.",
        "code": "spacedock.loadout_gone",
    }
    assert refused("new", cls="NOPE") == {
        "error": "Your game files don't have that ship.",
        "code": "game.ship_not_in_files",
    }
    bay.lists.mounts.ships.clear()
    assert refused("fit", cls="KITE", at=["left/gun"], part="gun", id=lid)["code"] == (
        "spacedock.no_mounts"
    )

    shopping = bay.tools.tool("shopping")

    def add(**body) -> dict:
        ask = Ask({"action": "add_parts", "list": None, **body}, SimpleNamespace(lists=bay.lists))
        with pytest.raises(errors.Invalid) as exc:
            shopping.do_add_parts(ask)
        return exc.value.said

    parts = [{"cls": "gun_b", "n": 1}]
    assert add(parts=[]) == {"error": "Which parts?", "code": "shopping.which_parts"}
    assert add(parts=[{"cls": "gun_b", "n": 0}]) == {
        "error": "How many? A whole number from 1 to 9999.",
        "code": "tools.bad_count",
        "values": {"most": 9999},
    }
    assert add(parts=[{"cls": "gone", "n": 1}])["code"] == "shopping.part_not_in_files"
    assert add(parts=parts, **{"for": {"ship": "x", "cls": "KITE"}})["code"] == (
        "shopping.not_your_ship_any_more"
    )
    assert add(parts=parts, **{"for": {"cls": "NOPE"}})["code"] == "game.ship_not_in_files"


def test_blueprints_reputation_and_what_you_bought_refuse_with_codes():
    """The Ledger's newer pages (decisions 400.1, 401.1, 403.1, 405.1 and 410.1): what's asked
    the wrong way is a sentence with its code, a limit or an amount as a value. Reputation is
    a number a page groups its own way (its name ends in ``rep``)."""
    from .test_tool_contract import ask, cargo_samples, new

    def refused(tools, tool, body) -> dict:
        with pytest.raises(errors.Invalid) as exc:
            ask(tools, tool, body)
        return exc.value.said

    tools = new()
    for body in cargo_samples(tools):
        if body["action"] == "rank":
            break
        ask(tools, "cargo", body)
    assert refused(tools, "cargo", {"action": "show", "days": 5}) == {
        "error": "Bad request.",
        "code": "request.bad",
    }
    assert refused(tools, "cargo", {"action": "learned", "ids": []}) == {
        "error": "Which blueprints?",
        "code": "blueprints.which",
    }
    assert refused(tools, "cargo", {"action": "learned", "ids": ["nope"]})["code"] == (
        "blueprints.not_in_files"
    )
    assert refused(tools, "cargo", {"action": "unlearned", "name": "Nobody's"}) == {
        "error": "That isn't in your records any more.",
        "code": "tools.isnt_in_records",
    }
    track = {"action": "rank", "track": "yards/haul"}
    assert refused(tools, "cargo", {**track, "track": "nope", "rank": 0})["code"] == (
        "reputation.faction_not_in_files"
    )
    assert refused(tools, "cargo", {**track, "rank": "high"})["code"] == "reputation.which_rank"
    assert refused(tools, "cargo", {**track, "rank": 7})["code"] == "reputation.rank_not_in_files"
    assert refused(tools, "cargo", {**track, "amount": 1.5})["code"] == "reputation.bad_amount"
    assert refused(tools, "cargo", track) == {
        "error": "Nothing is changed.",
        "code": "mining.nothing_changed",
    }
    ranks = [{"name": "Example Novice", "min": 1200}, {"name": "Example Expert", "min": 9000}]
    low = {"by": "Example Yards", "work": "Salvage", "ranks": ranks}
    tools.reputation.know({"contracts": {}, "tracks": {**tools.reputation.tracks, "y/s": low}})
    told = refused(tools, "cargo", {"action": "rank", "track": "y/s", "amount": 50})
    assert told == {
        "error": "The lowest rank starts at 1,200.",
        "code": "reputation.below_lowest",
        "values": {"least_rep": 1200},
    }
    assert json.loads(json.dumps(told))["values"]["least_rep"] == 1200, "a number on the wire"
    assert refused(tools, "cargo", {"action": "keep", "ids": []}) == {
        "error": "Which ones? Up to 200 at once.",
        "code": "bought.which_ones",
        "values": {"most": 200},
    }
    assert refused(tools, "cargo", {"action": "track", "item": "nope", "on": True})["code"] == (
        "tools.isnt_in_records"
    )
    assert refused(tools, "cargo", {"action": "track_kind", "kind": "nope", "on": True}) == {
        "error": "Bad request.",
        "code": "request.bad",
    }
    assert refused(tools, "cargo", {"action": "not_bought", "id": "nope"})["code"] == (
        "tools.isnt_in_records"
    )
    assert refused(tools, "cargo", {"action": "sale", "id": "nope"})["code"] == (
        "sales.answered_already"
    )
    # A ship is never on you (decision 405.1), and a commodity is asked for by the SCU (405.2).
    racer = next(t["id"] for t in tools.tool("cargo").state()["things"] if t["name"] == "Racer")
    assert refused(tools, "cargo", {"action": "move", "id": racer, "place": "on me"}) == {
        "error": "You can't carry a ship. Where is it?",
        "code": "cargo.cant_carry_ship",
    }
    with tools.store.write() as db:
        lot = tools.ledger.add(
            db, "commodity", "Example Scrap", t=1, source="entered", amount=2.5, unit="SCU"
        )
        tools.ledger.set_came(db, lot, {})
    told = refused(tools, "cargo", {"action": "used", "id": lot, "amount": 9})
    assert told == {
        "error": "How much? You have 2.50 SCU.",
        "code": "tools.how_much",
        "values": {"scu": 2.5},
    }
    assert refused(tools, "shopping", {"action": "count", "need": "nope", "purchase": "x"})[
        "code"
    ] == ("shopping.line_gone")


def test_the_public_lists_say_why_with_a_code():
    """The Market's lists: why they couldn't be fetched is in their state, with the code
    beside it, and gone with the reason."""
    from starglance.publiclists import PublicLists

    lists = PublicLists()
    assert lists.state()["uex"]["error"] is None and "error_code" not in lists.state()["uex"]
    lists._failed(errors.said("UEX is busy", "lists.uex_busy"), 60)
    said = lists.state()["uex"]
    assert (said["error"], said["error_code"]) == ("UEX is busy", "lists.uex_busy")
    assert catalog()["lists.uex_busy"] == "UEX is busy"


def test_show_on_other_devices_refuses_with_codes(tmp_path, monkeypatch):
    """A device that isn't paired, and the PC's own settings for devices."""
    from starglance.lanview import LanView

    async def main():
        local = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        lan = LanView(local, announce=str)
        lan.settings.port = 0
        await lan.start()
        try:
            url = f"http://127.0.0.1:{lan.port}"
            async with aiohttp.ClientSession() as http, http.get(f"{url}/api/state") as r:
                assert r.status == 401
                assert await r.json() == {
                    "error": "This device isn't paired.",
                    "code": "device.not_paired",
                }
            with pytest.raises(ValueError, match="No such device.") as unknown:
                await lan.set_device("nope", actions=True)
            assert unknown.value.said == {"error": "No such device.", "code": "device.unknown"}
            lan._failed(
                errors.said(
                    "Port {port} (HTTPS) is in use or blocked.",
                    "device.https_port_blocked",
                    port=8742,
                )
            )
            state = lan.state()
            assert state["error"] == "Port 8742 (HTTPS) is in use or blocked."
            assert state["error_code"] == "device.https_port_blocked"
            assert state["error_values"] == {"port": 8742}
            notices: list = []
            local.pipeline.subscribe(lambda kind, payload: notices.append((kind, payload)))
            device = lanview.Device(
                id="ab12", name="Chrome on a tablet", key_hash="", paired=0, seen=0
            )
            lan._changed(device, "changed your layouts", "/api/layouts")
            # The notice is the one it was; its code goes with it onto the socket.
            said = {"device": "Chrome on a tablet", "text": "changed your layouts"}
            assert notices[-1] == ("device_action", said)
            page = _Client(None)  # type: ignore[arg-type]
            page.push(*notices[-1])
            assert json.loads(page.messages[-1]) == {
                "type": "device_action",
                **said,
                "text_code": "notice.changed_layouts",
            }
            who = errors.said("You, on {org}'s page", "notice.you_on_fleet_page", org="Example Org")
            page.push(
                "device_action",
                errors.Notice(
                    {"device": who["error"], "action": "v_lights"}, errors.beside(who, "device")
                ),
            )
            assert json.loads(page.messages[-1]) == {
                "type": "device_action",
                "device": "You, on Example Org's page",
                "action": "v_lights",
                "device_code": "notice.you_on_fleet_page",
                "device_values": {"org": "Example Org"},
            }
            device_page = _Client(None, remote=True)  # type: ignore[arg-type]
            device_page.push(*notices[-1])
            assert not device_page.messages, "the PC's own notice"
        finally:
            await lan.stop()

    asyncio.run(main())


if __name__ == "__main__":
    write()
    print(f"Wrote {len(catalog())} codes to {CATALOG}")
