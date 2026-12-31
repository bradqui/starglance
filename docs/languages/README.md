# Starglance's languages

Starglance comes in English and the ten other languages Star Citizen itself has. Each is one file of words, `web/src/lang/<tag>.json`, with the same keys as the English file, `web/src/lang/en.json`.

Every language but English was first translated by a machine. It stays marked that way in the app until somebody who speaks the language and plays the game has read it through. If that could be you, this folder has a page for your language with the terms it uses and what to read first.

Changing the app itself? [LANGUAGES.md](../LANGUAGES.md) is the checklist for keeping every language whole in your pull request.

## How to help

- **Fix a string:** open a pull request that changes it in your language's file. Say in a line what was wrong.
- **Read a language through:** start with the list on its page. When you've been through the file, say so in your pull request, and the app will name you as its reader.
- **Change a term:** change it everywhere it's used, and in the table on the language's page, in the same pull request.

## A language of your own

You don't need the project to use your own words. A language file is plain text that Starglance opens on your PC, and it can be a whole translation or just a handful of strings: your org's name for a wing, say.

1. In the app, open **Settings → Look**, pick the language you want to start from under **Language**, and click **Save the words as a file**.
2. Open the file in any text editor. Under `words` there's one string on each line, with its key on the left. Change the text on the right. You can delete every line you didn't change, and the file still works.
3. Give it a `name`, say which language it is in `for` if it's a new one (`nl`, `pl`), and leave `base` as it is. That's the language every string you didn't change shows in.
4. Back in **Settings → Look**, click **Open a file** and pick yours. Starglance shows how many strings it will use and how many it left out, and why, before it adds anything.

**Or make it in the app.** Under **Settings → Look → Language** on your PC, **Make your own** starts a new language from the one that's picked, and **Change** opens one of your own. The editor lists every string with the English beside it, the note for translators, and the room a short word has, and it checks each string as you type it. The page beside it changes as you go, so you can open the part of Starglance you're translating and read it. Search for the words you see on the page to find their string. A string that chooses its words by a number is edited as text: change the words inside the inner braces, keep `#` where the number goes, and add the forms your language needs (`few {…} many {…}`) beside `one` and `other`.

The rules below hold for your file too, but nothing is refused whole: a string that breaks one is left out and shows in the `base` language. A file of your own isn't held to `max`. The editor warns you when a string is longer than its room, and either way it's worth looking at the page to see that your words fit.

The strings marked `locked` in `notes.json` are never taken from a file of your own. They ask people to trust something, so only the languages the project supplies may word them. Saving a language's words leaves them out already.

[FILES.md](../FILES.md) has the format.

**To send your language to the project,** so that everybody gets it, or so that your fixes go into a language Starglance already comes in: open a pull request that puts your strings into `web/src/lang/<tag>.json`, or open an issue and attach your file if pull requests aren't your thing. The editor's **About** tab makes that file for you: **Copy as JSON** (and **Save as JSON** in a browser) gives only your strings, in the shape of the project's own files, with the keys in the English file's order. For a language Starglance already comes in, paste your lines over the same keys in its file. For a new one, the JSON is the whole file, named after the language's tag (`nl.json`). A language Starglance doesn't come in yet starts with an issue, because the list is the game's own languages for now.

## The rules a file has to keep

`web/lang-files.test.ts` checks them, and `npm test` in `web/` runs it.

- Only keys the English file has. A language the project supplies is meant to have every one of them; a string it lacks shows in English, and the checks warn of it without failing (decision 375.2). A file of your own may leave any out.
- The same `{values}` and `<tags>` as the English. You can move them to where your language needs them.
- Plurals your language has: `{n, plural, one {# ship} other {# ships}}`. Always give `other`.
- A choice keeps its case names: `{kind, select, mine {…} other {…}}`. Translate the text inside.
- A string with a `max` in `web/src/lang/notes.json` has only that much room. The notes there also say what a string is for.
- A string marked `locked` asks the player to trust something or says what a switch lets others do. Translate it exactly, no softer and no stronger.
- The game's own words for the game's things. Starglance, makers', and ships' names stay as they are. So do the tools' names: Quarry, Refinery, Market, Requisitions, Spacedock, and Ledger are the same in every language, with no article in front (decision 422.1).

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
