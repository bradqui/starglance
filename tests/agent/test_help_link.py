"""The Discord help link is the same everywhere: the agent (tray, installed-apps entry), the
pages (web/src/lib/help.ts), the docs site, the README and GitHub's new-issue page."""

import re
from pathlib import Path

import starglance

ROOT = Path(__file__).parents[2]
INVITE = re.compile(r"https://discord\.gg/[A-Za-z0-9]+")


def links(path: Path) -> set[str]:
    return set(INVITE.findall(path.read_text(encoding="utf-8")))


def test_the_link_is_a_discord_invite():
    assert INVITE.fullmatch(starglance.DISCORD_URL)


def test_the_pages_and_the_docs_site_use_the_same_link():
    for path in (ROOT / "web/src/lib/help.ts", ROOT / "site/.vitepress/config.mts"):
        assert links(path) == {starglance.DISCORD_URL}, path


def test_every_discord_invite_in_the_docs_is_ours():
    docs = [*(ROOT / "site").glob("**/*.md"), *ROOT.glob("*.md")]
    for path in [*docs, ROOT / ".github/ISSUE_TEMPLATE/config.yml"]:
        if "node_modules" not in path.parts:
            assert links(path) <= {starglance.DISCORD_URL}, path
