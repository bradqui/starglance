"""Place names from the player's own game files, for "At Lorville" and "Flying at Daymar".

Game.log names places by the game's internal ids (``Stanton1_Lorville``, ``RR_P6_LEO``,
``Stanton1_HurdynMining_HDMSPinewood``, ``OOC_Stanton_2b_Daymar``). The names players
see are in the game's own text file, ``Data\\Localization\\english\\global.ini``, inside
``Data.p4k`` next to the exe. So, like the telemetry definitions from ``StarCitizen.exe``
(protoset.py), we read it from the installed game, read-only, and keep what we need per
game build: names follow each patch, and no game data ships with Starglance.

``Data.p4k`` is a ZIP64 archive (about 160 GB) whose entries are stored or zstd
compressed (method 100), with extra fields of its own that Python's zipfile refuses. We
read its central directory ourselves (about 2 s for 1.4 million entries) and then the one
entry, about 10 MB.

Resolving an id (``Names.place``), first match wins:
1. the id, then the id with parts trimmed off the end, as a key (``RR_P6_LEO`` → ``RR_P6``
   is Ruin Station);
2. gateways by their pair of systems (``RR_JP_StantonPyro`` is Pyro Gateway, in Stanton);
3. the station above a planet (``RR_HUR_LEO`` is Stanton1's ``_Transfer`` station);
4. the words of the id against short names under the same planet or moon's keys
   (``HDMSPinewood`` is "HDMS-Pinewood", ``Shubin_SM0_18`` is "Shubin Mining Facility
   SM0-18");
5. nothing: the caller falls back to the planet or moon in the id.

Those names are English, and stay so in everything Starglance keeps or sends. A game in
another language (or with a language file of the player's in its folder) shows its own, so
the same keys are read from that language's file as well (``gamelang.py``), and the
player's own pages get a table of the names given here with each one's name in the game's
language (``Names.shown``, decision 376.1): for showing, never for comparing.
"""

from __future__ import annotations

import gzip
import json
import logging
import re
import struct
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from . import paths

log = logging.getLogger(__name__)

_PIECE = 4 << 20
"""How much of the central directory is read at a time: more than its longest entry."""
_ENTRY_MOST = 46 + 3 * 0xFFFF
"""The longest an entry in the central directory can be."""

GLOBAL_INI = "data\\localization\\english\\global.ini"
MAX_NAME = 48
"""Longer values are descriptions, not names."""
_NOT_A_NAME = re.compile(
    r"desc|mission|title|_obj|contract|dfm|^ui_|shop|marker|_info|comms|tutorial|_hint|_note",
    re.I,
)
_STOP = {"and", "the", "of"}
PLANET_CODES = {"HUR": "stanton1", "CRU": "stanton2", "ARC": "stanton3", "MIC": "stanton4"}
_BODY = re.compile(r"^(?:OOC_)?(Stanton|Pyro|Nyx|Castra|Magnus|Terra)_?(\d+[a-f]?)?", re.I)


class P4kError(RuntimeError):
    pass


# ---------------------------------------------------------------- the archive


@dataclass
class Entry:
    name: str
    method: int
    csize: int
    size: int
    offset: int


def p4k_entries(path: Path) -> Iterator[Entry]:
    """Every entry in the archive's central directory, one at a time: the directory is
    hundreds of MB, so it's read in pieces and nothing of it is kept here."""
    with open(path, "rb") as f:
        f.seek(0, 2)
        end = f.tell()
        f.seek(max(0, end - 65536 - 22))
        tail = f.read()
        i = tail.rfind(b"PK\x06\x07")  # ZIP64 end of central directory locator
        if i < 0:
            raise P4kError("Not a ZIP64 archive.")
        (eocd_at,) = struct.unpack_from("<Q", tail, i + 8)
        f.seek(eocd_at)
        eocd = f.read(56)
        if eocd[:4] != b"PK\x06\x06":
            raise P4kError("No ZIP64 end of central directory.")
        count, left, cd_at = struct.unpack_from("<QQQ", eocd, 32)
        f.seek(cd_at)
        cd, p = b"", 0
        for _ in range(count):
            if len(cd) - p < _ENTRY_MOST and left:
                more = f.read(min(left, _PIECE))
                left = left - len(more) if more else 0
                cd, p = cd[p:] + more, 0
            if cd[p : p + 4] != b"PK\x01\x02" or len(cd) - p < 46:
                raise P4kError("Damaged central directory.")
            (method,) = struct.unpack_from("<H", cd, p + 10)
            csize, size = struct.unpack_from("<II", cd, p + 20)
            nlen, xlen, clen = struct.unpack_from("<HHH", cd, p + 28)
            (offset,) = struct.unpack_from("<I", cd, p + 42)
            name = cd[p + 46 : p + 46 + nlen].decode("utf-8", "replace")
            extra = cd[p + 46 + nlen : p + 46 + nlen + xlen]
            q = 0
            while q + 4 <= len(extra):  # ZIP64 sizes and offset (the archive's own skipped)
                tag, ln = struct.unpack_from("<HH", extra, q)
                if tag == 0x0001:
                    body, r = extra[q + 4 : q + 4 + ln], 0
                    vals = []
                    for big in (size == 0xFFFFFFFF, csize == 0xFFFFFFFF, offset == 0xFFFFFFFF):
                        if big and r + 8 <= len(body):
                            vals.append(struct.unpack_from("<Q", body, r)[0])
                            r += 8
                        else:
                            vals.append(None)
                    size = vals[0] if vals[0] is not None else size
                    csize = vals[1] if vals[1] is not None else csize
                    offset = vals[2] if vals[2] is not None else offset
                q += 4 + ln
            yield Entry(name, method, csize, size, offset)
            p += 46 + nlen + xlen + clen


def p4k_find(path: Path, *names: str) -> dict[str, Entry]:
    """The entries with these names (in lower case), those there are."""
    found: dict[str, Entry] = {}
    for e in p4k_entries(path):
        if (name := e.name.lower()) in names:
            found.setdefault(name, e)
            if len(found) == len(names):
                break
    return found


def p4k_read(path: Path, entry: Entry) -> bytes:
    with open(path, "rb") as f:
        f.seek(entry.offset)
        header = f.read(30)
        if header[:4] != b"PK\x03\x04":
            raise P4kError(f"No local header for {entry.name}.")
        nlen, xlen = struct.unpack_from("<HH", header, 26)
        f.seek(entry.offset + 30 + nlen + xlen)
        data = f.read(entry.csize)
    if entry.method == 0:
        return data
    if entry.method in (93, 100):  # zstd (100 in the game's archive)
        import zstandard

        return zstandard.ZstdDecompressor().decompress(data, max_output_size=entry.size)
    raise P4kError(f"{entry.name}: compression method {entry.method} isn't supported.")


# ---------------------------------------------------------------- names


def _words(s: str) -> list[str]:
    s = s.replace("'", "")
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)  # HDMSPinewood -> HDMS Pinewood
    s = re.sub(r"([A-Za-z])(\d)", r"\1 \2", s)
    s = re.sub(r"(\d)([A-Za-z])", r"\1 \2", s)
    return [w for w in re.split(r"[^A-Za-z0-9]+", s.lower()) if w and w not in _STOP]


def parse_ini(text: str) -> dict[str, str]:
    """``key=value`` lines (keys lower-cased, ``,P`` flags dropped): the short ones that
    can be place names, so the cache stays small."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if not sep:
            continue
        key = key.strip().split(",")[0].lower()
        value = value.strip()
        if not key or not value or len(value) > MAX_NAME or "\\n" in value:
            continue
        if _NOT_A_NAME.search(key):
            continue
        out.setdefault(key, value)
    return out


def body_key(raw: str) -> str | None:
    """``OOC_Stanton_2b_Daymar`` / ``Stanton2b_...`` / ``pyro5`` → ``stanton2b`` / ``pyro5``."""
    m = _BODY.match(raw)
    if not m:
        return None
    return (m.group(1) + (m.group(2) or "")).lower()


MAX_SHOWN = 4096
"""The most names the table for the player's pages holds (``Names.shown``)."""


class Names:
    """The game's names by key, in English: what snapshots, events and hubs get.

    And beside them, for the player's own pages only (decision 376.1), the same names in the
    game's language: ``local`` has them by key where they differ, and ``shown`` is the table
    the pages get, each English name this gave with the name its own key has in that
    language. By the key and not the text: two keys can share an English name. Nothing here
    changes what a name is anywhere else."""

    def __init__(
        self,
        names: dict[str, str],
        local: dict[str, str] | None = None,
        language: str | None = None,
    ) -> None:
        self.names = names
        self.local = local or {}
        """Names in the game's language by key, those that differ from the English."""
        self.language = language if self.local else None
        """That language, as the game spells it; None when every name is as in English."""
        self.source = ""
        """Which language and file ``local`` was read by (``gamelang.mark``)."""
        self.shown: dict[str, str] = {}
        self.on_shown: Callable[[], None] | None = None
        """Told when ``shown`` gains a name or changes one."""
        self._words = {k: set(_words(v)) for k, v in names.items()}
        self._places: dict[str, str | None] = {}
        self._texts: dict[str, set[str]] | None = None
        self._seen: set[str] = set()
        self._ship: str | None = None
        if self.local:
            self._list_ships()

    # -- in the game's language, for the player's pages

    def _show(self, name: str | None, *keys: str, anew: bool = False) -> None:
        """``name`` was given, found under ``keys``: its name in the game's language is the
        first of those keys' that has one. Where two keys share an English name, the first
        to give it keeps it, unless this one was found ``anew``: a landing area or a ship,
        looked up once and then remembered. (A planet is asked for at every reading: were
        the latest to win there, two keys could set the table flapping.)"""
        if not name or not self.local:
            return
        for key in keys:
            local = self.local.get(key)
            if local:
                have = self.shown.get(name)
                if have is None and len(self.shown) >= MAX_SHOWN:
                    return
                if have is None or (anew and have != local):
                    self.shown[name] = local
                    if self.on_shown is not None:
                        self.on_shown()
                return

    def _list_ships(self) -> None:
        """Every ship ``ship_names`` lists, by its own key."""
        for key, value in self.names.items():
            if _is_ship(key) and (local := self.local.get(key)):
                self.shown.setdefault(value.strip(), local)

    def named(self, key: str, *, anew: bool = False) -> str | None:
        """The name under a key (lower case), noted for the player's pages."""
        name = self.names.get(key)
        self._show(name, key, anew=anew)
        return name

    def seen(self, text: str | None) -> None:
        """A name that came without its key (the stream's own in 5.0, a system from the log):
        for the pages when the game's files have that very name in English and every key
        that has it reads the same in the game's language."""
        if not text or not self.local or text in self._seen:
            return
        if len(self._seen) < MAX_SHOWN:
            self._seen.add(text)
        if self._texts is None:
            self._texts = {}
            for key, local in self.local.items():
                if (name := self.names.get(key)) is not None:
                    self._texts.setdefault(name, set()).add(local)
        found = self._texts.get(text)
        if found is None or len(found) != 1 or text in self.shown:
            return
        if len(self.shown) < MAX_SHOWN:
            self.shown[text] = next(iter(found))
            if self.on_shown is not None:
                self.on_shown()

    def ship(self, cls: str | None, model: str | None) -> None:
        """The ship you're in, shown by a name made from its class (``normalize.model_name``,
        "Gladius"): for the pages, the game's short name for that class in its language.
        Only where that made-up name is the game's own short name in English, so it's the
        same name in two languages; and not where the other language's is an abbreviation
        for a narrow screen ("Constellation Andr.", "Const. Andromeda"), which would read
        worse than the English it replaces."""
        if not self.local or not cls or not model or cls == self._ship:
            return
        self._ship = cls
        key = f"vehicle_name{cls.lower()}_short"
        english, local = self.names.get(key, ""), self.local.get(key, "")
        if not local or _NOT_A_SHIP.search(cls) or english.casefold() != model.casefold():
            return
        if ("." in local and "." not in english) or english.casefold().startswith(local.casefold()):
            return
        self._show(model, key, anew=True)

    # -- names

    def body(self, raw: str) -> str | None:
        """The planet, moon or system an id is at (``Stanton2b_...`` → Daymar)."""
        key = body_key(raw)
        return self.named(key) if key else None

    def place(self, raw: str) -> str | None:
        """The name of the place an id is. Asked for every frame while you're there, and an
        id that isn't a name's own key means searching every name, so each answer is kept
        (the game has a few thousand ids; the names don't change while we run)."""
        try:
            return self._places[raw]
        except KeyError:
            if len(self._places) >= 4096:
                self._places.clear()
            name = self._places[raw] = self._find(raw)
            return name

    def _find(self, raw: str) -> str | None:
        parts = raw.split("_")
        for n in range(len(parts), 1, -1):
            hit = self.named("_".join(parts[:n]).lower(), anew=True)
            if hit:
                return hit
        if m := re.fullmatch(r"RR_JP_([A-Z][a-z]+)([A-Z][a-z]+)", raw):
            return f"{m.group(2)} Gateway"
        if m := re.fullmatch(r"RR_(HUR|CRU|ARC|MIC)_LEO", raw):
            return self._leo(PLANET_CODES[m.group(1)])
        key = body_key(raw)
        rest = raw[len(re.match(r"^(?:OOC_)?[A-Za-z]+_?\d*[a-f]?", raw).group(0)) :] if key else raw
        pool = [k for k in self.names if key is None or k.startswith(key)]
        for words in (_words(rest), _words(rest.rsplit("_", 1)[-1])):
            if not words or not any(len(w) >= 4 and not w.isdigit() for w in words):
                continue
            want = set(words)
            hits: dict[str, list[str]] = {}  # each name, with the keys that have it
            for k in pool:
                if want <= self._words[k]:
                    hits.setdefault(self.names[k], []).append(k)
            if not hits:  # filed under another prefix (Levski): only an exact name will do
                for k in self.names:
                    if self._words[k] == want:
                        hits.setdefault(self.names[k], []).append(k)
            if hits:
                name = min(hits, key=len)
                self._show(name, *hits[name], anew=True)
                return name
        return None

    def _leo(self, planet: str) -> str | None:
        """The station above a planet: ``<planet>_Transfer``, or a newer station filed as
        ``<planet>_Transfer_<name>`` (Seraphim Station replaced Port Olisar)."""
        shape = re.compile(rf"^{planet}_transfer(_[a-z0-9]+)?$")
        rooms = re.compile(r"clinic|medical|hospital|hangar|office|lobby|bar\b|shop", re.I)
        found = {k: v for k, v in self.names.items() if shape.match(k) and not rooms.search(v)}
        newer = [k for k, v in found.items() if k != f"{planet}_transfer" and v.endswith("Station")]
        key = newer[0] if newer else f"{planet}_transfer"
        self._show(found.get(key), key, anew=True)
        return found.get(key)


# ---------------------------------------------------------------- ships


_NOT_A_SHIP = re.compile(r"_dead$|_pu_|hijacked", re.I)
"""Story and AI variants that share a ship's name space but aren't ships players fly."""


def _is_ship(key: str) -> bool:
    """A key of ``global.ini`` (lower case) that names a ship players fly, in full."""
    if not key.startswith("vehicle_name") or key.endswith("_short"):
        return False
    return not _NOT_A_SHIP.search(key)


def ship_names(names: Names) -> list[str]:
    """Every ship and vehicle in the game, by its full name ("Aegis Gladius"), from the
    same text file as the places: for ops' ship requests and sign-ups (spec decision 37).
    Keys are ``vehicle_name<class>``; ``..._short`` ones are the short forms."""
    out = set()
    for key, value in names.names.items():
        if _is_ship(key) and value.strip():
            out.add(value.strip())
    return sorted(out, key=str.casefold)


# ---------------------------------------------------------------- per game build


def cache_file(p4k: Path) -> Path:
    st = p4k.stat()
    return paths.data_dir() / "names" / f"names-{st.st_size}-{st.st_mtime_ns}.json.gz"


def local_cache_file(p4k: Path, mark: str) -> Path:
    """Where the names in the game's language are kept: per game build, language and the
    player's own file (``mark``: ``gamelang.Language.mark``)."""
    st = p4k.stat()
    return paths.data_dir() / "names" / f"local-{st.st_size}-{st.st_mtime_ns}-{mark}.json.gz"


def load(game_dir: Path) -> Names | None:
    """The names for the game in ``game_dir`` (its channel folder), from the cache or the
    game's archive. None when it can't be read; places then show by their ids."""
    p4k = game_dir / "Data.p4k"
    if not p4k.is_file():
        return None
    try:
        cache = cache_file(p4k)
        if cache.is_file():
            names = json.loads(gzip.decompress(cache.read_bytes()))
        else:
            entry = p4k_find(p4k, GLOBAL_INI).get(GLOBAL_INI)
            if entry is None:
                log.warning("Places: no %s in %s", GLOBAL_INI, p4k)
                return None
            names = parse_ini(p4k_read(p4k, entry).decode("utf-8-sig", "replace"))
            cache.parent.mkdir(parents=True, exist_ok=True)
            for old in cache.parent.glob("names-*.json.gz"):
                old.unlink(missing_ok=True)
            cache.write_bytes(gzip.compress(json.dumps(names, separators=(",", ":")).encode()))
            log.info("Places: %d names from %s", len(names), p4k)
    except (OSError, P4kError, ValueError, ImportError):
        log.warning("Places: can't read names from %s", p4k, exc_info=True)
        return None
    local, language, mark = _local(game_dir, p4k, names)
    found = Names(names, local, language)
    found.source = mark
    return found


def local_names(game_dir: Path, lang, names: dict[str, str]) -> dict[str, str]:
    """``names`` (by key, in English) in a language (``gamelang.Language``), as the game
    in ``game_dir`` would show them: those the language has and that differ, as plain text
    (``gamelang.clean``). Read from the game's files, nothing kept."""
    from . import gamelang

    local = {}
    for key, value in gamelang.read(game_dir, lang, frozenset(names)).items():
        text = gamelang.clean(value)
        if text and text != " ".join(names[key].split()):  # (the same but for its spaces)
            local[key] = text
    return local


def _local(game_dir: Path, p4k: Path, names: dict[str, str]) -> tuple[dict | None, str | None, str]:
    """The same names in the game's language (decision 376.1), those that differ, by key;
    the language; and what tells it from the next (``gamelang.mark``). A game in English
    with no file of the player's has none and opens nothing; neither does one whose files
    can't be read, whose names then stay English."""
    from . import gamelang

    mark = ""
    try:
        lang = gamelang.of(game_dir)
        if lang is None:
            return None, None, mark
        mark = lang.mark
        cache = local_cache_file(p4k, mark)
        if cache.is_file():
            return json.loads(gzip.decompress(cache.read_bytes())), lang.name, mark
        local = local_names(game_dir, lang, names)
        cache.parent.mkdir(parents=True, exist_ok=True)
        for old in cache.parent.glob("local-*.json.gz"):
            old.unlink(missing_ok=True)
        cache.write_bytes(gzip.compress(json.dumps(local, separators=(",", ":")).encode()))
        log.info(
            "Places: %d names in the game's language (%s%s)",
            len(local),
            lang.name,
            ", the player's own file first" if lang.loose else "",
        )
        return local, lang.name, mark
    except (OSError, P4kError, ValueError, ImportError):
        log.warning("Places: can't read the names in the game's language", exc_info=True)
        return None, None, mark
