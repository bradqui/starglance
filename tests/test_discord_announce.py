"""The release's Discord post (.github/scripts/discord_announce.py): it fits Discord, keeps
whole lines, and always ends with the links."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / ".github" / "scripts" / "discord_announce.py"
_spec = importlib.util.spec_from_file_location("discord_announce", SCRIPT)
announce = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(announce)

URL = "https://github.com/example/starglance/releases/tag/v9.9.9"
DOWNLOAD = f"[Download and notes]({URL}) · or use **Update** in the app."
MORE = f"More in the [release notes]({URL})."
TAIL = f"\n\n{MORE}\n\n{DOWNLOAD}"


def section(bullets_app: int, bullets_hub: int = 3, size: int = 300) -> str:
    def bullet(i: int, where: str) -> str:
        return f"- **{where} change {i}.** " + ("words " * size)[: size - 20].strip()

    return "\n".join(
        [
            "A release with things in it.",
            "",
            "### App",
            "",
            *(bullet(i, "App") for i in range(bullets_app)),
            "",
            "### Hub",
            "",
            *(bullet(i, "Hub") for i in range(bullets_hub)),
        ]
    )


def test_short_section_is_posted_whole():
    text = announce.fit(announce.body(section(3)), URL)
    assert "**App**" in text and "**Hub**" in text and "### " not in text
    assert MORE not in text
    assert text.endswith(f"\n\n{DOWNLOAD}")
    assert text.count("change") == 6


def test_long_section_keeps_whole_lines_and_ends_with_the_links():
    body = announce.body(section(30))
    text = announce.fit(body, URL)
    assert len(text) <= announce.LIMIT
    assert text.endswith(TAIL)
    kept = text.removesuffix(TAIL).split("\n")
    assert all(line in body.split("\n") for line in kept)  # no line cut in half
    assert kept[-1].startswith("- ")  # ends on a bullet, not a heading or a blank


def test_never_ends_on_a_heading_with_nothing_under_it():
    # Room for everything up to the Hub heading and the blank line under it, no more.
    body = announce.body(section(12))
    lines = body.split("\n")
    room = len("\n".join(lines[: lines.index("**Hub**") + 2]))
    text = announce.fit(body, URL, limit=room + len(TAIL))
    assert "**Hub**" not in text
    assert text.removesuffix(TAIL).split("\n")[-1].startswith("- **App change 11.**")


def test_one_very_long_first_line_is_cut_at_a_word():
    text = announce.fit("word " * 2000, URL)
    assert len(text) <= announce.LIMIT
    assert text.split("\n")[0].endswith("word…")
    assert text.endswith(TAIL)


def test_the_image_is_attached_and_shown_in_the_card():
    post = announce.payload("9.9.9", URL, section(3), "release-header.png")
    assert post["attachments"] == [{"id": 0, "filename": "release-header.png"}]
    assert len(post["embeds"]) == 1
    card = post["embeds"][0]
    assert card["title"] == "Starglance 9.9.9 is out"
    assert card["color"] == announce.COLOR
    assert card["image"] == {"url": "attachment://release-header.png"}
    plain = announce.payload("9.9.9", URL, section(3))  # no image: nothing attached
    assert "attachments" not in plain and "image" not in plain["embeds"][0]


def test_the_header_image_is_in_the_repo():
    assert (ROOT / "brand" / "discord" / "release-header-1200x400.png").is_file()


def sections(changelog: str):
    """(version, text) of each release in CHANGELOG.md, as changelog.sh cuts them."""
    version, lines = None, []
    for line in changelog.splitlines():
        if line.startswith("## "):
            if version:
                yield version, "\n".join(lines).strip()
            version, lines = line.split()[1], []
        elif version:
            lines.append(line)
    if version:
        yield version, "\n".join(lines).strip()


def test_the_real_changelog_sections_fit(tmp_path):
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    released = [(v, t) for v, t in sections(changelog) if v[0].isdigit()][:5]
    assert released
    for version, text in released:
        path = tmp_path / f"{version}.md"
        path.write_text(text, encoding="utf-8")
        post = subprocess.run(
            [sys.executable, str(SCRIPT), version, URL, str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        ).stdout
        embed = json.loads(post)["embeds"][0]
        assert embed["title"] == f"Starglance {version} is out"
        assert len(embed["description"]) <= announce.LIMIT
        assert embed["description"].endswith(DOWNLOAD)
