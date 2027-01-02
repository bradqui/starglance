"""Which tool records are open (spec decisions 314.1 and 317.1): the file for the game you're
playing, or why there's none.

LIVE and the test servers are separate characters, wallets, and hangars, and the test ones are
wiped, so each has a file of its own (``toolstore.universe``). When Starglance moves to another
install (decision 247.1), the records move with it. A session that was running stays in its
own file, as if the game had closed.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import TYPE_CHECKING

from .errors import Invalid, beside
from .placelist import KnownPlaces
from .shipfacts import ShipFacts
from .toolsessions import ToolSessions
from .toolstore import CantOpen, ToolStore, universe

if TYPE_CHECKING:
    from starglance_shared.prices import Thing

    from .localserver import LocalServer

log = logging.getLogger(__name__)


class ToolHost:
    """Gives ``server`` and its pipeline the records in use, or tells its pages why not."""

    def __init__(
        self, server: LocalServer, channel: str | None = None, *, in_memory: bool = False
    ) -> None:
        self.server = server
        self.universe = universe(channel)
        self.in_memory = in_memory
        self.ships: ShipFacts | None = None
        """What ships are, from the game's files, for whichever records are open."""
        self.recipes: dict[str, dict] = {}
        """What can be crafted, from the same files."""
        self.contracts: dict = {}
        """The game's contracts and what they give, from the same files."""
        self.goods: dict[str, dict] = {}
        self.named: list[Thing] = []
        """What the things a shop sells are, from the same files."""
        self.read_goods: Callable[[], None] = lambda: None
        self.places = KnownPlaces(self._place_sources)
        """The places there are, for whichever records are open."""
        self.again = False
        """They couldn't be opened, and trying again later may work."""
        self._stop_watching: Callable[[], None] | None = None
        self._one = asyncio.Lock()
        server.tool_host = self

    async def open(self) -> None:
        async with self._one:
            await self._open()

    async def _open(self) -> None:
        server, pipeline = self.server, self.server.pipeline
        store = None
        try:
            try:
                store = await asyncio.to_thread(
                    ToolStore.open, self.universe, in_memory=self.in_memory
                )
                tools = ToolSessions(
                    store,
                    notify=pipeline._notify,
                    replay=self.in_memory,
                )
            except CantOpen:
                raise
            except Exception as exc:
                log.exception("Tool records: opening failed")
                if store is not None:
                    store.close()
                raise CantOpen("failed") from exc
        except CantOpen as exc:
            self.again = exc.retry
            told = {
                "problem": str(exc),
                **beside(exc.said, "problem"),  # its code, for a page in another language
                "can_start_new": exc.why == "other",
            }
            if server.tools_problem != told:
                server.tools_problem = told
                pipeline._notify("tools", told)
            return
        self.again = False
        server.tools, server.tools_problem = tools, None
        tools.ledger.known_places = self.places
        tools.join_places()
        tools.know(self.ships)
        tools.blueprints.know(self.recipes)
        tools.reputation.know(self.contracts)
        tools.bought.read_goods = lambda: self.read_goods()
        tools.bought.name_goods(self.named)
        tools.bought.know(self.goods)
        self._stop_watching = pipeline.subscribe(tools.on_pipeline)
        tools.received(*pipeline.blueprints)  # the log is read from its start before this
        tools.over(*pipeline.over)
        tools.purchased(*pipeline.bought)
        tools.looted(*pipeline.looted)
        tools.sales(*pipeline.sold)
        tools.aboard(*pipeline.boarded)
        tools.changed()

    def _place_sources(self) -> tuple:
        lists = self.server.lists
        return self.server.pipeline.names, lists.catalog if lists is not None else None

    def know(self, read: dict) -> None:
        """Another build's ships were read from the game's files (``shipfacts``)."""
        self.ships = ShipFacts(read)
        if self.server.tools is not None:
            self.server.tools.know(self.ships)

    def craft(self, recipes: dict[str, dict]) -> None:
        """Another build's recipes were read (``recipes``)."""
        self.recipes = recipes
        if self.server.tools is not None:
            self.server.tools.blueprints.know(recipes)

    def offer(self, read: dict) -> None:
        """Another build's contracts were read (``contracts``)."""
        self.contracts = read
        if self.server.tools is not None:
            self.server.tools.reputation.know(read)

    def sort(self, goods: dict[str, dict]) -> None:
        """Another build's things were read (``goods``)."""
        self.goods = goods
        if self.server.tools is not None:
            self.server.tools.bought.know(goods)

    def name(self, goods: list[Thing]) -> None:
        """The Market's commodities, now that the price lists are here or changed; none without."""
        self.named = goods
        if self.server.tools is not None:
            self.server.tools.bought.name_goods(goods)

    def _close(self) -> None:
        tools, self.server.tools = self.server.tools, None
        if self._stop_watching is not None:
            self._stop_watching()
            self._stop_watching = None
        if tools is not None:
            try:
                tools.leave()
            except Exception:  # they're let go of whatever happens
                log.exception("Tool records: closing them")
            tools.store.close()

    async def close(self) -> None:
        async with self._one:
            self._close()

    async def follow(self, channel: str | None) -> None:
        """The game is read from another install now: its own records with it."""
        async with self._one:
            to = universe(channel)
            if to == self.universe or self.in_memory:
                return
            self._close()
            self.universe, self.server.tools_problem = to, None
            await self._open()

    async def tick(self) -> None:
        """Every half minute."""
        if self.server.tools is not None:
            self.server.tools.tick()
            if self.places.stale:  # names or shops came since: how near a place is may show now
                self.server.tools.changed()
        elif self.again:
            await self.open()

    async def start_new(self) -> None:
        """New records in place of a file another build changed, which is kept beside them.
        Only then: any other file that can't be opened now may open later."""
        async with self._one:
            if not (self.server.tools_problem or {}).get("can_start_new"):
                raise Invalid("Your records are fine as they are.", "tools.records_fine")
            await asyncio.to_thread(ToolStore.set_other_aside, self.universe)
            await self._open()
