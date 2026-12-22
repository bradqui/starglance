"""Starglance Windows agent."""

__version__ = "1.5.0"

BUILD = ""
"""A test build's name: the branch a dry run of the Release workflow built (decision 282.1),
written in by ``tools/release.py stamp --build``. Empty in a release and from source. It only
names the build: the version stays the release it's built on, so updating works as before."""


# The Starglance Discord, where players and admins ask for help. Only ever a link the person
# opens in their browser: the agent never contacts Discord. (The page's is web/src/lib/help.ts.)
DISCORD_URL = "https://discord.gg/FYBs8hhnZG"
