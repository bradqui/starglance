"""What the cockpit's page may load and run (decision 304.3): its own files and the two places
PRIVACY.md names, whatever a layout or theme from another player holds."""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path
from urllib.parse import urlsplit

from starglance import lanview
from starglance_shared.pagepolicy import ITEM_PICTURES, MODELS, PICTURES, page_policy

ROOT = Path(__file__).resolve().parents[2]


def rules(policy: str) -> dict[str, list[str]]:
    return {p.split()[0]: p.split()[1:] for p in policy.split("; ")}


def policy(host: str = "127.0.0.1:8740", **kw) -> dict[str, list[str]]:
    return rules(page_policy(host, **kw))


def test_no_script_but_the_pages_own():
    for kw in ({}, {"window": True}):
        p = policy(**kw)
        assert "'unsafe-inline'" not in p["script-src"], "a script in markup never runs"
        assert not [s for s in p["script-src"] if "://" in s or s in ("data:", "blob:", "*")]
        assert p["default-src"] == ["'self'"]
        for none in ("object-src", "frame-src", "base-uri", "frame-ancestors"):
            assert p[none] == ["'none'"]
    # The app's window joins the page to the app with eval; a paired device has no such window.
    assert "'unsafe-eval'" in policy(window=True)["script-src"]
    assert "'unsafe-eval'" not in policy()["script-src"]


def test_only_the_places_the_privacy_page_names():
    privacy = (ROOT / "PRIVACY.md").read_text(encoding="utf-8")
    places = {s for r in policy(items=True).values() for s in r if s.startswith("https://")}
    assert places == {*MODELS.split(), *ITEM_PICTURES.split(), PICTURES}
    for place in places:
        assert urlsplit(place).netloc in privacy, place


def test_pictures_of_items_only_where_an_item_can_be_opened():
    """Decision 353.x: FleetYards' address for files, not the whole of its API, and only for
    pictures; a hub's page, which has no Market, may load none."""
    assert policy(items=True)["img-src"] == [*policy()["img-src"], *ITEM_PICTURES.split()]
    assert not [s for s in policy()["img-src"] if "fleetyards" in s or "fltyrd" in s]
    assert {k: v for k, v in policy(items=True).items() if k != "img-src"} == {
        k: v for k, v in policy().items() if k != "img-src"
    }


def test_a_strange_host_never_gets_into_the_policy():
    assert "ws://pc-1.local:8741" in policy("pc-1.local:8741")["connect-src"]
    for host in ("x; script-src *", "x y", "a,b"):
        assert not [s for s in policy(host)["connect-src"] if s.startswith("ws")], host


def test_the_pairing_pages_script_is_the_one_its_policy_names():
    for page in (lanview._page(), lanview._page(code="123456", error="That's <b>not</b> it.")):
        assert page.text.lower().count("<script") == 1, "the policy names one"
        script = page.text.partition("<script>")[2].partition("</script>")[0]
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        p = rules(page.headers["Content-Security-Policy"])
        assert p["script-src"] == ["'self'", f"'sha256-{digest}'"]
