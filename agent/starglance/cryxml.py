"""CryEngine's binary XML ("CryXmlB"), as the game keeps its default key bindings in
``Data.p4k`` (``Data\\Libs\\Config\\defaultProfile.xml``).

The layout: an 8-byte signature, nine little-endian uint32s (file size, then the offset and
count of the node table, the attribute table and the child table, then the offset and size
of the string data), and the tables. A node is 28 bytes (tag and content as string offsets,
attribute and child counts as uint16, parent index, first attribute, first child, padding),
an attribute is two string offsets (name, value), a child entry is a node index. Strings are
NUL-terminated UTF-8. Plain XML (a file a player or a tool wrote) is parsed as XML.
"""

from __future__ import annotations

import struct
import xml.etree.ElementTree as ET

SIGNATURE = b"CryXmlB\0"


class CryXmlError(ValueError):
    pass


def parse(data: bytes) -> ET.Element:
    """The root element of a CryXmlB file, or of a plain XML one."""
    if not data.startswith(SIGNATURE):
        try:
            return ET.fromstring(data)
        except ET.ParseError as exc:
            raise CryXmlError(f"Neither CryXmlB nor XML: {exc}") from exc
    try:
        (_size, npos, ncount, apos, acount, cpos, ccount, spos, ssize) = struct.unpack_from(
            "<9I", data, len(SIGNATURE)
        )
        strings = data[spos : spos + ssize]
        nodes = [struct.unpack_from("<IIHHiIII", data, npos + i * 28) for i in range(ncount)]
        attrs = [struct.unpack_from("<II", data, apos + i * 8) for i in range(acount)]
        children = struct.unpack_from(f"<{ccount}I", data, cpos)
    except struct.error as exc:
        raise CryXmlError(f"Damaged CryXmlB: {exc}") from exc
    if not nodes:
        raise CryXmlError("CryXmlB with no nodes.")

    cache: dict[int, str] = {}

    def text(offset: int) -> str:
        if offset not in cache:
            end = strings.find(b"\0", offset)
            cache[offset] = strings[offset : end if end >= 0 else len(strings)].decode(
                "utf-8", "replace"
            )
        return cache[offset]

    elements: list[ET.Element] = []
    for tag, content, nattr, _nkids, _parent, first_attr, _first_kid, _pad in nodes:
        el = ET.Element(
            text(tag),
            {text(attrs[first_attr + k][0]): text(attrs[first_attr + k][1]) for k in range(nattr)},
        )
        if content and text(content):
            el.text = text(content)
        elements.append(el)
    for i, (_t, _c, _na, nkids, _p, _fa, first_kid, _pad) in enumerate(nodes):
        for k in range(nkids):
            elements[i].append(elements[children[first_kid + k]])
    return elements[0]
