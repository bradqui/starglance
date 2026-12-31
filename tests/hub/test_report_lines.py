"""Every line of an op report's timeline has a code beside its English (spec decision 374.1).

The hub writes a report's timeline once, when the op ends, and keeps it. Each line was a
finished English sentence, which a page in another language can only show as it is. Now a
line carries the code that names its sentence and the values that were filled in, and the
page says it by the key ``opreport.line.<code>`` of its language files.

``ops.LINES`` is the whole list, ``{code: template}``, and ``ops.line`` the one way to make
a line. This test holds:

- ``hub/starglance_hub/report_lines.json`` equal to that list, so a change of a code or a
  sentence is a line of a diff somebody reads (a code is never renamed: reports are kept);
- a line's ``text`` equal to its template filled in, several people joined as English does;
- nothing else in ``ops.py`` making a line by hand;
- the page's English file equal to the list, key for key and word for word, with French
  beside each. ``web/lang-report.test.ts`` is the same from the page's side, through its
  reader: every code filled in reads exactly as the hub's text.

After adding a line, write the file again and look at what changed::

    uv run python -m tests.hub.test_report_lines
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from string import Formatter

import starglance_hub
from starglance_hub import ops

from ..test_error_words import as_message

HUB = Path(starglance_hub.__file__).parent
CATALOG = HUB / "report_lines.json"
LANG = HUB.parents[1] / "web" / "src" / "lang"
PREFIX = "opreport.line."

CODE = re.compile(r"[a-z][a-z0-9]*(_[a-z0-9]+)*")
"""A line's code: lowercase words joined by underscores, the last part of a key."""

LISTS = {"contract": {"who"}, "contract_titled": {"who"}}
"""The values that are a list, by code: who completed a contract (one name or, for one
shared in a group, all of them). Every other value is text."""


def write() -> None:
    CATALOG.write_text(
        json.dumps(ops.LINES, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )


def fields(template: str) -> list[str]:
    return [name for _, name, _, _ in Formatter().parse(template) if name is not None]


def sample(code: str, names: list[str]) -> dict:
    """A value for each of a code's fields: a list where the code takes one."""
    return {
        name: names if name in LISTS.get(code, ()) else f"<{name}>"
        for name in fields(ops.LINES[code])
    }


def held(report: dict) -> list[str]:
    """A written report's timeline, checked: every line has its code and values, and its
    text is the template filled in. Returns the codes, in the timeline's order."""
    for told in report["timeline"]:
        assert set(told) == {"t", "kind", "text", "code", "values"}, told
        english = {
            k: ops.and_list(v) if isinstance(v, list) else v for k, v in told["values"].items()
        }
        assert told["text"] == ops.LINES[told["code"]].format(**english), told
    return [told["code"] for told in report["timeline"]]


def test_the_catalog_file_is_the_source():
    kept = json.loads(CATALOG.read_text(encoding="utf-8"))
    gone, new = sorted(set(kept) - set(ops.LINES)), sorted(set(ops.LINES) - set(kept))
    assert kept == ops.LINES and list(kept) == list(ops.LINES), (
        "hub/starglance_hub/report_lines.json isn't what ops.LINES says "
        f"(gone: {gone}; new: {new}). Write it again with "
        "`uv run python -m tests.hub.test_report_lines` and look at the difference: a code "
        "is never renamed, and a sentence that changes its values is a new code."
    )


def test_codes_and_templates_are_ones_the_page_can_read():
    assert len(ops.LINES) >= 18
    for code, template in ops.LINES.items():
        assert CODE.fullmatch(code), code
        assert "{{" not in template and "}}" not in template, code
        for _, name, spec, conversion in Formatter().parse(template):
            if name is not None:
                assert name.isidentifier() and not spec and conversion is None, code
    assert len(set(ops.LINES.values())) == len(ops.LINES), "one sentence, one code"
    assert set(LISTS) <= set(ops.LINES)


def test_a_line_is_its_template_filled_in():
    for code, template in ops.LINES.items():
        for names in (["Rook"], ["Rook", "Ace"], ["Rook", "Ace", "Kestrel"]):
            values = sample(code, names)
            told = ops.line(7, "kind", code, **values)
            english = {k: ops.and_list(v) if isinstance(v, list) else v for k, v in values.items()}
            assert told == {
                "t": 7,
                "kind": "kind",
                "text": template.format(**english),
                "code": code,
                "values": values,
            }
    assert ops.and_list(["Rook"]) == "Rook"
    assert ops.and_list(["Rook", "Ace"]) == "Rook and Ace"
    assert ops.and_list(["Rook", "Ace", "Kestrel"]) == "Rook, Ace, and Kestrel"
    # A value is put in as it is, braces and all.
    told = ops.line(0, "contract", "contract_titled", who=["Rook"], title="{who} {0}")
    assert told["text"] == "Rook: {who} {0} done"


def test_only_line_makes_a_line():
    """No line is put together by hand: the one dict with a time and a text is ``line``'s."""
    tree = ast.parse((HUB / "ops.py").read_text(encoding="utf-8"))
    made = []
    for func in ast.walk(tree):
        if not isinstance(func, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        for node in ast.walk(func):
            if isinstance(node, ast.Dict):
                keys = {k.value for k in node.keys if isinstance(k, ast.Constant)}
                if {"t", "text"} <= keys:
                    made.append(func.name)
    assert made == ["line"]
    # And every code a call names is one of the list's.
    named = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "line"
        ):
            code = node.args[2]
            if isinstance(code, ast.Constant):
                named.add(code.value)
    assert named and named <= set(ops.LINES)


def test_the_page_has_each_lines_words():
    english = json.loads((LANG / "en.json").read_text(encoding="utf-8"))
    french = json.loads((LANG / "fr.json").read_text(encoding="utf-8"))
    have = {k[len(PREFIX) :]: v for k, v in english.items() if k.startswith(PREFIX)}
    assert have == {code: as_message(template) for code, template in ops.LINES.items()}, (
        "web/src/lang/en.json has every line as opreport.line.<code>, with the hub's "
        "template as its English, and no others"
    )
    for code in ops.LINES:
        assert french.get(PREFIX + code), f"French for {code}"
    # What stands in for somebody who left, where the hub's text says it in English.
    assert english["opreport.former"] == ops.FORMER


def test_a_name_leaves_a_lines_values_as_it_leaves_its_text():
    named = re.compile(rf"(?<![\w-]){re.escape('Rook')}(?![\w-])")
    assert ops.without_name("Rook", "Rook", named) is None
    assert ops.without_name("Ace", "Rook", named) == "Ace"
    assert ops.without_name(["Rook", "Ace", None], "Rook", named) == [None, "Ace", None]
    assert ops.without_name("Escort Rook home", "Rook", named) == "Escort a former member home"
    assert ops.without_name("Rookery", "Rook", named) == "Rookery"
    assert ops.without_name(None, "Rook", named) is None


if __name__ == "__main__":
    write()
    print(f"Wrote {len(ops.LINES)} lines to {CATALOG}")
