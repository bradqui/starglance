"""The Market: where items and ships are sold or rented (spec decisions 287.1 to 287.5). It keeps
no records and has no sessions: it reads the public price lists (``publiclists.py``), which its
page asks through ``/api/lists`` and ``/api/finder/*``, so it works when the records can't."""

from __future__ import annotations

from .toolkit import Tool


class Finder(Tool):
    id = "finder"
    label = "Market"

    def state(self) -> dict:
        return {}
