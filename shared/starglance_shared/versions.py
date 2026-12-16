"""Version numbers and the two release channels (Stable and Beta).

A Stable release is ``1.5.0``, tagged ``v1.5.0``. A beta of it is ``1.5.0b2`` inside the app
and the hub, tagged ``v1.5.0-beta.2``, and "1.5.0 beta 2" wherever a person reads it. It comes
after 1.4.9 and before 1.5.0. Python 3.11, standard library only: the release workflow's
scripts import this file by itself.
"""

from __future__ import annotations

import re

STABLE = "stable"
BETA = "beta"
CHANNELS = (STABLE, BETA)

_N = r"(\d{1,4})\.(\d{1,4})\.(\d{1,4})"
_VERSION = re.compile(_N + r"(?:b(\d{1,3}))?")
_TAG = re.compile("v" + _N + r"(?:-beta\.(\d{1,3}))?")


def _parts(m: re.Match[str] | None) -> tuple[int, int, int, int | None] | None:
    if m is None:
        return None
    beta = int(m[4]) if m[4] is not None else None
    return int(m[1]), int(m[2]), int(m[3]), beta


def version_key(version: object) -> tuple[int, int, int, int, int] | None:
    """What sorts versions: 1.4.5 < 1.5.0b1 < 1.5.0b2 < 1.5.0. None for anything that isn't a
    release's version (a development build, junk)."""
    p = _parts(_VERSION.fullmatch(version)) if isinstance(version, str) else None
    if p is None:
        return None
    return (*p[:3], 1, 0) if p[3] is None else (*p[:3], 0, p[3])


def is_beta(version: object) -> bool:
    key = version_key(version)
    return key is not None and key[3] == 0


def newer(version: object, than: object) -> bool:
    """``version`` is a release after ``than``. Nothing is after a development build's, and
    a release is never after something that isn't one."""
    a, b = version_key(version), version_key(than)
    return a is not None and b is not None and a > b


def newest(versions) -> str | None:
    """The newest release in a list (anything that isn't one is skipped)."""
    real = [v for v in versions if version_key(v) is not None]
    return max(real, key=version_key) if real else None  # type: ignore[arg-type, type-var]


def release_tag(version: str) -> str:
    """1.5.0 -> v1.5.0, 1.5.0b2 -> v1.5.0-beta.2."""
    p = _parts(_VERSION.fullmatch(version or ""))
    if p is None:
        raise ValueError(f"Not a version number: {version!r}")
    return f"v{p[0]}.{p[1]}.{p[2]}" + (f"-beta.{p[3]}" if p[3] is not None else "")


def from_tag(tag: object) -> str | None:
    """v1.5.0-beta.2 -> 1.5.0b2. None for a tag that isn't a release's."""
    p = _parts(_TAG.fullmatch(tag)) if isinstance(tag, str) else None
    if p is None:
        return None
    return f"{p[0]}.{p[1]}.{p[2]}" + (f"b{p[3]}" if p[3] is not None else "")


def version_name(version: str) -> str:
    """As a person reads it: 1.5.0b2 -> "1.5.0 beta 2"."""
    return re.sub(r"b(\d+)$", r" beta \1", version) if is_beta(version) else version
