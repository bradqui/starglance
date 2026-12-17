"""Which file of the built page a request asks for: the agent's and the hub's servers."""

from pathlib import Path


def page_file(web_dir: Path, rel: str) -> Path | None:
    """The file inside ``web_dir`` that the address path ``rel`` names, or None (show the page).

    The name is judged before the disk is touched. On Windows a path like ``//host/share/x``
    or ``\\\\host\\share\\x`` replaces the folder it's joined to, and only asking whether such
    a file exists makes Windows connect to that host and may sign in to it as this user. Any
    website can make a browser request an address here, so that must never be asked.
    """
    parts = rel.split("/")
    if any(p in ("", ".", "..") or "\\" in p or ":" in p or "\0" in p for p in parts):
        return None
    root = web_dir.resolve()
    target = root.joinpath(*parts).resolve()
    return target if root in target.parents and target.is_file() else None
