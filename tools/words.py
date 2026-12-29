"""Every language's words, kept whole (spec decision 375.2; docs/LANGUAGES.md).

A page's words are keys in ``web/src/lang/en.json``, and every other language is a file of
the same keys. A pull request that adds or changes a string brings all of them along, and
this is the tool for the part that isn't writing the words: what's missing, what went stale,
and putting translations in where they belong.

    uv run python tools/words.py check                   # what each language lacks or has left
    uv run python tools/words.py missing de              # what German lacks, with the English
    uv run python tools/words.py missing de --out f.json # ... as a work list, with the notes
    uv run python tools/words.py changed                 # English changed since main, words not
    uv run python tools/words.py fill de done.json       # put {key: text} in, in English's order
    uv run python tools/words.py again some.key          # its English changed: translate again
    uv run python tools/words.py drop some.key           # a string that's gone: out of every file

``check`` lists, for every language, the strings it lacks and the ones English no longer
has. A string a language lacks is shown in English and is a warning, never a failure (on
GitHub, a warning on the run); only what's left over fails, as ``web/lang-files.test.ts``
does. A language that starts from another (Latin American Spanish, from Spanish) holds only
what it says differently, so nothing is ever missing from it. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORDS = ROOT / "web" / "src" / "lang"
LANGUAGES = ROOT / "web" / "src" / "lib" / "lang" / "languages.ts"
ENGLISH = "en"
NOTES = "notes"

LINE = re.compile(r'^  ("(?:[^"\\]|\\.)*"): (.*?)(,?)$')
"""One string of a language file: every file keeps one to a line."""


def written(value: object) -> str:
    """A value as the files write it: no-break spaces by their codes, so they can be seen."""
    text = json.dumps(value, ensure_ascii=False)
    return text.replace("\u00a0", "\\u00a0").replace("\u202f", "\\u202f")


def read(folder: Path, tag: str) -> dict[str, str]:
    return json.loads((folder / f"{tag}.json").read_text(encoding="utf-8"))


def tags(folder: Path) -> list[str]:
    """Every language there is a file for, but English."""
    names = sorted(p.stem for p in folder.glob("*.json"))
    return [name for name in names if name not in (ENGLISH, NOTES)]


def bases(listing: Path = LANGUAGES) -> dict[str, str]:
    """Which language fills another's gaps: ``base`` in the page's own list of languages."""
    if not listing.exists():
        return {}
    found = re.findall(
        r'\{ tag: "([^"]+)"[^}]*?base: "([^"]+)"', listing.read_text(encoding="utf-8")
    )
    return dict(found)


def missing(folder: Path, tag: str, based: dict[str, str] | None = None) -> list[str]:
    """The keys English has and the language doesn't, in English's order."""
    based = bases() if based is None else based
    if tag in based:
        return []
    have = read(folder, tag)
    return [key for key in read(folder, ENGLISH) if key not in have]


def left_over(folder: Path, tag: str) -> list[str]:
    """Keys English no longer has."""
    english = read(folder, ENGLISH)
    return [key for key in read(folder, tag) if key not in english]


def change(folder: Path, tag: str, put: dict[str, str], drop: set[str] = frozenset()) -> int:
    """Write ``put`` into a language's file and take ``drop`` out, touching no other line.

    A string the file has is replaced where it stands. A new one goes after the nearest
    string before it in English's order that the file has, so every file stays in English's
    order whatever blank lines it keeps."""
    path = folder / f"{tag}.json"
    order = list(read(folder, ENGLISH))
    place = {key: n for n, key in enumerate(order)}
    unknown = [key for key in put if key not in place]
    if unknown:
        raise SystemExit(f"{tag}: English has no such key: {', '.join(unknown[:10])}")
    lines = path.read_text(encoding="utf-8").split("\n")
    out: list[str] = []
    seen: set[str] = set()
    for line in lines:
        found = LINE.match(line)
        key = json.loads(found[1]) if found else None
        if key in drop:
            continue
        if key in put:
            line = f"  {written(key)}: {written(put[key])}{found[3]}"
        if key is not None:
            seen.add(key)
        out.append(line)
    for key in sorted((k for k in put if k not in seen), key=place.__getitem__):
        at = None
        for n, line in enumerate(out):
            found = LINE.match(line)
            if found and place.get(json.loads(found[1]), len(place)) < place[key]:
                at = n
        if at is None:
            at = next(n for n, line in enumerate(out) if line.startswith("{"))
        out.insert(at + 1, f"  {written(key)}: {written(put[key])},")
    # Every string but the last ends in a comma.
    entries = [n for n, line in enumerate(out) if LINE.match(line)]
    for n in entries:
        bare = out[n][:-1] if out[n].endswith(",") else out[n]
        out[n] = bare + ("" if n == entries[-1] else ",")
    text = "\n".join(out)
    if not text.endswith("\n"):
        text += "\n"
    json.loads(text)
    path.write_text(text, encoding="utf-8", newline="\n")
    return len(put)


def before(ref: str, tag: str, folder: Path) -> dict[str, str] | None:
    """A language's file as a commit has it; None when it has none."""
    where = folder.resolve().relative_to(ROOT).as_posix()
    shown = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{ref}:{where}/{tag}.json"],
        capture_output=True,
    )
    return json.loads(shown.stdout.decode("utf-8")) if shown.returncode == 0 else None


def stale(
    was_english: dict[str, str],
    english: dict[str, str],
    was: dict[str, str] | None,
    now: dict[str, str],
) -> list[str]:
    """Keys whose English changed while the language kept the words it had."""
    if was is None:
        return []
    return [
        key
        for key, text in english.items()
        if key in was_english
        and was_english[key] != text
        and key in now
        and now[key] == was.get(key)
    ]


def main(argv: list[str] | None = None, folder: Path = WORDS) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="what", required=True)
    sub.add_parser("check", help="what each language lacks (a warning) or has left over")
    lacks = sub.add_parser("missing", help="what a language lacks")
    lacks.add_argument("tag")
    lacks.add_argument("--out", help="write the work list here, with the translators' notes")
    old = sub.add_parser("changed", help="English that changed where a language's words didn't")
    old.add_argument("--since", default="", help="a commit (the one this branch left main at)")
    fill = sub.add_parser("fill", help="put translations into a language's file")
    fill.add_argument("tag")
    fill.add_argument("files", nargs="+", help="JSON objects of {key: text}")
    again = sub.add_parser("again", help="take strings out of every language but English")
    again.add_argument("keys", nargs="+")
    drop = sub.add_parser("drop", help="take strings out of every file, and their notes")
    drop.add_argument("keys", nargs="+")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    english = read(folder, ENGLISH)
    based = bases()

    if args.what == "check":
        # What a language lacks is shown in English: said, and never a failure (decision
        # 375.2). What English no longer has is wrong, and fails.
        wrong = 0
        waits: dict[str, int] = {}
        for tag in tags(folder):
            lack, over = missing(folder, tag, based), left_over(folder, tag)
            wrong += len(over)
            if lack:
                waits[tag] = len(lack)
                more = " …" if len(lack) > 8 else ""
                print(f"{tag}: {len(lack)} to translate: {', '.join(lack[:8])}{more}")
            if over:
                print(f"{tag}: {len(over)} English no longer has: {', '.join(over[:8])}")
        noted = [key for key in read(folder, NOTES) if key not in english]
        if noted:
            wrong += len(noted)
            print(f"notes: {len(noted)} for strings that are gone: {', '.join(noted[:8])}")
        if waits:
            each = ", ".join(f"{tag} {n}" for tag, n in waits.items())
            said = f"In English until they're translated: {each}. See docs/LANGUAGES.md."
            # On GitHub, a warning on the run's own page as well as in its log.
            if os.environ.get("GITHUB_ACTIONS") == "true":
                said = f"::warning title=Words waiting for a translation::{said}"
            print(said)
        if wrong:
            print("What English no longer has comes out: see docs/LANGUAGES.md.")
        elif not waits:
            print("Every language is whole.")
        return 1 if wrong else 0

    if args.what == "missing":
        lack = missing(folder, args.tag, based)
        notes = read(folder, NOTES)
        if args.out:
            work = {key: {"en": english[key], **notes.get(key, {})} for key in lack}
            Path(args.out).write_text(
                json.dumps(work, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
            )
            print(f"{len(lack)} strings written to {args.out}")
        else:
            for key in lack:
                print(f"{key}\t{english[key]}")
        return 0

    if args.what == "changed":
        ref = args.since
        if not ref:
            found = subprocess.run(
                ["git", "-C", str(ROOT), "merge-base", "HEAD", "origin/main"],
                capture_output=True,
                text=True,
            )
            ref = found.stdout.strip()
        was_english = before(ref, ENGLISH, folder) if ref else None
        if was_english is None:
            print("No English file at that commit: name one with --since.")
            return 2
        wrong = 0
        for tag in tags(folder):
            old_words = stale(was_english, english, before(ref, tag, folder), read(folder, tag))
            wrong += len(old_words)
            if old_words:
                print(f"{tag}: {len(old_words)} kept their words: {', '.join(old_words)}")
        if wrong:
            print("Their English changed. Look at each: words that still say it may stand.")
        else:
            print("No language kept its words where English changed.")
        return 0

    if args.what == "fill":
        put: dict[str, str] = {}
        for name in args.files:
            for key, text in json.loads(Path(name).read_text(encoding="utf-8")).items():
                if not isinstance(text, str):
                    raise SystemExit(f"{name}: {key} isn't text")
                put[key] = text
        change(folder, args.tag, put)
        left = missing(folder, args.tag, based)
        print(f"{args.tag}: {len(put)} put in, {len(left)} still to translate")
        return 0

    gone = set(args.keys)
    for tag in tags(folder) + ([ENGLISH, NOTES] if args.what == "drop" else []):
        change(folder, tag, {}, gone)
    print(
        f"{len(gone)} out of every file."
        if args.what == "drop"
        else f"{len(gone)} out of every language but English: `missing` lists them now."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
