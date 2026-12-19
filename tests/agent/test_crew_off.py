"""Crew Actions are off (spec decision 254.1): no grant is made, none counts, and no other
member's action is used on this ship. Your own ship's Actions are untouched."""

from __future__ import annotations

import pytest
from starglance import crew as crew_module
from starglance.crew import Crew
from starglance_shared import CREW_ACTIONS

HUB = "https://fleet.example.org"
CATALOG = [{"name": "v_power_toggle", "maps": ["spaceship_power"]}]


def test_off_as_shipped():
    assert CREW_ACTIONS is False and crew_module.CREW_ACTIONS is False


def test_no_grant_is_made_and_none_counts():
    crew = Crew()
    with pytest.raises(ValueError, match="switched off"):
        crew.grant(HUB, "m_ace", "Ace", "engineer", CATALOG)
    assert not crew.any()
    # A grant held from before (or put there by hand) lets nothing through.
    crew.grants[HUB] = {
        "m_ace": crew_module.Grant("m_ace", "Ace", "engineer", ["v_power_toggle"], 1)
    }
    assert crew.may(HUB, "m_ace", "v_power_toggle") is None
