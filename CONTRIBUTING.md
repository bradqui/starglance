# Contributing

Thanks for helping. Bug reports, recordings of what the game sends, fixes, and ideas are all welcome. Questions, or not sure where to start? Ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG).

## Reporting a problem

Open an [issue](https://github.com/bradqui/starglance/issues/new/choose) and fill in the form: your Starglance version, the game channel and patch, and what you were doing. For data that looks wrong after a game update, a recording helps most (README → *Capturing telemetry*).

Don't post invite links, tokens, API keys, or your hub's address in issues. Security problems go through a private report instead: see [SECURITY.md](SECURITY.md).

## Changing code

The README's *Development* section covers setup. In short:

```
uv sync --python 3.12
uv run pytest -q
uv run ruff check . && uv run ruff format .
cd web && npm install && npm run check && npm run build
```

- Everything runs without the game: `uv run python -m starglance run --replay --open` plays real recordings.
- Read [docs/SPEC.md](docs/SPEC.md) first, especially its numbered decisions. A change that goes against one should say why, and add a new decision. A new decision takes its pull request's number (`231.1`, `231.2`), so open the pull request as a draft before writing it.
- Changing the page (`web/`)? Read [docs/UI.md](docs/UI.md) first: how the interface is built (tokens, buttons, settings pages, tabs, dialogs, phones), and the checklist to go through before a pull request. Anything that moves follows [docs/MOTION.md](docs/MOTION.md), and `npm run motion` in `web/` shows every motion there is.
- Adding, changing, or removing words a player reads, on a page or said by the agent or a hub? Read [docs/LANGUAGES.md](docs/LANGUAGES.md): every language comes along in the same pull request, and the page says how, by what you changed. A string a language still lacks shows in English and warns; it doesn't fail a check.
- Writing anything, from a string to a comment or a commit message? US English, and the serial comma in every list of three or more ("a, b, and c"). The rest is under "Words" in [docs/UI.md](docs/UI.md).
- Adding a tool, or changing one (Quarry and the ones after it)? Read [docs/TOOLS.md](docs/TOOLS.md): what every tool keeps to, and the steps for a new one.
- Treat every field from the game as optional: CIG can change the stream in any patch. A behaviour change in the normalizer comes with a test against a recording.
- New recordings must be scrubbed of aUEC and player names before they're committed (`tests/test_fixtures.py` checks). Test names are made up (Rook, Ace, Kestrel...); examples, demos, and screenshots use names from space films and Star Trek (Leia, Han, Picard...).
- Keep the repo generic: nothing about a particular org, server, or person.
- Two rules that aren't negotiable:
  - **Only Actions reach the game, and only on the player's say-so.** The agent's servers listen on 127.0.0.1. The one exception, the opt-in *Show on other devices*, is view only for every device until the player switches more on for it on the PC (Actions, guarded actions, Full control), and only over its secure HTTPS address. Actions also come from the player's own fleet page and from crew the pilot has given a role, and the PC checks every one. Keys go only to Star Citizen while it's the window in front, and never self-destruct, fire, steer, aim, or walk. Nothing reaches the game from a bot. Widening any of this needs a new decision in [docs/SPEC.md](docs/SPEC.md).
  - **What a player switches off never leaves their PC.**
- Don't copy code or design from projects without a license or with all rights reserved (for example `TheBanjolorian/7hills-link` and `citizenspooner/SpoonerSystems-Beta`). Implement from documented behavior instead.

Work on a branch and open a pull request against `main`; nothing is pushed to `main` directly, and a pull request merges once a maintainer other than its author has approved it and its checks pass (a push after the approval needs a new one). CI runs the tests on Windows and Ubuntu, type-checks and builds the page, and builds and starts the hub image.

Say what players and admins will notice under `## Changelog` in the pull request's description (the template has the heading), in plain words, or `None` if they won't notice anything. `None` stands alone under its heading, with nothing after it; notes under another heading, such as `### The website`, are still fine. Don't edit `CHANGELOG.md`: a release gathers these sections word for word, and two pull requests editing that file would conflict. A check on the pull request looks for the section.

By contributing you agree that your contribution is licensed under the project's [MIT license](LICENSE), except changes to the logo artwork, which fall under [brand/LICENSE](brand/LICENSE).
