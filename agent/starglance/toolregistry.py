"""The tools there are, in the order the page lists them (spec decision 318.1; docs/TOOLS.md).
Adding one here gives it its route on this PC and its part of the live feed. A phone or tablet
can't change anything with it until a spec decision puts it in ``lanview.FULL_ROUTES``."""

from __future__ import annotations

from .toolcargo import Cargo
from .toolfinder import Finder
from .toolkit import Tool
from .toolmining import Mining
from .toolrefinery import Refinery
from .toolshopping import Shopping
from .toolspacedock import Spacedock

TOOLS: tuple[type[Tool], ...] = (Mining, Refinery, Finder, Shopping, Spacedock, Cargo)
