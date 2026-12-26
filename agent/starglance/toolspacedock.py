"""Spacedock: any ship as it comes, and what goes on each of its mounts (spec decisions 378.1 and
378.2). It keeps no records yet: its page asks ``/api/spacedock/*``, which ``spacedock.py`` answers
from the player's game files, FleetYards' mounts and the price lists."""

from __future__ import annotations

from .toolkit import Tool


class Spacedock(Tool):
    id = "spacedock"
    label = "Spacedock"

    def state(self) -> dict:
        return {}
