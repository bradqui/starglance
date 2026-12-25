"""Reads the game's own database, ``Data\\Game2.dcb`` inside ``Data.p4k`` (spec decision
360.1): what things are, and how they're made. Read-only, from the installed game's files,
never from the running game, and nothing from it ships with Starglance.

The file says how it's laid out itself: struct types with their fields and parents, then
the records and every instance of every type. So nothing here knows a type or a field by
name, and a patch that adds some is read as before. Only the tables' own shapes are fixed,
for the versions in ``VERSIONS``; another version is refused.

**Checked before it's believed** (``DbError``): each type's fields add up to its size, and
the last instance ends where the file does. Those only hold when every part was found where
it really is.

The layout is as documented by StarBreaker (MIT, github.com/diogotr7/StarBreaker); the code
is ours. The tests build a database of their own.
"""

from __future__ import annotations

import struct
from collections.abc import Iterator
from typing import Any, NamedTuple

GAME_DB = "data\\game2.dcb"
VERSIONS = {6: 32, 8: 36}
"""The versions known, and how long a record's entry is in each."""

CLASS = 0x10
POINTER, WEAK, REFERENCE = 0x110, 0x210, 0x310
_TEXT = (0x0A, 0x0D, 0x0F)
"""A text, a key of the game's text file, and an enum's choice: all kept as texts."""
_GUID = 0x0E
_SCALAR = {
    0x01: struct.Struct("<?"),
    0x02: struct.Struct("<b"),
    0x03: struct.Struct("<h"),
    0x04: struct.Struct("<i"),
    0x05: struct.Struct("<q"),
    0x06: struct.Struct("<B"),
    0x07: struct.Struct("<H"),
    0x08: struct.Struct("<I"),
    0x09: struct.Struct("<Q"),
    0x0A: struct.Struct("<i"),
    0x0B: struct.Struct("<f"),
    0x0C: struct.Struct("<d"),
    0x0D: struct.Struct("<i"),
    _GUID: struct.Struct("<16s"),
    0x0F: struct.Struct("<i"),
    POINTER: struct.Struct("<ii"),
    WEAK: struct.Struct("<ii"),
    REFERENCE: struct.Struct("<i16s"),
}
_COUNTS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 0x0B, 0x0C, _GUID, 0x0A, 0x0D, 0x0F, POINTER, WEAK, REFERENCE)
"""The lists of plain values, in the order the header counts them."""
_STORED = (*_COUNTS[1:9], 1, *_COUNTS[9:])
"""The same in the order they're stored: true and false come after the whole numbers."""


class DbError(ValueError):
    """Not a database this can read."""


class Record(NamedTuple):
    name: str
    type: int
    id: str
    """The game's own id for it: an item's is the one other sources and the log use."""
    instance: int


class Ref(NamedTuple):
    """Another record, by its id."""

    id: str


class Node(NamedTuple):
    """One instance: read with ``GameDb.read`` when it's wanted."""

    type: int
    instance: int


def guid(raw: bytes) -> str:
    h = (raw[7::-1] + raw[:7:-1]).hex()
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


class GameDb:
    def __init__(self, data: bytes) -> None:
        try:
            self._open(data)
        except (struct.error, IndexError, RecursionError) as exc:
            raise DbError(f"The game's database is damaged: {exc}") from exc

    def _open(self, data: bytes) -> None:
        self._data = data
        (version,) = struct.unpack_from("<I", data, 4)
        if version not in VERSIONS:
            raise DbError(f"The game's database is version {version}, which isn't known.")
        counts = struct.unpack_from("<24i2I", data, 16)
        if min(counts) < 0:
            raise DbError("The game's database is damaged: a count is negative.")
        n_types, n_fields, n_enums, n_maps, n_records = counts[:5]
        at = 120
        types = list(struct.iter_unpack("<iiHHI", data[at : at + 16 * n_types]))
        at += 16 * n_types
        fields = list(struct.iter_unpack("<iHHHH", data[at : at + 12 * n_fields]))
        at += 12 * n_fields + 8 * n_enums
        maps = list(struct.iter_unpack("<Ii", data[at : at + 8 * n_maps]))
        at += 8 * n_maps
        size = VERSIONS[version]
        shape = "<iiii16sHH" if size == 36 else "<iii16sHH"
        raw_records = list(struct.iter_unpack(shape, data[at : at + size * n_records]))
        at += size * n_records
        how_many = dict(zip(_COUNTS, counts[5:23], strict=True))
        self._values: dict[int, tuple[int, int]] = {}
        for kind in _STORED:
            self._values[kind] = (at, how_many[kind])
            at += how_many[kind] * _SCALAR[kind].size
        at += 4 * counts[23]
        self._texts, self._names = at, at + counts[24]
        at += counts[24] + counts[25]
        if at > len(data):
            raise DbError("The game's database is cut short.")

        self._sizes = [t[4] for t in types]
        self.types = [self._text(self._names, t[0]) for t in types]
        self._start: dict[int, int] = {}
        self._count: dict[int, int] = {}
        for n, kind in maps:
            if kind in self._start:
                raise DbError("The game's database lists a type twice.")
            self._start[kind], self._count[kind] = at, n
            at += n * self._sizes[kind]
        if at != len(data):
            raise DbError("The game's database doesn't end where it says.")
        self._fields = self._lay_out(types, fields)
        self.records = [
            Record(self._text(self._names, r[0]), r[-4], guid(r[-3]), r[-2]) for r in raw_records
        ]
        self.by_id = {r.id: r for r in self.records}

    def _lay_out(self, types: list[tuple], fields: list[tuple]) -> list[tuple]:
        """Each type's fields with where they are in it, its parents' first."""
        own: dict[int, list[tuple]] = {}

        def of(kind: int) -> list[tuple]:
            if kind not in own:
                _, parent, n, first, _ = types[kind]
                own[kind] = [*(of(parent) if parent >= 0 else ()), *fields[first : first + n]]
            return own[kind]

        out = []
        for kind in range(len(types)):
            at, laid = 0, []
            for name, inner, what, many, _ in of(kind):
                laid.append((self._text(self._names, name), inner, what, bool(many), at))
                if many:
                    at += 8
                elif what == CLASS:
                    at += self._sizes[inner]
                elif what in _SCALAR:
                    at += _SCALAR[what].size
                else:
                    raise DbError(
                        f"The game's database has a kind of value that isn't known: {what}."
                    )
            if at != self._sizes[kind]:
                raise DbError(f"The game's database: {self.types[kind]} isn't as long as it says.")
            out.append(tuple(laid))
        return out

    def _text(self, table: int, offset: int) -> str:
        if offset < 0:
            return ""
        start = table + offset
        end = self._data.find(b"\0", start)
        return self._data[start : end if end >= 0 else None].decode("utf-8", "replace")

    # ------------------------------------------------------------ asking

    def of_type(self, name: str) -> Iterator[Record]:
        for i, kind in enumerate(self.types):
            if kind == name:
                yield from (r for r in self.records if r.type == i)

    def nodes(self, name: str) -> Iterator[Node]:
        """Every instance of a type, a record's or one inside something else."""
        for i, kind in enumerate(self.types):
            if kind == name:
                yield from (Node(i, n) for n in range(self._count.get(i, 0)))

    def kind(self, node: Node | Record) -> str:
        return self.types[node.type]

    def read(self, node: Node | Record) -> dict[str, Any]:
        """One instance's fields: plain values, texts, lists, a dict for one inside it, a
        ``Node`` for one it points at, a ``Ref`` for another record, None for nothing."""
        if not 0 <= node.instance < self._count.get(node.type, 0):
            raise DbError(f"The game's database has no such {self.types[node.type]}.")
        return self._at(node.type, self._start[node.type] + node.instance * self._sizes[node.type])

    def _at(self, kind: int, at: int) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for name, inner, what, many, offset in self._fields[kind]:
            spot = at + offset
            if many:
                n, first = struct.unpack_from("<ii", self._data, spot)
                out[name] = self._list(inner, what, n, first)
            elif what == CLASS:
                out[name] = self._at(inner, spot)
            else:
                out[name] = self._value(what, spot)
        return out

    def _list(self, inner: int, what: int, n: int, first: int) -> list:
        if n <= 0:
            return []
        if what == CLASS:
            if first < 0 or first + n > self._count.get(inner, 0):
                raise DbError("The game's database is damaged: a list runs past its end.")
            return [Node(inner, first + i) for i in range(n)]
        start, count = self._values[what]
        if first < 0 or first + n > count:
            raise DbError("The game's database is damaged: a list runs past its end.")
        size = _SCALAR[what].size
        return [self._value(what, start + (first + i) * size) for i in range(n)]

    def _value(self, what: int, at: int) -> Any:
        v = _SCALAR[what].unpack_from(self._data, at)
        if what in _TEXT:
            return self._text(self._texts, v[0])
        if what == _GUID:
            return guid(v[0])
        if what == REFERENCE:
            return Ref(guid(v[1])) if any(v[1]) else None
        if what in (POINTER, WEAK):
            return Node(*v) if v[0] >= 0 and v[1] >= 0 else None
        return v[0]
