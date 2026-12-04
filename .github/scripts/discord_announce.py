"""Build the Discord post for a release: the header image, then that version's changelog.

    python3 .github/scripts/discord_announce.py <version> <release url> whatsnew.md [image url]

Discord shows an embed's image under its text, so the header is an embed of its own, first.
Discord embeds don't show ### headings, so they become bold lines. A description holds at
most 4096 characters: a longer section is cut after the last whole line that fits, before
"More in the release notes", and the download line always ends the post.
"""

import json
import re
import sys

LIMIT = 4000  # under Discord's 4096, with room to spare
COLOR = 0x5FD4E8  # the brand's cyan (brand/README.md)


def body(markdown: str) -> str:
    """The section as Discord shows it: headings as bold lines."""
    return re.sub(r"^#{2,4} (.*)$", r"**\1**", markdown.strip(), flags=re.M)


def is_heading(line: str) -> bool:
    return line.startswith("**") and line.endswith("**") and len(line) > 4


def fit(text: str, url: str, limit: int = LIMIT) -> str:
    """`text` with the download line at its end, cut to whole lines if it's too long."""
    download = f"[Download and notes]({url}) · or use **Update** in the app."
    whole = f"{text}\n\n{download}"
    if len(whole) <= limit:
        return whole
    more = f"More in the [release notes]({url})."
    room = limit - len(f"\n\n{more}\n\n{download}")
    kept: list[str] = []
    used = 0
    for line in text.split("\n"):
        cost = len(line) + (1 if kept else 0)
        if used + cost > room:
            if not kept:  # the first line alone is too long: cut it at a word
                kept.append(line[: room - 1].rsplit(" ", 1)[0] + "…")
            break
        kept.append(line)
        used += cost
    # Don't end on a heading with nothing under it, or on blank lines.
    while kept and (not kept[-1].strip() or is_heading(kept[-1].strip())):
        kept.pop()
    return "\n".join(kept) + f"\n\n{more}\n\n{download}"


def payload(version: str, url: str, markdown: str, image: str | None = None) -> dict:
    text = {
        "title": f"Starglance {version} is out",
        "url": url,
        "color": COLOR,
        "description": fit(body(markdown), url),
    }
    header = [{"color": COLOR, "image": {"url": image}}] if image else []
    return {"username": "Starglance", "embeds": [*header, text]}


if __name__ == "__main__":
    version, url, path = sys.argv[1:4]
    image = sys.argv[4] if len(sys.argv) > 4 else None
    with open(path, encoding="utf-8") as fh:
        # ASCII JSON (\u escapes): the same to Discord, and safe on any console's code page.
        print(json.dumps(payload(version, url, fh.read(), image)))
