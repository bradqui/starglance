"""The spec's decisions and the places that cite them (spec decision 226.1): every decision a
comment, a doc or a guide page names exists in docs/SPEC.md, none is defined twice, and the
numbered list stays as it was (new ones carry their pull request's number)."""

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
_spec = importlib.util.spec_from_file_location("pullreq_for_decisions", ROOT / "tools/pullreq.py")
pullreq = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = pullreq  # dataclasses look their module up
_spec.loader.exec_module(pullreq)

FOLDERS = (
    "agent",
    "hub",
    "shared",
    "web/src",
    "web/demo",
    "tests",
    "tools",
    "docs",
    "site",
    "deploy",
    "packaging",
    "brand",
    ".github",
)
KINDS = {".py", ".md", ".ts", ".svelte", ".css", ".mts", ".mjs", ".cjs", ".js", ".yml", ".toml"}
SKIP = {"node_modules", "dist", "cache", "public", "__pycache__", ".venv", ".temp"}
MADE_UP = {"tests/test_pullreq.py", "tests/test_decisions.py"}  # examples, not citations

NUMBER = r"\d+(?:\.\d+)?(?![\d%]|\.\d)"  # not a version (1.4.1) or a share (2.2%)
ONE = re.compile(rf"\bdecision\s+({NUMBER})", re.I)
SEVERAL = re.compile(
    rf"\bdecisions\s+({NUMBER}(?:(?:\s*,\s*(?:and\s+)?|\s+and\s+|\s+to\s+|\s*[-–]\s*){NUMBER})*)",
    re.I,
)
RANGE = re.compile(rf"({NUMBER})(?:\s+to\s+|\s*[-–]\s*)({NUMBER})")


def files():
    yield from ROOT.glob("*.md")
    for folder in FOLDERS:
        for path in (ROOT / folder).rglob("*"):
            if path.suffix in KINDS and path.is_file() and not SKIP & set(path.parts):
                yield path


def cited(text: str) -> set[str]:
    """Every decision a text names: "decision 63", "decisions 36, 39 and 40", "decisions 77 to
    82" (each one of a range of whole numbers)."""
    out = set(ONE.findall(text))
    for run in SEVERAL.findall(text):
        for first, last in RANGE.findall(run):
            if "." not in first and "." not in last:
                out.update(str(n) for n in range(int(first), int(last) + 1))
        out.update(re.findall(NUMBER, run))
    return out


def test_citations_are_read():
    assert cited("spec decision 63; decisions 36, 39 and 40.") == {"63", "36", "39", "40"}
    assert cited("(decisions 77 to 80)") == {"77", "78", "79", "80"}
    assert cited("Decision 231.2, and decisions 60 and 231.1") == {"231.2", "60", "231.1"}
    assert cited("decision 64. Crew are next") == {"64"}
    assert cited("a decision made in 2026") == set()
    # One decision, then figures: not a list. Nor is a version or a share a decision.
    assert cited("2.6% at 50 with decision 79, 2.2% at 60, 40 a second") == {"79"}
    assert cited("since decision 1.4.1 and decisions 2, 3.5%") == {"2"}


def test_the_list_is_whole_and_no_decision_is_defined_twice():
    found = pullreq.decisions((ROOT / "docs" / "SPEC.md").read_text(encoding="utf-8"))
    assert found.listed == list(range(1, pullreq.LAST_LISTED + 1))
    assert len(found.numbered) == len(set(found.numbered))
    assert all(pull > 0 and n > 0 for pull, n in found.numbered)


def test_every_decision_cited_exists():
    known = pullreq.decisions((ROOT / "docs" / "SPEC.md").read_text(encoding="utf-8")).names()
    unknown = {}
    for path in files():
        name = path.relative_to(ROOT).as_posix()
        if name in MADE_UP:
            continue
        missing = cited(path.read_text(encoding="utf-8", errors="replace")) - known
        if missing:
            unknown[name] = sorted(missing)
    assert not unknown, f"cited, but not in docs/SPEC.md: {unknown}"
