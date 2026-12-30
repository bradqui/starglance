"""A pull request's notes and numbers (spec decision 226.1).

Two pull requests open at once used to take the same decision number and write at the same
spot in CHANGELOG.md. So a decision's number is its pull request's (231.1, 231.2), and what
players will notice is written in the pull request's description, under "## Changelog", and
gathered from there when a release is made.

    uv run python tools/pullreq.py check --pr 231      # this branch, before asking for review
    uv run python tools/pullreq.py changelog           # at release: notes since the last Stable
    uv run python tools/pullreq.py changelog --write   # ... into CHANGELOG.md's Unreleased section

Notes under "### The website" go to the site's own changelog (site/changelog.md) instead, so
CHANGELOG.md, and with it the release, its announcement, and the app's What's new, holds
only what changed in the app and the hub (decision 277.1).

`check` is what the Pull request workflow runs. Standard library only: CI runs it with the
runner's own Python. `changelog` asks GitHub for each description through the `gh` CLI.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = "docs/SPEC.md"
CHANGELOG = "CHANGELOG.md"
SITE_CHANGELOG = "site/changelog.md"
WEBSITE = "The website"
"""The heading a pull request writes the website's notes under: they go to SITE_CHANGELOG."""

LAST_LISTED = 104
"""Decisions 1 to this one are the spec's numbered list; later ones carry their pull
request's number."""

TOGETHER = "Brings together"
"""The heading a pull request lists the pull requests it gathers under. Their decisions keep
the numbers they were written with (decision 419.1)."""

OTHER = "Other changes"
"""Where notes written under no heading go; whoever makes the release moves them."""

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_RULE = re.compile(r"\s*(-{3,}|\*{3,}|_{3,})\s*")
_NONE = {"none", "n/a", "nothing"}
_ATTRIBUTION = "\U0001f916"  # the line a coding assistant ends a description with
_LISTED = re.compile(r"^(\d+)\. \S", re.M)  # a withdrawn one has no bold title
_NUMBERED = re.compile(r"^\*\*(\d+)\.(\d+)\. ", re.M)
_SECTION = re.compile(r"^## \d+\. Decisions[ \t]*$", re.M)


# ---- the spec's decisions


@dataclass
class Decisions:
    listed: list[int] = field(default_factory=list)  # 1. 2. 3. as written, in order
    numbered: list[tuple[int, int]] = field(default_factory=list)  # (pull request, n)

    def names(self) -> set[str]:
        return {str(n) for n in self.listed} | {f"{p}.{n}" for p, n in self.numbered}


def decisions(spec: str) -> Decisions:
    """The decisions docs/SPEC.md defines, from its Decisions section."""
    start = _SECTION.search(spec)
    if not start:
        return Decisions()
    rest = spec[start.end() :]
    end = re.search(r"^## ", rest, re.M)
    text = rest[: end.start()] if end else rest
    return Decisions(
        listed=[int(n) for n in _LISTED.findall(text)],
        numbered=[(int(p), int(n)) for p, n in _NUMBERED.findall(text)],
    )


# ---- a description's Changelog section


def changelog_section(body: str | None) -> str | None:
    """What a description says under its "Changelog" heading: up to the next heading of that
    level or above, a rule, or the end. None when there is no such heading; comments (the
    template's hints) don't count as text."""
    return _section(body, "Changelog")


def together(body: str | None) -> set[int]:
    """The pull requests a description says it brings together, under that heading: every
    #number written there. Empty when it has no such heading (decision 419.1)."""
    return {int(n) for n in re.findall(r"#(\d+)\b", _section(body, TOGETHER) or "")}


def _section(body: str | None, name: str) -> str | None:
    lines = _COMMENT.sub("", body or "").replace("\r\n", "\n").split("\n")
    found: list[str] | None = None
    level = 0
    for line in lines:
        heading = _HEADING.match(line)
        if found is None:
            if heading and heading.group(2).strip().lower() == name.lower():
                found, level = [], len(heading.group(1))
            continue
        if heading and len(heading.group(1)) <= level:
            break
        if _RULE.fullmatch(line) or line.startswith(_ATTRIBUTION):
            break
        found.append(line.rstrip())
    return None if found is None else "\n".join(found).strip("\n")


def split_site(found: dict[str, list[str]]) -> tuple[dict[str, list[str]], list[str]]:
    """Gathered notes -> (the app's and the hub's, the website's)."""
    app: dict[str, list[str]] = {}
    site: list[str] = []
    for name, blocks in found.items():
        if name.casefold() == WEBSITE.casefold():
            site.extend(blocks)
        else:
            app[name] = blocks
    return app, site


def _says_none(text: str) -> bool:
    return text.strip().lower().rstrip(".") in _NONE


def notes(section: str | None) -> str:
    """A section's notes, word for word; empty when it says there are none. None says it for
    the heading it's under, so the others keep theirs."""
    kept: list[str] = []
    first = True  # nothing yet under this heading
    for line in (section or "").strip().split("\n"):
        if _HEADING.match(line):
            first = True
        elif first and line.strip():
            first = False
            if _says_none(line):
                continue
        kept.append(line)
    text = "\n".join(kept).strip()
    return text if groups(text) else ""


def none_and_more(section: str) -> bool:
    """Whether None is followed by other text under the same heading, which would be printed."""
    for _, under in groups(section):
        first, _, rest = under.strip().partition("\n")
        if _says_none(first) and rest.strip():
            return True
    return False


def groups(text: str) -> list[tuple[str, str]]:
    """Notes split at their headings: (heading, what's under it); "" for what comes before any."""
    out: list[tuple[str, list[str]]] = [("", [])]
    for line in text.split("\n"):
        heading = _HEADING.match(line)
        if heading:
            out.append((heading.group(2).strip(), []))
        else:
            out[-1][1].append(line)
    return [(name, "\n".join(lines).strip("\n")) for name, lines in out if "".join(lines).strip()]


# ---- check: one pull request


def _same(a: str, b: str) -> bool:
    return a.replace("\r\n", "\n") == b.replace("\r\n", "\n")


def check(
    *,
    pr: int | None,
    body: str | None,
    spec: str,
    base_spec: str,
    changelog: str,
    base_changelog: str,
    branch: str = "",
    author: str = "",
    site_changelog: str = "",
    base_site_changelog: str = "",
) -> list[str]:
    """What's wrong with a pull request's notes and numbers; empty when nothing is. `body` None
    skips the description (a run before the pull request exists)."""
    problems: list[str] = []
    release = branch.startswith("release/")
    bot = author.endswith("[bot]")

    if body is not None and not release and not bot:
        section = changelog_section(body)
        if section is None:
            problems.append(
                'The description has no "## Changelog" section. Add one saying what players and '
                "admins will notice, as it should read in the release notes, or None."
            )
        elif not section.strip():
            problems.append(
                "The description's Changelog section is empty. Write what players and admins "
                "will notice, or None if they won't notice anything."
            )
        elif none_and_more(section):
            problems.append(
                "The description's Changelog section says None and then more under the same "
                "heading: leave only None there, and put the rest above the Changelog section."
            )

    if not release and not _same(changelog, base_changelog):
        problems.append(
            f"{CHANGELOG} is changed here. Put the note in the description's Changelog section "
            "instead: the release's pull request gathers them (tools/pullreq.py changelog)."
        )
    if not release and base_site_changelog and not _same(site_changelog, base_site_changelog):
        problems.append(
            f"{SITE_CHANGELOG} is changed here. Put the note in the description's Changelog "
            f'section, under "### {WEBSITE}": the release\'s pull request gathers them.'
        )

    now, before = decisions(spec), decisions(base_spec)
    if len(now.listed) > max(len(before.listed), LAST_LISTED):
        problems.append(
            f"{SPEC} has a decision added to the numbered list. The list ends at {LAST_LISTED}: "
            "write new ones as **<pull request>.<n>. Title (date):** paragraphs after it."
        )
    seen: set[tuple[int, int]] = set()
    for number in now.numbered:
        if number in seen:
            problems.append(f"{SPEC} has decision {number[0]}.{number[1]} twice.")
        seen.add(number)
    # A pull request that gathers earlier ones keeps their decisions' numbers, which the code
    # and the docs already cite: it names them in its description (decision 419.1). Only an
    # earlier pull request can be one, so nobody takes a number that doesn't exist yet.
    gathered = {p for p in together(body) if pr is not None and p < pr}
    for p, n in sorted(set(now.numbered) - set(before.numbered)):
        if pr is not None and p != pr and p not in gathered:
            problems.append(
                f"Decision {p}.{n} is new here, and this is pull request {pr}: number it "
                f"{pr}.{n}, in {SPEC} and wherever it's cited. (If this pull request gathers "
                f'#{p}, list it in the description under "## {TOGETHER}".)'
            )
    return problems


# ---- changelog: every pull request since the last release


@dataclass
class Pull:
    number: int
    title: str = ""
    body: str = ""
    author: str = ""
    bot: bool = False


@dataclass
class Gathered:
    groups: dict[str, list[str]] = field(default_factory=dict)  # heading -> one text per pull
    quiet: list[Pull] = field(default_factory=list)  # said None
    missing: list[Pull] = field(default_factory=list)  # a person's, with no section


def numbers(subjects: list[str]) -> list[int]:
    """Pull request numbers from the subjects of main's own commits (merges and squashes)."""
    out: list[int] = []
    for subject in subjects:
        found = re.match(r"Merge pull request #(\d+)\b", subject) or re.search(
            r"\(#(\d+)\)$", subject
        )
        if found and int(found.group(1)) not in out:
            out.append(int(found.group(1)))
    return out


def gather(pulls: list[Pull]) -> Gathered:
    out = Gathered()
    for pull in pulls:
        section = changelog_section(pull.body)
        if section is None:
            if not pull.bot:
                out.missing.append(pull)
            continue
        text = notes(section)
        if not text:
            out.quiet.append(pull)
            continue
        for name, under in groups(text):
            out.groups.setdefault(name or OTHER, []).append(under)
    return out


def _bullet(line: str) -> bool:
    return line.lstrip().startswith(("- ", "* "))


def _join(blocks: list[str]) -> str:
    """Notes under one heading: lists run on as one list, anything else gets a blank line."""
    text = ""
    for block in blocks:
        if not block:
            continue
        if not text:
            text = block
        elif _bullet(text.rsplit("\n", 1)[-1]) and _bullet(block.split("\n", 1)[0]):
            text += "\n" + block
        else:
            text += "\n\n" + block
    return text


def render(found: dict[str, list[str]]) -> str:
    return "\n\n".join(f"### {name}\n\n{_join(blocks)}" for name, blocks in found.items() if blocks)


def merge_into(changelog: str, found: dict[str, list[str]]) -> str:
    """CHANGELOG.md with the gathered notes in its Unreleased section (made if there is none,
    above the newest release). A note already there, word for word, isn't added again."""
    newline = "\r\n" if "\r\n" in changelog else "\n"
    lines = changelog.replace("\r\n", "\n").split("\n")
    releases = [i for i, line in enumerate(lines) if line.startswith("## ")]
    start = next((i for i in releases if lines[i][3:].strip().lower() == "unreleased"), None)
    if start is None:
        at = releases[0] if releases else len(lines)
        lines[at:at] = ["## Unreleased", ""]
        start, end = at, at + 2
    else:
        end = next((i for i in releases if i > start), len(lines))

    present = {line.strip() for line in lines[start + 1 : end] if line.strip()}
    existing = groups("\n".join(lines[start + 1 : end]))
    merged: dict[str, list[str]] = {name: [under] for name, under in existing}
    by_key = {name.casefold(): name for name in merged}
    for name, blocks in found.items():
        fresh = []
        for block in blocks:
            kept = [line for line in block.split("\n") if line.strip() not in present]
            block = "\n".join(kept).strip("\n")
            if block.strip():
                fresh.append(block)
        if fresh:
            merged.setdefault(by_key.setdefault(name.casefold(), name), []).extend(fresh)

    intro = merged.pop("", [])
    body = "\n\n".join(part for part in (_join(intro), render(merged)) if part)
    lines[start + 1 : end] = ["", *body.split("\n"), ""] if body else [""]
    return newline.join(lines)


# ---- git and GitHub


def _git(*args: str, cwd: Path = ROOT) -> str:
    done = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=False
    )
    if done.returncode:
        raise SystemExit(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout


def _read(path: str) -> str:
    """A file in this checkout; empty if it isn't there."""
    file = ROOT / path
    return file.read_text(encoding="utf-8") if file.exists() else ""


def _at(ref: str, path: str) -> str:
    """A file as it is at a commit; empty if it isn't there."""
    done = subprocess.run(
        ["git", "show", f"{ref}:{path}"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return done.stdout if done.returncode == 0 else ""


def _gh(number: int) -> Pull:
    done = subprocess.run(
        ["gh", "pr", "view", str(number), "--json", "number,title,body,author"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if done.returncode:
        raise SystemExit(f"gh pr view {number}: {done.stderr.strip()}")
    data = json.loads(done.stdout)
    author = data.get("author") or {}
    return Pull(
        number=number,
        title=data.get("title") or "",
        body=data.get("body") or "",
        author=author.get("login") or "",
        bot=bool(author.get("is_bot")),
    )


def _check(args: argparse.Namespace) -> int:
    base = args.base or _git("merge-base", "HEAD", "origin/main").strip()
    body: str | None = None
    author = args.author
    if args.body_file:
        body = Path(args.body_file).read_text(encoding="utf-8")
    elif "PR_BODY" in os.environ:
        body = os.environ["PR_BODY"]
    elif args.pr is not None:
        pull = _gh(args.pr)
        body, author = pull.body, author or (f"{pull.author}[bot]" if pull.bot else pull.author)
    problems = check(
        pr=args.pr,
        body=body,
        spec=(ROOT / SPEC).read_text(encoding="utf-8"),
        base_spec=_at(base, SPEC),
        changelog=(ROOT / CHANGELOG).read_text(encoding="utf-8"),
        base_changelog=_at(base, CHANGELOG),
        site_changelog=_read(SITE_CHANGELOG),
        base_site_changelog=_at(base, SITE_CHANGELOG),
        branch=args.branch or _git("rev-parse", "--abbrev-ref", "HEAD").strip(),
        author=author,
    )
    for problem in problems:
        print(f"::error::{problem}" if os.environ.get("GITHUB_ACTIONS") else f"- {problem}")
    if body is None and not problems:
        print("Numbers are fine. The description wasn't checked: there's no pull request yet.")
    elif not problems:
        print("Notes and numbers are fine.")
    return 1 if problems else 0


def _changelog(args: argparse.Namespace) -> int:
    # The last Stable release: a release's notes cover its betas too.
    last = ("describe", "--tags", "--abbrev=0", "--match", "v*", "--exclude", "*-*", args.ref)
    since = args.since or _git(*last)
    since = since.strip()
    log = _git("log", f"{since}..{args.ref}", "--first-parent", "--reverse", "--format=%s")
    pulls = [_gh(number) for number in numbers(log.splitlines())]
    found = gather(pulls)
    say = sys.stderr
    print(f"{len(pulls)} pull requests merged since {since}.", file=say)
    for pull in found.missing:
        print(f"  no Changelog section: #{pull.number} {pull.title}", file=say)
    for pull in found.quiet:
        print(f"  nothing to note:      #{pull.number} {pull.title}", file=say)
    app, site = split_site(found.groups)
    if args.write:
        for name, notes_here in ((CHANGELOG, app), (SITE_CHANGELOG, {"": site} if site else {})):
            path = ROOT / name
            text = path.read_bytes().decode("utf-8")
            path.write_bytes(merge_into(text, notes_here).encode("utf-8"))
            print(f"Wrote {name}'s Unreleased section.", file=say)
    else:
        if hasattr(sys.stdout, "reconfigure"):  # a Windows console's own code page
            sys.stdout.reconfigure(encoding="utf-8")
        print(render(app))
        if site:
            print(f"\n---- {WEBSITE}, for {SITE_CHANGELOG}:\n\n{_join(site)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    one = sub.add_parser("check", help="a pull request's Changelog section and decision numbers")
    one.add_argument("--pr", type=int, help="its number; without one only the files are checked")
    one.add_argument("--base", help="the commit it's compared with (default: where it left main)")
    one.add_argument("--body-file", help="its description, from a file (else $PR_BODY, else gh)")
    one.add_argument("--branch", default="", help="its branch (release/* writes the changelog)")
    one.add_argument("--author", default="", help="who opened it (bots write no notes)")
    one.set_defaults(run=_check)

    many = sub.add_parser("changelog", help="the notes of pull requests since the last Stable")
    many.add_argument("--since", help="the tag to start after (default: the last Stable release)")
    many.add_argument("--ref", default="origin/main", help="up to here (default: origin/main)")
    many.add_argument("--write", action="store_true", help=f"put them in {CHANGELOG}'s Unreleased")
    many.set_defaults(run=_changelog)

    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
