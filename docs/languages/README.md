# Starglance's languages

Starglance comes in English and the ten other languages Star Citizen itself has. Each is one file of words, `web/src/lang/<tag>.json`, with the same keys as the English file, `web/src/lang/en.json`.

Every language but English was first translated by a machine. It stays marked that way in the app until somebody who speaks the language and plays the game has read it through. If that could be you, this folder has a page for your language with the terms it uses and what to read first.

## How to help

- **Fix a string:** open a pull request that changes it in your language's file. Say in a line what was wrong.
- **Read a language through:** start with the list on its page. When you've been through the file, say so in your pull request, and the app will name you as its reader.
- **Change a term:** change it everywhere it's used, and in the table on the language's page, in the same pull request.

## The rules a file has to keep

`web/lang-files.test.ts` checks them, and `npm test` in `web/` runs it.

- Only keys the English file has. A key you leave out is shown in English.
- The same `{values}` and `<tags>` as the English. You can move them to where your language needs them.
- Plurals your language has: `{n, plural, one {# ship} other {# ships}}`. Always give `other`.
- A choice keeps its case names: `{kind, select, mine {…} other {…}}`. Translate the text inside.
- A string with a `max` in `web/src/lang/notes.json` has only that much room. The notes there also say what a string is for.
- A string marked `locked` asks the player to trust something or says what a switch lets others do. Translate it exactly, no softer and no stronger.
- The game's own words for the game's things. Starglance, makers' and ships' names stay as they are.

## The pages

| Language | File | Page |
|---|---|---|
| French | `fr.json` | [fr.md](fr.md) |
| German | `de.json` | [de.md](de.md) |
| Italian | `it.json` | [it.md](it.md) |
| Japanese | `ja.json` | [ja.md](ja.md) |
| Korean | `ko.json` | [ko.md](ko.md) |
| Portuguese (Brazil) | `pt-BR.json` | [pt-BR.md](pt-BR.md) |
| Spanish, and Latin American Spanish | `es.json`, `es-419.json` | [es.md](es.md) |
| Chinese, Simplified and Traditional | `zh-Hans.json`, `zh-Hant.json` | [zh.md](zh.md) |
