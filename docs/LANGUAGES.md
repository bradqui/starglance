# Keeping every language whole

Starglance comes in English and the ten other languages Star Citizen has. This page is for anybody who changes the app, and for the coding agent they work with: **a pull request that adds, changes, or removes words brings every language along** (decision 375.2). There's no later pass that catches up, so do it while you know what the words mean. A string a language still lacks is shown in English and fails nothing: the checks warn and list it. Everything else named here does fail.

It's a checklist. How strings are written, and why, is in [UI.md](UI.md) under "Words in other languages". What a language's own page says about its terms is in [languages/](languages/README.md).

## The short version

1. No English in code. A page's words are keys in `web/src/lang/en.json`, shown with `t("key")`. What the agent or a hub says comes with a code.
2. Every new or changed string is translated in the same pull request, in all ten other files. What you leave shows in English, and the checks say how much: a warning, never a failure.
3. A string that's gone is taken out of every file.
4. Look at the page in the made-up language (`?lang=en-XA`) and in one real one.

`uv run python tools/words.py check` says what each language still lacks. `npm test` in `web/` and `uv run pytest -q` hold the rest.

## What did you change?

Find your change in the left column. Every row ends with the translations (the next section).

| You changed | Do this | What fails if you don't |
|---|---|---|
| **Added words to a page** (a label, a hint, a title, an `aria-label`, a placeholder) | A key in `en.json`, named by where it is and what it is (`spacedock.loadout.copy`). Show it with `t()`, or `<T id>` for a bold word or a link. A count is a plural, a sentence is one message with values. | `web/lang-rules.test.ts` names the file and the words |
| **Changed a string's English** | Same meaning: keep the key, change `en.json`, then `tools/words.py again <key>`, and translate it again. New meaning: a new key, and `drop` the old one. A key is never renamed. | Nothing fails. `tools/words.py changed` lists the languages that kept their old words |
| **Removed a string** | `tools/words.py drop <key>`: out of every language and the notes. | `lang-rules` ("uses every key") and `lang-files` |
| **A new page or tool** | Its keys under a prefix of its own, and that prefix in `AREAS` in `web/src/lib/lang/edit.ts`, so the editor for a language of your own lists them under the right part. | They show under Other in the editor |
| **An error, a refusal, or a status sentence from the agent or a hub** | Make it with `said`, `refusal`, or a `Coded` exception: a literal English template with named values and a literal code. Write the catalog again (`uv run python -m tests.agent.test_error_codes`, or `tests.hub.test_error_codes`). Add `error.<code>` to `en.json`, word for word as the template. The page says it through `told` or `sayOf`, never `.error` or `.message`. | `tests/agent/test_error_codes.py`, `tests/test_error_words.py`, `web/lang-errors.test.ts` |
| **What a tool says it did** (the line after a change, its Undo, a note) | `did(...)` with a code for each sentence, so the answer carries `lines_told` or `said_told` beside the English. Have a test say it, then write `tests/said_lines.json` again (`uv run python -m tests.agent.test_said_lines`). The page draws it with `changeSaid`, `undoSaid`, or `didSayAll`. | `tests/agent/test_said_lines.py`, `web/said-lines.test.ts` |
| **English that travels as data** (a label, a reason, a name the app made up, a kind) | Send an id or a code beside it, and have the page say it by that. Never compare or search the words. A name the player typed, or one from the game's files or a price list, is data and stays as it came. | Nothing fails. It shows in English in every language, so it's on you |
| **The Windows app's tray menu, a window title, or a box** | A key under `tray.` or `appwin.`, plain text with `{name}` values, listed with its English in `words.FALLBACK` (`agent/starglance/words.py`). | `tests/agent/test_words.py` |
| **A page written in Python** (pairing a device, a hub's message page) | Keys under `pair.` or `hubpage.`, read through `shared/starglance_shared/words.py`: plain messages only, so a count that changes a word is two keys. The hub's are listed in its own `words.FALLBACK`. | `tests/agent/test_words.py`, `tests/hub/test_words.py` |
| **Anything that asks for trust** (a yes to an outside site, what a switch lets others do, something that can't be undone, somebody else's file) | `"locked": true` for its key in `web/src/lang/notes.json`. A player's own language file can never reword a locked string. | `web/lang-errors.test.ts` for error codes. For page strings nothing fails: think about it |
| **A short word with a set room** (a chip, a tab, a column head) | A `max` in `notes.json`, about a third more than the English. Every language is held to it. | `web/lang-files.test.ts` |
| **A name that's the same in every language** (a new tool's name: Quarry, Ledger) | `"same": true` for its key in `notes.json`, and the English word in every language's file. A sentence that names it writes it as it is, with no article in front (decision 422.1). Every `tool.<id>.name` has to be marked. A word that's also such a name and means the thing itself (a refinery in the game) is translated, and its key goes in `NOT_THE_NAME` in the test. | `web/lang-files.test.ts` |
| **A string a translator couldn't guess** (what `{name}` holds, which button it names, where it stands) | A `note` in `notes.json`. A sentence that names a button says which key the button is. | Nothing. The translation is a guess |
| **Layout around words** (a row of tabs, a narrow column, a fixed width) | English looks exactly as it did. Room for longer words comes from `use:snug`, wrapping, a `max`, or a rule under `:root:not([lang="en"])`. | `LANG_TAG=en-XA npm run phone` and `npm run screens` in `site/` |

What stays English: the command line, logs, problem reports, the integration API, the spec, and these docs. The release notes shown in What's new are English for now.

## Translating

The ten files beside `en.json` are `de`, `fr`, `it`, `es`, `es-419`, `pt-BR`, `ja`, `ko`, `zh-Hans`, and `zh-Hant`. All were first translated by a machine, and each stays marked that way in the app until a person who plays in that language has read it through. So translating by machine in your pull request is expected. Doing it carelessly isn't.

1. **Get the work list:** `uv run python tools/words.py missing de --out de-todo.json`. Each entry has the English, and the note, `max`, `locked`, and `same` from `notes.json`.
2. **Read the language's page first:** `docs/languages/<tag>.md` has the terms that language uses for the app's things (mount, loadout, wing, pod) and the game's. Use them. The tools' names aren't among them: Quarry, Refinery, Market, Requisitions, Spacedock, and Ledger are the same in every language, and a string marked `same` is copied as it is (decision 422.1). If you choose a new term, add it to that page in the same pull request.
3. **Say it as the rest of the file does.** A button named in a sentence is written exactly as the file names that button. Look the sibling keys up before wording a new one.
4. **Keep what the reader of a message needs:** the same `{values}` and `<tags>` as the English, moved to where the language wants them. Plurals in the forms the language has (`one`, `few`, `many`, `other`: always `other`). A choice keeps its case names. Nothing longer than its `max`. No trailing space, no hidden characters. No-break spaces are written `\u00a0`.
5. **A locked string is translated exactly,** no softer and no stronger.
6. **Latin American Spanish holds only what it says differently from Spanish.** Add a string to `es-419.json` only when it differs from the new one in `es.json`.
7. **Put them in:** `uv run python tools/words.py fill de de-done.json` (a JSON object of key and text). It puts each string beside its neighbors, in English's order, and changes no other line.
8. **Check:** `uv run python tools/words.py check`, then `npm test` in `web/`. `check` lists what's still missing and fails only on a string English no longer has.

Working with a coding agent, hand it this page and the language's page, and give each language (or two close ones) to a helper of its own. A few hundred strings in nine languages is a quarter of an hour that way.

## When a language isn't whole

Nothing breaks and nothing fails. The page shows the English for any string its language lacks, as it does for a language file of a player's own. So that a gap stays seen:

- `uv run python tools/words.py check` lists what each language lacks.
- The Tests workflow runs it for every pull request and puts the count on the run as a warning, **Words waiting for a translation**.
- `npm test` says the count for each language in its output. (Run by a coding agent, the test runner hides what a passing test prints: there, go by `check`.)

`uv run python tools/words.py missing <tag> --out <file>` is the work list for whoever fills it, in that pull request or a later one. If you leave strings out on purpose, say which and why in the pull request.

## Looking at it

- `?lang=en-XA` on any page is the made-up language: accented, a third longer, in brackets. Plain English there is a string that isn't a key yet. A missing closing bracket is text that's cut off.
- `?lang=de` and `?lang=ja` are the two real ones that find the most: the longest words and the widest letters.
- `LANG_TAG=en-XA npm run phone` and `LANG_TAG=en-XA npm run screens` in `site/` check every page they visit against the same page in English. CI runs both.
- A page the demos don't have (a tool, Settings on the PC) is yours to open: `uv run python -m starglance run --replay --open`, with `tools/fake_uex.py` for the Market. Never with real price lists or FleetYards data in a screenshot.

## Before you ask for review

- [ ] `uv run python tools/words.py check` says every language is whole, or the pull request says which strings wait for a translation.
- [ ] You looked at every string `uv run python tools/words.py changed` lists: its English changed and a language kept its words. Words that still say it may stand.
- [ ] `npm run check` and `npm test` in `web/`, `uv run pytest -q`, and `uv run ruff check .` pass.
- [ ] New codes are in the catalogs, and their `error.<code>` words match the templates.
- [ ] Anything about trust is `locked`. Anything with a set room has a `max`.
- [ ] You looked at the change in `?lang=en-XA` and in one real language.
- [ ] A new term is on each language's page in `docs/languages/`.

## The tests, in one place

| Test | Holds |
|---|---|
| `web/lang-rules.test.ts` | No words written into code, every key used, every message given its values, nothing drawn as HTML |
| `web/lang-files.test.ts` | Every language has only keys English has, messages that fit the English ones, plurals the language has, each `max`. It says how many strings a language lacks, and doesn't fail on them |
| `web/lang-errors.test.ts`, `tests/test_error_words.py` | Every code has its words, word for word |
| `tests/agent/test_error_codes.py`, `tests/hub/test_error_codes.py` | Every error is made with a code, and the catalogs match the source |
| `tests/agent/test_said_lines.py`, `web/said-lines.test.ts` | Every sentence a tool says has a line, and the page says it as the agent's English |
| `tests/agent/test_words.py`, `tests/hub/test_words.py`, `tests/test_shared_words.py` | The Windows app's menus and boxes, the pairing page, and the hub's message pages |
| `tests/test_status_words.py` | Every sentence in the agent's and the hub's tables of statuses has its key |
| `tests/test_words_tool.py` | `tools/words.py` itself, and that no language keeps a string English dropped |
