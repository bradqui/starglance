"""A pull request's notes and numbers (tools/pullreq.py, spec decision 226.1): the Changelog
section of a description, the check the Pull request workflow runs, and gathering the notes
for a release. The decisions named here are made up."""

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
_spec = importlib.util.spec_from_file_location("pullreq_tool", ROOT / "tools" / "pullreq.py")
pullreq = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = pullreq  # dataclasses look their module up
_spec.loader.exec_module(pullreq)

Pull = pullreq.Pull

SPEC = """# Spec

## 11. Decisions
1. **First (2026-01-01):** one.
2. **Second (2026-01-02):** two.
"""
LOG = """# Changelog

Intro.

## 1.0.0 (2026-01-01)

### Fixes

- **Old fix.** Words.
"""
NOTE = "- **Hide not in game.** Only players in the game have a card."


def body(section: str) -> str:
    return (
        f"## What and why\n\nA change.\n\n## Changelog\n\n{section}\n\n## Checked\n\n- [x] tests\n"
    )


def check(**over):
    given = dict(
        pr=231,
        body=body(NOTE),
        spec=SPEC,
        base_spec=SPEC,
        changelog=LOG,
        base_changelog=LOG,
        branch="feat/x",
        author="rook",
    )
    return pullreq.check(**{**given, **over})


# ---- the section


def test_section_is_what_stands_under_the_heading():
    assert pullreq.changelog_section(body(NOTE)) == NOTE
    assert pullreq.changelog_section("## What and why\n\nNo notes here.") is None
    assert pullreq.changelog_section(None) is None
    # Its own headings stay; a heading of its level, a rule or an assistant's last line ends it.
    grouped = "### Fixes\n\n- One.\n\n### New\n\n- Two."
    assert pullreq.changelog_section(body(grouped)) == grouped
    assert pullreq.changelog_section(f"# Changelog\r\n\r\n{NOTE}\r\n\r\n---\r\nmore") == NOTE
    assert pullreq.changelog_section(f"## Changelog\n{NOTE}\n\n\U0001f916 Generated") == NOTE


def test_hints_are_not_notes():
    assert pullreq.changelog_section(body("<!-- what players\nwill notice -->")) == ""
    assert pullreq.notes("None") == pullreq.notes("none.") == pullreq.notes("N/A") == ""
    assert pullreq.notes(NOTE) == NOTE


SITE_ONLY = "None\n\n### The website\n\n- New screenshots."
REMARK = "None\n\n(It isn't in a release yet, so nobody has seen this.)"
STARTS_WITH_IT = "None of your layouts change.\n\n- **A fix.** Words."


def test_none_is_for_the_heading_its_under():
    assert pullreq.notes(SITE_ONLY) == "### The website\n\n- New screenshots."
    both = f"### Fixes\n\n{NOTE}\n\n### The website\n\nNone."
    assert pullreq.groups(pullreq.notes(both)) == [("Fixes", NOTE)]
    assert pullreq.notes("None\n\n### The website\n\nNone") == ""
    # Only the word by itself, first: a note that begins with it, or has it further on, stays.
    for note in (STARTS_WITH_IT, "- None", f"{NOTE}\n\nNone", "Nothing changes on a phone."):
        assert pullreq.notes(note) == note


def test_none_is_never_printed_in_a_releases_notes():
    found = pullreq.gather(
        [
            Pull(1, "Screenshots", body(SITE_ONLY)),
            Pull(2, "Remark", body(REMARK)),
            Pull(3, "Neither", body("None\n\n### The website\n\nNone")),
            Pull(4, "Cards", body(NOTE)),
        ]
    )
    app, site = pullreq.split_site(found.groups)
    assert site == ["- New screenshots."]
    # A merged description's remark is still a note, until it's edited.
    assert pullreq.render(app) == (
        f"### {pullreq.OTHER}\n\n(It isn't in a release yet, so nobody has seen this.)\n\n{NOTE}"
    )
    assert [pull.number for pull in found.quiet] == [3]


def test_the_template_asks_for_the_section_and_fails_until_it_is_filled_in():
    template = (ROOT / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
    assert pullreq.changelog_section(template) == ""
    assert any("empty" in problem for problem in check(body=template))


# ---- the check


def test_a_filled_in_pull_request_passes():
    assert check() == []
    assert check(body=body("None")) == []


def test_none_and_then_more_is_refused():
    under = f"{NOTE}\n\n### The website\n\n{REMARK}"
    for section in (REMARK, "None.\n- **A fix.** Words.", under):
        (problem,) = check(body=body(section))
        assert "leave only None" in problem
    for section in (SITE_ONLY, STARTS_WITH_IT, "None\n\n<!-- a hint -->"):
        assert check(body=body(section)) == []


def test_the_section_is_required_of_people_on_feature_branches():
    assert any("no" in p and "Changelog" in p for p in check(body="## What and why\n\nx"))
    assert any("empty" in p for p in check(body=body("")))
    assert check(body="Bumps a package.", author="dependabot[bot]") == []
    assert check(body="Release 1.1.0", branch="release/1.1.0") == []
    assert check(body=None) == []  # before the pull request exists


def test_only_a_release_writes_the_changelog():
    edited = LOG.replace("## 1.0.0", f"## Unreleased\n\n{NOTE}\n\n## 1.0.0")
    assert any("CHANGELOG.md is changed" in p for p in check(changelog=edited))
    assert check(changelog=edited, branch="release/1.1.0", body="Release") == []
    assert check(changelog=LOG.replace("\n", "\r\n")) == []  # a Windows checkout


def test_new_decisions_carry_the_pull_requests_number():
    def spec(*added):
        return SPEC + "".join(f"\n**{n}. Title (2026-02-01):** words.\n" for n in added)

    assert check(spec=spec("231.1", "231.2")) == []
    assert any("231.1" in p for p in check(spec=spec("230.1")))
    assert any("twice" in p for p in check(spec=spec("231.1", "231.1")))
    # One merged before stays as it is, and a run with no number only checks the shape.
    assert check(spec=spec("230.1", "231.1"), base_spec=spec("230.1")) == []
    assert check(pr=None, body=None, spec=spec("999.1")) == []


def test_a_pull_request_that_gathers_others_keeps_their_decisions_numbers():
    def spec(*added):
        return SPEC + "".join(f"\n**{n}. Title (2026-02-01):** words.\n" for n in added)

    def gathers(*pulls):
        listed = "".join(f"- #{n}: a part.\n" for n in pulls)
        return f"## Brings together\n\n{listed}\n## Changelog\n\n{NOTE}\n"

    # Decision 419.1: the ones it lists, and its own.
    assert pullreq.together(gathers(228, 230)) == {228, 230}
    assert check(body=gathers(228, 230), spec=spec("228.1", "230.1", "230.2", "231.1")) == []
    # One it doesn't list is still wrong, and so is one with nothing listed at all.
    assert any("229.1" in p for p in check(body=gathers(228), spec=spec("228.1", "229.1")))
    assert any("230.1" in p for p in check(spec=spec("230.1")))
    # A number written anywhere else in the description gathers nothing.
    said = f"Follows #230.\n\n## Changelog\n\n{NOTE} (#230)\n"
    assert any("230.1" in p for p in check(body=said, spec=spec("230.1")))
    # Only an earlier pull request: nobody takes a number that doesn't exist yet.
    assert any("240.1" in p for p in check(body=gathers(240), spec=spec("240.1")))
    # The same number twice is still twice.
    assert any("twice" in p for p in check(body=gathers(230), spec=spec("230.1", "230.1")))


def test_the_numbered_list_is_closed(monkeypatch):
    monkeypatch.setattr(pullreq, "LAST_LISTED", 2)
    grown = SPEC + "3. **Third (2026-02-01):** three.\n"
    assert any("numbered list" in p for p in check(spec=grown))
    assert pullreq.decisions(grown).listed == [1, 2, 3]
    assert pullreq.decisions(SPEC + "\n**231.1. T (2026-02-01):** w.\n").names() == {
        "1",
        "2",
        "231.1",
    }


# ---- gathering for a release


def test_pull_request_numbers_come_from_mains_own_commits():
    subjects = [
        "Merge pull request #219 from example/security",
        "Fleet cards: Hide not in game (#225)",
        "Merge pull request #219 from example/security",
        "Docs: a commit with no pull request",
    ]
    assert pullreq.numbers(subjects) == [219, 225]


def test_notes_are_gathered_word_for_word_under_their_headings():
    found = pullreq.gather(
        [
            Pull(1, "Cards", body(f"### Fleet page\n\n{NOTE}")),
            Pull(2, "Fix", body("### Fixes\n\n- **A fix.** Words.")),
            Pull(3, "Refactor", body("None")),
            Pull(4, "Another fix", body("### Fixes\n\n- **B fix.** Words.")),
            Pull(5, "No heading", body("- **Loose.** Words.")),
            Pull(6, "Forgot", "## What and why\n\nx"),
            Pull(7, "Bump", "Bumps a package.", bot=True),
        ]
    )
    assert pullreq.render(found.groups) == (
        f"### Fleet page\n\n{NOTE}\n\n"
        "### Fixes\n\n- **A fix.** Words.\n- **B fix.** Words.\n\n"
        f"### {pullreq.OTHER}\n\n- **Loose.** Words."
    )
    assert [pull.number for pull in found.quiet] == [3]
    assert [pull.number for pull in found.missing] == [6]


def test_notes_go_into_unreleased_once():
    found = {"Fixes": ["- **A fix.** Words."], "New": ["A paragraph.", "- **A thing.** Words."]}
    once = pullreq.merge_into(LOG, found)
    assert once == LOG.replace(
        "## 1.0.0",
        "## Unreleased\n\n### Fixes\n\n- **A fix.** Words.\n\n"
        "### New\n\nA paragraph.\n\n- **A thing.** Words.\n\n## 1.0.0",
    )
    assert pullreq.merge_into(once, found) == once


def test_notes_join_what_unreleased_already_holds():
    start = LOG.replace(
        "## 1.0.0",
        "## Unreleased\n\n**Update your hub.**\n\n### Fixes\n\n- **Earlier.** Words.\n\n## 1.0.0",
    ).replace("\n", "\r\n")
    out = pullreq.merge_into(start, {"fixes": ["- **A fix.** Words."], "New": ["- **N.** W."]})
    assert out == start.replace(
        "- **Earlier.** Words.\r\n",
        "- **Earlier.** Words.\r\n- **A fix.** Words.\r\n\r\n### New\r\n\r\n- **N.** W.\r\n",
    )
    assert "\n" not in out.replace("\r\n", "")


def test_the_websites_notes_are_kept_apart():
    """Decision 277.1: the website's notes go to the site's own changelog, so the release, its
    announcement and the app's What's new say only what changed in the app and the hub."""
    found = pullreq.gather(
        [
            Pull(1, "Cards", body(f"### Fleet page\n\n{NOTE}")),
            Pull(2, "Guide", body("### The website\n\n- A new page about ops.")),
            Pull(
                3,
                "Both",
                body("### Fixes\n\n- **A fix.** Words.\n\n### the website\n\n- A fixed link."),
            ),
        ]
    )
    app, site = pullreq.split_site(found.groups)
    assert pullreq.render(app) == f"### Fleet page\n\n{NOTE}\n\n### Fixes\n\n- **A fix.** Words."
    assert site == ["- A new page about ops.", "- A fixed link."]
    page = "# What changed on the site\n\nIntro.\n\n## 1.5.0 (2026-12-17)\n\n- Old.\n"
    assert pullreq.merge_into(page, {"": site}) == page.replace(
        "## 1.5.0", "## Unreleased\n\n- A new page about ops.\n- A fixed link.\n\n## 1.5.0"
    )


def test_only_a_release_writes_the_sites_changelog():
    page = "# What changed on the site\n\n## 1.5.0 (2026-12-17)\n\n- Old.\n"
    edited = page + "- New.\n"
    assert any(
        pullreq.SITE_CHANGELOG in p for p in check(site_changelog=edited, base_site_changelog=page)
    )
    assert not check(site_changelog=edited, base_site_changelog=page, branch="release/1.6.0")
    assert not check(site_changelog=page, base_site_changelog="")  # the pull request that makes it
