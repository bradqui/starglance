"""Builds a database like the game's Game2.dcb, for tests: every type, field and value in it is
made up by the test that asks. ``fields``: name -> a plain kind ("float"), ("class", type),
("pointer", type), ("ref", type), or ("list", any of those)."""

import struct
import uuid

PLAIN = {
    "bool": (0x01, "<?"),
    "int8": (0x02, "<b"),
    "int16": (0x03, "<h"),
    "int32": (0x04, "<i"),
    "int64": (0x05, "<q"),
    "uint8": (0x06, "<B"),
    "uint16": (0x07, "<H"),
    "uint32": (0x08, "<I"),
    "uint64": (0x09, "<Q"),
    "float": (0x0B, "<f"),
    "double": (0x0C, "<d"),
    "guid": (0x0E, "16s"),
    "text": (0x0A, "<i"),
    "key": (0x0D, "<i"),
    "enum": (0x0F, "<i"),
    "pointer": (0x110, "<ii"),
    "weak": (0x210, "<ii"),
    "ref": (0x310, "<i16s"),
}
COUNTED = list(PLAIN)
STORED = [*COUNTED[1:9], "bool", *COUNTED[9:]]
SIZE = {"guid": 16, "pointer": 8, "weak": 8, "ref": 20}


def raw_guid(text: str) -> bytes:
    b = uuid.UUID(text).bytes
    return b[7::-1] + b[:7:-1]


class GameDbFile:
    def __init__(self, version: int = 8) -> None:
        self.version = version
        self.types: dict[str, tuple[str | None, dict]] = {}
        self.instances: dict[str, list[bytes]] = {}
        self.lists: dict[str, list[bytes]] = {k: [] for k in COUNTED}
        self.records: list[tuple] = []
        self.texts, self.names = bytearray(b"\0"), bytearray(b"\0")

    def type(self, name: str, fields: dict, parent: str | None = None) -> None:
        self.types[name] = (parent, fields)
        self.instances[name] = []

    def _fields(self, name: str) -> dict:
        parent, own = self.types[name]
        return {**(self._fields(parent) if parent else {}), **own}

    def _size(self, kind) -> int:
        if isinstance(kind, tuple) and kind[0] == "list":
            return 8
        if isinstance(kind, tuple) and kind[0] == "class":
            return sum(map(self._size, self._fields(kind[1]).values()))
        plain = kind[0] if isinstance(kind, tuple) else kind
        return SIZE.get(plain) or struct.calcsize(PLAIN[plain][1])

    @staticmethod
    def _put(table: bytearray, text: str) -> int:
        at = len(table)
        table += text.encode() + b"\0"
        return at

    def _value(self, kind, v) -> bytes:
        if isinstance(kind, tuple) and kind[0] == "list":
            inner, v = kind[1], v or []
            if isinstance(inner, tuple) and inner[0] == "class":
                pool = self.instances[inner[1]]
                first = len(pool)
                pool += [b""] * len(v)  # side by side, whatever each holds
                for i, one in enumerate(v):
                    pool[first + i] = self._instance(inner[1], one)
            else:
                pool = self.lists[inner[0] if isinstance(inner, tuple) else inner]
                each = [self._value(inner, one) for one in v]
                first = len(pool)
                pool += each
            return struct.pack("<ii", len(v), first)
        what = kind[0] if isinstance(kind, tuple) else kind
        if what == "class":
            return self._instance(kind[1], v or {})
        if what in ("pointer", "weak"):  # (type, values), or values of the type named
            if v is None:
                return struct.pack("<ii", -1, -1)
            of, values = v if isinstance(v, tuple) else (kind[1], v)
            at = len(self.instances[of])
            self.instances[of].append(b"")
            self.instances[of][at] = self._instance(of, values)
            return struct.pack("<ii", list(self.types).index(of), at)
        if what == "ref":
            return struct.pack("<i16s", 0, raw_guid(v) if v else bytes(16))
        if what == "guid":
            return raw_guid(v)
        if what in ("text", "key", "enum"):
            return struct.pack("<i", self._put(self.texts, v or ""))
        return struct.pack(PLAIN[what][1], v or 0)

    def _instance(self, name: str, values: dict) -> bytes:
        fields = self._fields(name)
        assert set(values) <= set(fields), (name, set(values) - set(fields))
        return b"".join(self._value(kind, values.get(f)) for f, kind in fields.items())

    def record(self, name: str, type_: str, values: dict, rid: str | None = None) -> str:
        rid = rid or str(uuid.UUID(int=0xABC0000 + len(self.records)))
        at = len(self.instances[type_])
        self.instances[type_].append(b"")
        self.instances[type_][at] = self._instance(type_, values)
        self.records.append((name, type_, rid, at))
        return rid

    def bytes(self) -> bytes:
        order = list(self.types)
        types, fields, n = b"", b"", 0
        for name, (parent, own) in self.types.items():
            size = self._size(("class", name))
            up = order.index(parent) if parent else -1
            types += struct.pack("<iiHHI", self._put(self.names, name), up, len(own), n, size)
            n += len(own)
            for f, kind in own.items():
                many = isinstance(kind, tuple) and kind[0] == "list"
                kind = kind[1] if many else kind
                what, of = kind if isinstance(kind, tuple) else (kind, None)
                number = 0x10 if what == "class" else PLAIN[what][0]
                at, inner = self._put(self.names, f), order.index(of) if of else 0
                fields += struct.pack("<iHHHH", at, inner, number, many, 0)
        maps = b"".join(struct.pack("<Ii", len(self.instances[t]), i) for i, t in enumerate(order))
        records = b""
        for name, type_, rid, at in self.records:
            records += struct.pack("<ii", self._put(self.names, name), 0)
            records += struct.pack("<i", -1) if self.version == 8 else b""
            size = self._size(("class", type_))
            records += struct.pack("<i16sHH", order.index(type_), raw_guid(rid), at, size)
        plain = [len(self.lists[k]) for k in COUNTED]
        counts = [len(order), n, 0, len(order), len(self.records), *plain, 0]
        head = struct.pack("<4I", 0, self.version, 0, 0) + struct.pack("<24i", *counts)
        head += struct.pack("<2I", len(self.texts), len(self.names))
        plain = b"".join(b"".join(self.lists[k]) for k in STORED)
        data = b"".join(b"".join(self.instances[t]) for t in order)
        return head + types + fields + maps + records + plain + self.texts + self.names + data
