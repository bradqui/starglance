## What and why

<!-- What changes for players or admins, and the issue it closes (Closes #N). -->

## Changelog

<!-- What players and admins will notice, in plain words, as it should read in the release notes: the release copies this section word for word. A heading groups it if that helps (### New, ### Fixes, ### Fleet page). Put changes to the website under ### The website: they go to the site's own changelog, not the app's What's new. Write None if they won't notice anything, with nothing else under the same heading. Don't edit CHANGELOG.md or site/changelog.md here. -->

## Checked

- [ ] `uv run pytest -q` and `uv run ruff check .`
- [ ] The guide in `site/` if a feature changed
- [ ] New, changed, or removed words are in every language, or this says which wait: `uv run python tools/words.py check`, and a look at what `changed` lists (docs/LANGUAGES.md)
- [ ] A new spec decision is numbered by this pull request (`<its number>.1`, `.2`), and a new migration takes a number no open pull request has

<!-- Changed the page (web/)? Go through the checklist at the end of docs/UI.md and add screenshots at desktop and phone size. Delete this section if not. -->
### Interface

- [ ] Tokens only; built from the settings kit where people fill in or choose something
- [ ] All five designs, dark and light
- [ ] Desktop sizes in every layout (no scrollbar, nothing cut off) and phone sizes
- [ ] Nothing jumps while readings change
- [ ] What moves follows docs/MOTION.md
- [ ] `npm run check` and `npm test` in `web/`
- [ ] Screenshots below
