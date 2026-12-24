"""What a Starglance page may load and run, for the browser to hold it to (decision 304.3 for
the agent's pages, 307.3 for the hub's): its own files, and the two places below. Layouts and
themes can come from other players, and are rebuilt value by value before they're used; should
one ever get markup onto a page anyway, a script in it doesn't run and an address in it isn't
fetched."""

from __future__ import annotations

import re

MODELS = "https://api.fleetyards.net https://storage.fltyrd.net"
"""Where the page gets real ship models, once the person says yes (PRIVACY.md)."""
ITEM_PICTURES = "https://api.fleetyards.net/files/ https://storage.fltyrd.net"
"""Where the cockpit's page gets the picture of an item or a ship that's opened, once the
person says yes to those (decision 353.x): FleetYards' address for its files, which sends the
browser on to where they're kept."""
PICTURES = "https://cdn.discordapp.com"
"""Members' pictures in the fleet view (web/src/lib/safe.ts ``avatarUrl``)."""


def page_policy(host: str, *, window: bool = False, items: bool = False) -> str:
    """``host``: the address the page is on, as the browser sees it.

    ``window``: this PC's own page, which the app's window shows too. pywebview joins the page
    to the app with ``eval`` and ``new Function``, so those stay allowed there (nothing of
    the page's own uses them); other pages have no such window. Styles in the page are
    allowed: Svelte sets sizes and places that way.

    ``items``: the page can open an item (the cockpit's Market), so it may show pictures from
    ``ITEM_PICTURES``. A hub's page can't."""
    # (Safari before 16 doesn't count a WebSocket to this same address as 'self'.)
    ws = f" ws://{host} wss://{host}" if re.fullmatch(r"[\w.\-\[\]:]+", host) else ""
    more = "'unsafe-eval'" if window else "'wasm-unsafe-eval'"
    return "; ".join(
        [
            "default-src 'self'",
            f"script-src 'self' {more}",
            "style-src 'self' 'unsafe-inline'",
            f"img-src 'self' data: blob: {PICTURES}{f' {ITEM_PICTURES}' if items else ''}",
            "font-src 'self' data:",
            f"connect-src 'self' blob: data: {MODELS}{ws}",
            "worker-src 'self' blob:",
            "object-src 'none'",
            "frame-src 'none'",
            "base-uri 'none'",
            "form-action 'self'",
            "frame-ancestors 'none'",
        ]
    )
