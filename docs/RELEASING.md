# Releasing

The hub and the agent share one version number. A release consists of:

- `starglance.exe`, attached to the GitHub release;
- the hub image, `ghcr.io/bradqui/starglance-hub:<version>` and `:latest` (a beta: `<version>` and `:beta`).

There are two channels (decision 230.1). **Beta** releases are cut from `main` whenever there's something to try, with a tag and nothing else. A **Stable** release is cut when a beta has held up, or on its own for a small fix.

| | Tag | Version in the app and the hub | People read |
|---|---|---|---|
| Beta | `v1.5.0-beta.2` | `1.5.0b2` | 1.5.0 beta 2 |
| Stable | `v1.5.0` | `1.5.0` | 1.5.0 |

Agents learn of the release from GitHub's "latest release" (they check at start and every few hours), and from hubs, which announce their own version: an agent that's behind shows **Update** in the cockpit. Publish the release only once its assets are attached: the moment it's "latest", agents may download it. The hub refuses agents older than `MIN_AGENT_VERSION` (in `hub/starglance_hub/__init__.py`). Raise that only when an older agent would break or mislead the fleet, and never above the last Stable release: the workflow refuses a release that would shut out the app everyone on Stable has.

## Cutting a beta

Pick the version the betas lead to: the next minor (`1.5.0`) when there's something new, a patch (`1.4.6`) when there are only fixes. Then tag what's on `main`:

```
git switch main && git pull
git tag v1.5.0-beta.1
git push origin v1.5.0-beta.1
```

There's no pull request and no version to change: the files on `main` keep saying the last Stable version, and the build writes `1.5.0b1` into its own checkout (`tools/release.py stamp`). Everything in the beta was reviewed on its way into `main`, and a second person still approves the signing ([below](#cutting-a-stable-release), step 4). The [Release workflow](../.github/workflows/release.yml):

- refuses a tag that isn't on `main`, or isn't after every release and beta already out (`tools/release.py check`; try it first with `uv run python tools/release.py check v1.5.0-beta.1 --commit origin/main`);
- builds, signs, and attests the exe as for any release;
- pushes the hub image as `:1.5.0b1` and `:beta`, never `:latest`;
- publishes a GitHub **prerelease**, which `releases/latest` never points to, with notes gathered from the pull requests merged since the last beta (or the last Stable release, for the first one), the website's left out (the site isn't published for a beta; decision 277.1). They're gathered in the run's first job and shown on its page, for the approver to read, and published as they were read. The same file is built into the beta's page and its hub image (`release-notes.md`, read by `web/release-notes.ts`), so the app's What's new shows them, word for word;
- doesn't publish the docs site, and posts to Discord only if the `DISCORD_BETA_WEBHOOK` secret is set (a webhook in a channel of its own).

A beta that turns out bad is fixed by the next one (`v1.5.0-beta.2`), like any release: they're immutable too. If nobody should have it at all, delete it ([below](#if-a-release-must-be-pulled)).

**What a beta may not do**, because Stable and Beta apps and hubs meet in every combination:

- It never needs its other half. With an app or a hub of the last Stable release on the other side, a new feature works or stays hidden.
- It never changes a player's file so that the Stable app can't read it, and the Stable app never drops what a beta saved there (`tests/agent/test_back_and_forward.py`).
- Its database migrations are final once it's out: hubs on Beta have run them. A mistake in one is fixed by another migration.

## Cutting a Stable release

`main` only changes through pull requests whose checks pass, so the version bump goes through one too.

1. On a branch, set the new version in all three places:
   - `pyproject.toml`
   - `agent/starglance/__init__.py`
   - `hub/starglance_hub/__init__.py`

   and give [CHANGELOG.md](../CHANGELOG.md) and the site's [changelog](../site/changelog.md) the release's section. The notes are already written: each pull request says what players and admins will notice under `## Changelog` in its description, and nothing but a release edits either file (so pull requests open at once don't conflict in them). Gather them:

   ```
   git fetch origin --tags
   uv run python tools/pullreq.py changelog --write
   ```

   That reads every pull request merged since the last Stable release, betas or not (through the `gh` CLI) and puts each section, word for word, into the file's `## Unreleased` section, under the headings their authors gave them; notes with no heading go under "Other changes". Notes under `### The website` go to `site/changelog.md`'s `## Unreleased` instead (decision 277.1), so `CHANGELOG.md`, and with it the release, its announcement, and the app's What's new, holds only what changed in the app and the hub; a note that mixes the two is split into one for each. It lists the pull requests that had no section (write those notes yourself) and the ones that said None. Without `--write` it only prints. Then rename the heading in both files to `## 0.2.0 (2026-11-24)` (the site's has none if no pull request changed the website), put the notes in the order players should read them, and add a line at the top when the hub must be updated too. Keep to words players and org admins use (what they'll notice, not how it's done). The section is read before updating (the release, the announcement) and after it (the app's What's new), so write it to read right both ways: "This release has security fixes, so update soon if you haven't", not "Please update soon". The release's notes and its Discord announcement are that section, and the workflow refuses a tag without one.

   The branch is named `release/<version>`: that is what lets its pull request edit the changelog. Commit it with `uv lock` if it changed anything, open a pull request, and merge it once it's approved (by someone other than you) and the checks pass.
2. Tag the merged commit on `main` and push the tag (only the repository's owner can create a `v*` tag: a ruleset refuses anyone else's):

   ```
   git switch main && git pull
   git tag v0.2.0
   git push origin v0.2.0
   ```

3. The [Release workflow](../.github/workflows/release.yml) then:
   - checks the tag is a release tag (`v1.2.3`) on `main` (or its [`stable/` branch](#an-urgent-fix)), matches the versions, comes after every Stable release, and isn't released already (a tag that is gets nothing pushed or published again);
   - if the version had betas, checks that it **is** the last one: nothing that goes into the app or the hub may differ but the version. (The changelog, other Markdown, `docs/`, `site/`, and `tests/` may.) If something else was merged to `main` since, either cut another beta with it, or [release the beta as it was tried](#when-main-has-moved-past-the-beta);
   - runs the tests;
   - builds the web UI and `starglance.exe`;
   - signs the program files inside the exe and the exe itself, and checks every one ([code signing](#code-signing), since 1.2.4; a copy of this repository without the signing variables builds the same exe unsigned);
   - records a build attestation for the exe (`actions/attest`), so anyone can check where it came from;
   - pushes the hub image as `:<version>` and `:latest`, and as `:beta` too unless a newer beta is out, so hubs on Beta move on to it;
   - publishes the GitHub release with the exe and `SHA256SUMS.txt`, its notes starting with the changelog section (GitHub locks it and records a release attestation: [immutable releases](#releases-are-immutable));
   - posts that section to Discord, if set up (below).

   Keep those two names: the app's **Update** button downloads exactly `starglance.exe` and `SHA256SUMS.txt` from the `v<version>` release, and checks one against the other.
4. **The run waits at the `agent` job for a second person.** That job is the only one that can sign, and it runs in the `release` environment, whose required reviewer is someone other than whoever started the run ([setup](#setting-up-azure-artifact-signing), step 9). The reviewer opens the run under **Actions** and chooses **Review deployments → Approve**: once per release. Before approving, look at what's being released:

   - **The tag** is the one you expect.
   - **The commit being built is the tag's.** The run's page says it under the notes (**Built from commit**), and `git fetch --tags && git rev-parse v1.5.0^{commit}` says the same 40 characters. Every job builds that commit and not the name, because a name can be a branch's too (nobody can create a branch named `v*`: a ruleset refuses it).
   - **Its commit is on `main`** (or on the `stable/<x.y>` branch of an urgent fix): `git fetch && git branch -r --contains v1.5.0` names `origin/main`. The run's first job checks this too, but with the tagged commit's own copy of the workflow, so don't take its word alone.
   - **The workflow is `main`'s**: `git diff origin/main v1.5.0 -- .github packaging tools/release.py` shows nothing, or only what a pull request you know of changed.
   - **The notes** are what should go out. They're on the run's page, under **What's new in v1.5.0, as it will be published**, and the release and the Discord post use exactly that text. A beta's notes come from pull requests' descriptions, which can be edited after they merge, and this is the one place anyone reads them.
   - **The `page` job passed.**

   (With SignPath instead, SignPath emails you a signing request, and the workflow waits up to an hour for it.)

5. **Check that the site was published.** The Docs site run starts by itself when the Release run has finished, and takes about 6 minutes: `gh run list --workflow pages.yml -L 3`. If it failed, publish that release's site by hand, [by its tag](#docs-site).

### When main has moved past the beta

To release a beta as it was tried when `main` has something newer that players haven't tried (decision 291.1; 1.6.0 was released this way):

1. Make the release's branch from the beta's tag, not from `main`: `git switch -c release/1.6.0 v1.6.0-beta.2`. Set the version and write the changelog as in step 1 above, but gather the notes only up to the beta: `uv run python tools/pullreq.py changelog --write --ref v1.6.0-beta.2`.
2. Open the pull request into `main` as usual, and don't bring the branch up to date from `main`. **Merge it with "Create a merge commit"**, never squash or rebase: the branch's own commit has to end up on `main`.
3. Tag **the branch's last commit**, not the merge commit and not `main`'s tip, which have the newer changes: `git tag v1.6.0 <that commit>`. `uv run python tools/release.py check v1.6.0 --commit <that commit>` says first whether it may be released.
4. Before pushing the tag, the site can be tried from that commit: `gh workflow run pages.yml -f release=<that commit, all 40 characters> -f check_only=true`.

What was newer on `main` goes out with the next release. This needs no `stable/` branch and no second pull request for the changelog; `stable/` is for a fix to a version that `main` has left behind.

### An urgent fix

When `main` has things that aren't ready and Stable needs a fix now:

1. Make a branch from the last Stable release: `git push origin v1.4.5^{commit}:refs/heads/stable/1.4`. The ruleset protects `stable/*` much as it does `main` (reviewed pull requests only, no force pushes), so from here on it only changes that way. Two differences: only the repository's owner can create a `stable/*` branch, but at any commit, and anyone with write access can delete one. So whoever approves the release checks where the branch started: `git merge-base --is-ancestor v1.4.5 v1.4.6` succeeds, and everything between the two came in through pull requests.
2. Open a pull request into `stable/1.4` with the fix, the version (`1.4.6`), and its changelog section, from a branch named `release/1.4.6`.
3. Tag the merged commit `v1.4.6` and approve the signing. `:beta` doesn't move if a newer beta is out.
4. Bring the fix and the changelog section to `main` with a pull request of their own, and cut a beta with it if one is running. The next beta is after `1.4.6` whatever `main`'s files say.
5. Delete `stable/1.4` once a Stable release from `main` has the fix.

If `main` has nothing that isn't ready, none of this is needed: release the patch from `main`.

### Releases are immutable

Immutable releases are on for this repository (since 2026-12-13, so from the release after 1.4.5). Once a release is published, GitHub locks it:

- nobody can add, replace, or delete its files, so the exe and `SHA256SUMS.txt` that **Update** downloads stay the ones the workflow built;
- its tag can't be moved or deleted, and if the release itself is deleted, that tag name can never be used again;
- GitHub records a release attestation for the tag, the commit, and the files, which anyone can check: `gh release verify v<version> --repo bradqui/starglance`, and `gh release verify-asset v<version> starglance.exe --repo bradqui/starglance` for a downloaded exe.

The title and notes can still be edited. A release with something wrong in it, files included, is fixed by the next patch version, never in place. The workflow attaches the files before the release is published (`gh release create` with the files), which is what a locked release needs. A tag pushed but not yet released can still be run again with **Actions → Release → Run workflow** and the tag, for example after a failed run.

To try a change to `release.yml` or to how the exe is built before it ships, run it from your branch with **dry run** ticked and a tag, or `gh workflow run release.yml --ref <branch> -f tag=v1.5.0-beta.1 -f dry_run=true`. It builds and tests the exe and the hub image from that branch (the tag only names the release it stands in for, and needn't exist; what `check` would refuse is a warning) and passes them between the jobs, but signs, pushes, and publishes nothing. It still goes through the signing steps on unsigned files (which need signing, building the exe from the copies, listing what's inside), so only the signing itself is first tried by a real release.

**A dry run is also a test build** of its branch, for trying a feature in the game before it's merged (decision 282.1). It's named after the branch: the run is *Test build feat/tools-mining*, and the app says *test build feat/tools-mining* in its tray icon's name, in Settings → Agent, and in its log, and the exe's file description says it too. The version stays the tag's, so give the latest release (`-f tag=v1.6.0-beta.2`): the app's update check then works as it would, and the next real release updates over it. Download the exe from the run's **starglance-unsigned** artifact; it isn't signed, so Windows warns before starting it.

### If a release must be pulled

A release that shouldn't be out there: a bad bug is fixed by the next patch, as above. This is for the other case, a release that wasn't ours (an account was taken over, something got signed that shouldn't have been) or one that harms the PCs it runs on. Releases are immutable, so nothing is edited in place. In this order:

1. **Stop it spreading.** Delete the release on GitHub (its tag name is then burned for good, which is right). Then the hub image, which deleting the release doesn't touch: on the package's page on GitHub (Packages → starglance-hub → Package settings → Manage versions), delete the version that carries the pulled release's tag, and if `:latest` or `:beta` pointed at it, put them back on the release before (`docker buildx imagetools create -t ghcr.io/bradqui/starglance-hub:latest ghcr.io/bradqui/starglance-hub@<that release's digest, from its hub-image.txt>`). Run the Docs site workflow again from `main` if the site was changed, and delete the repository's Actions caches (Actions → Caches). The app's **Update** downloads from `releases/download/v<version>/`, so nobody can fetch it any more, and `releases/latest` falls back to the release before. On Stable, an automatic update waits 24 hours from when GitHub first told that PC of a release (a hub naming one doesn't start the day or use it up) and asks GitHub again before installing it, even with the regular check switched off, so a release deleted within a day is hardly installed by itself anywhere (on Beta there's no wait). If an account may be taken over, do the account steps first: change its password, sign out its sessions, revoke its tokens (`gh auth` tokens, personal access tokens, authorized apps), and check the repository's collaborators, rulesets, environments, and Actions variables are as they were.
2. **Stop hubs recommending it.** A hub tells agents its own version is current. If hubs already run the pulled version, their admins need the next good release (step 4) before agents stop being told about the bad one; say so in the announcement.
3. **Revoke the signature**, if the file is one nobody should trust: in the Azure portal, on the Artifact Signing account, find the certificate by its thumbprint (`(Get-AuthenticodeSignature starglance.exe).SignerCertificate.Thumbprint` on the bad file), choose **Revoke**, and set the revocation time to just before the bad file was signed. It needs the subscription's Owner role, it's done in the portal only, and **it can't be undone**. Signing certificates are new each day and last 72 hours, so this touches only what that one certificate signed from that time on: every earlier release keeps its signature. If a good release was signed with the same certificate after that time, it goes too: release it again. Microsoft's documentation doesn't say how fast Windows learns of a revocation; assume hours to days, and don't count on it alone. If the signing service itself was misused, contact Azure support as well.
4. **Put out a good release** with a higher version number than the pulled one, from `main`, through the normal path, so that automatic updates and the hubs' notices move people forward. Its changelog entry says plainly what happened and what to do.
5. **Tell people where they'll see it:** the release's announcement on Discord, the changelog (which is the release's notes), and a line on the docs site's front page until it's old news. Say which version, how to tell which one you have (Settings → Agent shows it), and what to do: update, or download the new one by hand if the bad one can't be trusted to update itself.
6. **Afterwards:** write down what happened and what let it happen, in an issue; if it involved a security report or a break-in, also as a GitHub security advisory.

What limits the damage before any of this: a release needs a second person's approval to be signed, an automatic update installs only while the game isn't running and, on Stable, a day after the release, and [SECURITY.md](../SECURITY.md) says how to report a problem privately.

### Announcing releases on Discord

Each release can post its changelog to a Discord channel through a webhook: one card with the version's changelog section, a link to the release, and the release image at the bottom (`brand/discord/release-header-1200x400.png`, attached from the tag's files). A section too long for Discord is cut after the last whole line that fits and ends with "More in the release notes"; a dry run prints the post instead (`.github/scripts/discord_announce.py`). In the channel's settings: **Integrations → Webhooks → New Webhook**, name it Starglance, give it `brand/discord/release-bot-avatar-512.png` as its picture, **Copy Webhook URL**. Then in this repository: **Settings → Secrets and variables → Actions → New repository secret**, named `DISCORD_RELEASE_WEBHOOK`, with the URL as its value. Without the secret, releases just aren't announced; a failed post doesn't fail the release. Treat the URL like a password: anyone with it can post in that channel.

The first time the hub image is pushed, make the package public on GitHub so servers can pull it without signing in: **Packages → starglance-hub → Package settings → Change visibility → Public**.

## Docs site

The docs and the live demos are published on GitHub Pages, at https://www.starglance.app/, by the [Docs site workflow](../.github/workflows/pages.yml) after each Stable release (decision 241.1): when the Release workflow has finished for a Stable tag, which means the second person approved it, the site is built from that release's commit and published, so the guide never describes what players can't download yet. Pushing a tag publishes nothing by itself, and neither does a beta, a dry run, or a failed run. The released commit has to be on `main`, but needn't be its newest; after an urgent fix from a `stable/` branch, or a Release run started again by hand, publish by hand. It also builds, without publishing, on every push to `main` (everything, the screenshots and clips included) and on pull requests that touch it, which check only what they can break (decision 276.1): a pull request that changes only the guide's text builds the site alone; anything else runs the demos, the phone and big-screen checks; the screenshots and clips run only when their script, the demos, or this workflow changed, and otherwise `site/scripts/stand-ins.mjs` puts a copy of a committed screenshot where each would be, so the site still builds. The checks are jobs of their own, at the same time (decision 351.1): **what to check** decides which commit and what to run, **phones** has a leg for each screen size, in English and again in the made-up language (decision 343.1), **screens** is the big screens, in both too, and **build** makes the site, with the demos and the screenshots and clips or their stand-ins. A usual pull request is through in 3 to 4 and a half minutes, and a run that takes the screenshots in about 9 (the pictures wait for the demo's ship to be drawn, which the workflow's machine does in software). That's with a machine free for each job: when many pull requests are pushed at once, the jobs wait their turn and a run takes as long as it used to, or longer. A leg that fails says its size in its name and the script's own lines in its log; `PHONE_SIZE=390x844 npm run phone` in `site/` runs that leg on your PC. A size added to `site/scripts/phone.mjs` goes in the workflow's list too (`tests/test_release_path.py` fails until it is). Nothing is published unless every one of these jobs passed. A change that breaks the screenshots without touching their script shows on `main`'s run, before the next release publishes the site. To publish by hand, run the workflow from `main` (Actions → Docs site → Run workflow). With the release left empty it publishes what's on `main`, for a fix to the guide between releases, so merge the fix first. With a Stable release's tag it publishes that release's own site, for when the run after the release failed: `gh workflow run pages.yml -f release=v1.6.0`. The release has to be out, and its commit on `main`. Tick **check only** (`-f check_only=true`) to do everything but publish, for any release's tag or a commit on `main` about to be released; run from a branch, it tries that branch's copy of the workflow (decision 291.1). The `github-pages` environment allows deploys from `main` only. The guide is Markdown in `site/` ([VitePress](https://vitepress.dev)); the demos are `web/demo/` (the real cockpit view and fleet page on the bundled recordings).

**A draft that's based on another pull request's branch waits for these checks** (decision 326.6). In a stack of drafts only the lowest shows what will merge, and one push to the stack started every job above for each of them. The checks run when the draft is marked ready for review, which it must be to merge, and on every push from then on; a pull request into `main` or a `stable/` branch is checked as a draft too, and the Tests workflow runs for all of them as before. To check a stacked draft before then: `gh workflow run pages.yml --ref <its branch> -f check_only=true`, which builds that branch by itself, the screenshots and clips included, and publishes nothing.

For search engines and AI tools, every page has a `description` in its front matter (a sentence or two, used in search results, link previews, and `llms.txt`; give a new page one). `.vitepress/config.mts` adds each page's address (canonical, Open Graph) and title, the sitemap and `robots.txt`, the app's details on the home page, and the FAQ's questions as structured data, and writes `llms.txt`, a plain map of the docs. The demos' own tags are in `web/demo/*.html`.

```
cd site && npm install
npm run demo                 # builds the demos into public/demo/ (needs uv and web's npm install)
npx playwright install chromium
npm run shots -- demo clips  # screenshots and clips of the demos (the workflow does this itself)
npm run dev                  # the site with live reload on http://localhost:5173/
```

The demo screenshots and clips are made fresh on every deploy, so they always match the release, but for two clips (below). **Every picture and clip shows FleetYards' real ships:** each browser the script opens has said yes to FleetYards before its page starts (`sayYes`), and a picture waits while a ship is still loading. A clip is filmed once its page is loaded, so it starts where its story does, and where somebody uses the page it has a drawn pointer, moved by the script (`film` and `hand` in `site/scripts/shots.mjs`). With ffmpeg installed, which the workflow sees to, each clip is encoded a second time and comes out about a fifth the size; without it the clip stays as it was filmed. The site's `<Clip>` plays one only while it's on the screen, and for someone who asked their system for less motion it shows the still with the browser's controls. **Two clips are committed** (`clip-themes` and `clip-your-theme`, `ON_A_CARD` in the script): in them a ship in 3D is drawn again with every design and theme while somebody uses the page, and with a real ship drawn in software, as the workflow's machine does, the page answers so late that they came out twice as long (31 s and 27 s for 13 s and 12 s). So they're filmed only in a browser that draws with a graphics card, which the script finds by itself: `npm run shots -- clips` on a PC that has one films all five, and the workflow films the other three and keeps these two as they're committed. Film them again after changing what they show (the designs, the themes, the theme editor), and look at the whole of each before committing it. The screens the demos can't show (Agent settings, problem reports, the hub's admin) come from a real agent and test hub: `npm run shots -- app` runs both in a temporary folder, with a made-up handle and PC name, and writes `site/public/shots/app/`, which is committed. Run it after changing those screens, and look at every picture before committing it.

The tools' pictures show real ships, prices, and game data (decision 505.1), so they can't be made from what's in this repository, or in a workflow. They're taken on a PC that has the game: `SHOTS_HOME=<folder> SHOTS_GAME=<the game's LIVE folder> npm run shots -- real`, where the first is a folder that holds only what came from outside: the yes to UEX's price lists and to FleetYards (`public-lists.json`: start an agent once with the folder as its `STARGLANCE_HOME`, never the real one, and switch both on in the Market), and what the agent downloaded or read since, which the script puts back after each run, so a second run the same day asks UEX for nothing. It needs no records. The script copies only that, gives the agent a made-up game folder with a link to the game's data file, so the pictures have the game's ships and parts and nothing of what the PC's player did, and then fills in the tools itself, through their own routes, with a made-up scene (`site/scripts/real-scene.mjs`: a mining session, refinery jobs, a loadout, a list, and what's in the Ledger). The scene names four ships and four ores, the ones the guide and the tests name; every part, shop, and place is picked when it's run, from what the agent answers, so none of UEX's, FleetYards', or the game's data is in the repository. It writes `site/public/shots/tools/`, and last a clip of Spacedock there (`clip-spacedock.webm` and its still), filmed in a browser that draws with the PC's graphics card where there is one, so the ship turns smoothly. `SHOTS_ONLY=spacedock,clip` takes only what it names (the tools by their ids, `clip`, `phone` for the tools at a phone's size, and `share` for the dialogs that share and open a layout with the game's own names for its buttons). The other groups take it too: `demo` knows `stills` (the cockpit's and the fleet's pictures), `language`, and `share`, and `app` knows `looks` (a member's own theme on the fleet's page, which is its last step) or any picture's name, and leaves the committed pictures it wasn't asked for as they are. `SHOTS_PORT` gives the agent another port than 8762. Look at every picture before committing it, and at the whole of the clip, for a handle, a PC's name, or a folder, and for more of the game's own text than a line or two.

When a feature changes, change its page in `site/` in the same pull request.

`site/package.json` overrides Vite to 6.4 or later: VitePress 1.6 asks for Vite 5, whose last release has known security holes in its dev server, and it builds and serves fine on Vite 6. Drop the override when VitePress 2 is released and you move to it.

One-time setup (done): **Settings → Pages → Source: GitHub Actions**.

## The UEX token

The price lists come from UEX, which knows an app by a token of its own. Releases and test builds carry Starglance's (`packaging/uextoken.py`, decision 350.1), so UEX can tell it's us and, in an emergency, we can cut old versions off. **It isn't in the source, and it isn't a secret once it's out:** anyone can read it out of the exe, and UEX lets open-source projects use its API. It's kept out of the repository and the logs so that it's ours to change, not because it protects anything.

- **Where it is:** the repository secret `UEX_TOKEN`, one for releases and test builds, because UEX allows one app for each account.
- **Which builds have it:** Stable releases, betas, and [test builds](#releases-are-immutable), so it gets a real try before a beta. Pull requests' checks, forks, and an exe you build yourself have none, never fail over it, and ask UEX without one.
- **Who can read it:** anyone who can push a branch to this repository, since a branch's own workflow can ask for it, and anyone at all once a release is out. Pull requests from forks can't. Only the Release workflow names it, and a test keeps it so (`tests/test_release_path.py`).
- **How it gets in:** the `agent` job writes it to `build/uex-token`, and the spec packs that as `starglance/uex-token`, beside the agent's own modules. The last check before the checksum opens the finished exe and says whether it holds the token it was given, yes or no. The run fails if it doesn't, a dry run too.
- **Without the secret a release fails**, Stable or beta, once the app has the code that sends the token: UEX's lock and its counts only work if every call carries it. Until that code is on `main` the release goes ahead with a warning, on the run's page too. So **add the secret before the first release that has the Market.** If a release stopped for this, add the secret and run it again (**Actions → Release → Run workflow**, with the tag). A dry run without the secret only warns.

**Setting it up** (the repository's owner):

1. On UEX, under **My Apps**, make the app's key, switch its version lock on, and set the version to `1.0`. It takes one version and matches it exactly. Every build with the key sends it as `X-Client-Version` (`KEY_VERSION` in `agent/starglance/publiclists.py`), releases and test builds alike. It isn't Starglance's version, and an ordinary release never changes it.
2. On GitHub: **Settings → Secrets and variables → Actions → Secrets → New repository secret**, name `UEX_TOKEN`. Paste the key there and nowhere else: not in an issue, a chat, or a session with an AI.
3. Make sure the `release` environment has no secret of that name (**Settings → Environments → release**). An environment's secret wins over the repository's, so releases would use that one and test builds the other, and the two could drift apart.
4. Try it with a [dry run](#releases-are-immutable): the check on the finished exe says `starglance.exe holds a UEX token: yes`. That shows it's in the exe, not that UEX takes it: start that test build, switch the price lists on, and see them arrive.

**Running from source**, a maintainer can put the token in a file named `uex-token` beside the agent's modules (`agent/starglance/uex-token`, one line). Git ignores it.

**Cutting old versions off** is for an emergency, such as a build that hammers UEX. It takes no new key, but it isn't gradual: the lock has one version, so the moment it's changed on UEX, every copy that sends the old one gets no new lists, players' and testers' alike. There's no way to stop only test builds.

1. Raise `KEY_VERSION` in a pull request (`1.0` to `1.1`, say).
2. Release it, and publish it: Stable too, since going back from Beta to Stable brings the old version back. This release gets no lists yet, because UEX still wants the old version.
3. Then change the version on UEX to match, exactly. From then on the new release gets its lists, and everyone who hasn't updated has no new ones. An automatic update on Stable waits a day, and some people update by hand, so the longer this can wait after step 2, the fewer are left without. It's a trade: until then, the ones who have updated are the ones without.

A copy that was refused asks again after 15 minutes, an hour, six hours, and then once a day, so one that updated early can take up to a day to get its lists back after step 3. Restarting Starglance and opening the Market asks at once.

A version that's cut off keeps the last lists it downloaded and gets no new ones; everything else in it works. It doesn't try again without the token, or cutting it off would do nothing.

**A new key is the last resort,** only for one that's being abused: whoever copied the key can copy the version too. UEX allows one app for each account, so expect that a key can only be replaced, not added beside the old one. Releases and test builds share it, and a release that's out can't be changed, so **every copy already out, a player's or a tester's, stops getting new lists at that moment** and until it's updated. So have the release ready first, then replace the key, update the secret, release, and check.

## Building the exe yourself

```
cd web && npm install && npm run build && cd ..
uv run --extra app --with pyinstaller==6.22.3 pyinstaller packaging/starglance.spec --noconfirm
dist\starglance.exe --help
```

An exe you build has no [UEX token](#the-uex-token) and asks UEX without one.

After a release, check it end to end: download `starglance.exe` and `SHA256SUMS.txt` from the release, then `sha256sum -c SHA256SUMS.txt` and `gh attestation verify starglance.exe --repo bradqui/starglance --signer-workflow bradqui/starglance/.github/workflows/release.yml --source-ref refs/tags/v1.5.0` (with the release's tag: without those two options it passes for a file built by any workflow here).

## Code signing

Releases are signed from 1.2.4 on; [CODE_SIGNING.md](CODE_SIGNING.md) says publicly what's signed, by whom, and how to check a download. Keep it true, along with the README and the docs site's *Getting started*, *Updating*, and FAQ pages, which say the same.

The choice (spec decision 59) is **Azure Artifact Signing**, Basic: $9.99 a month for 5,000 signatures. Individuals must be in the US or Canada and pass an ID check; the certificate shows the publisher's legal name, city, state, and country. The others looked at:

- **SignPath Foundation** ([below](#signpath)): free, with its certificate, for open-source projects that already have a public following (stars, forks, contributors, articles, or discussions elsewhere). It turned Starglance down for now; apply again once it has that.
- **Certum Open Source Code Signing**: about €69 a year, for individuals, "Open Source Developer, *your name*". The key is in Certum's SimplySign cloud, which wants a one-time code per session, so it's awkward to run unattended in Actions.

### How a release is signed

Windows 11's Smart App Control checks every program file a process loads, and `starglance.exe` unpacks about a hundred of them (`.dll`, `.pyd`) into a temporary folder at each start. A signature on the exe alone would leave those unsigned, so each is signed before it's packed (PyInstaller packs them byte for byte, so the signature comes out with them). **Two jobs, and only one of them can sign** (spec decision 103). The `page` job has no rights at all: it runs the tests and builds the page (`npm ci --ignore-scripts`, so no npm package's install script runs), and hands the built page on as plain files. The `agent` job, in the `release` environment, takes those files and runs only what ends up in the exe or packs it: the locked Python packages of the app and PyInstaller (`uv sync --locked --no-dev --no-install-project --extra app --group build`, then `uv run --no-sync`), never npm, the tests, or the development tools, and nothing from a cache. So no package that isn't in the exe anyway is ever in a position to ask Azure for a signature. And nothing from the page is signed (spec decision 236.3): the spec stops if the built page holds a program file, nothing under `web/` is staged, and the last check fails on a program file in the page or one signed by anyone but this project, Microsoft, or the Python Software Foundation. The `agent` job, with [`packaging/presign.py`](../packaging/presign.py):

1. runs the PyInstaller spec with `STARGLANCE_STAGE=build/presign`: it builds nothing, and copies there every program file the exe would hold that has no valid signature yet (Microsoft's and Python's own have);
2. signs in to Azure (`azure/login`, OpenID Connect) and signs everything in that folder (`azure/artifact-signing-action`), timestamped;
3. builds the exe with `STARGLANCE_SIGNED=build/presign`, which packs those copies in place of the originals;
4. signs the exe;
5. runs `presign.py check`: it unpacks the exe as it unpacks itself and fails the release unless the exe and every program file inside has a valid, timestamped signature. Its output lists who signed how many.

Steps 2 and 4 run only with the repository variables below set and never in a dry run; without them the release is built the same way from unsigned copies, and step 5 only reports. A release uses about 25 to 55 signatures, depending on how many files their makers signed.

The job installs python.org's Python (`actions/setup-python`) and stops uv downloading its own (`UV_PYTHON_DOWNLOADS=never`): python.org's program files are signed by their makers, while the builds uv downloads are unsigned, and some carry Microsoft runtime DLLs (`VCRUNTIME140.dll`) whose signature was cut off, which Windows then refuses to sign again.

### Setting up Azure Artifact Signing

Once, by the person whose name goes on the certificate. Microsoft's own walk-through is its [quickstart](https://learn.microsoft.com/azure/artifact-signing/quickstart).

1. **An Azure subscription that's paid for** (pay-as-you-go; free, trial, and sponsored subscriptions are refused). Its billing account must be of type *Individual*, with your legal name and address as on your government ID: the identity check reads them from there. A budget alert a little above the monthly price is worth setting.
2. **Register the service** on the subscription: **Subscriptions →** yours **→ Resource providers →** `Microsoft.CodeSigning` **→ Register**.
3. **Create an Artifact Signing account** (search the portal for *Artifact Signing Accounts*): any resource group and name, pricing tier **Basic**, a region near you. Note the account's name and the region's endpoint, for example `https://eus.codesigning.azure.net` for East US (the quickstart lists them). Billing starts now, for whole months.
4. **Let yourself verify an identity**: on the account, **Access control (IAM) → Add role assignment → Artifact Signing Identity Verifier**, assigned to your own user.
5. **Verify your identity**: on the account, **Identity validations**, switch the list from *Organization* to **Individual**, **New identity → Public**. It checks a government photo ID through Microsoft Authenticator. Wait for the validation to show as completed (minutes to days).
6. **Create a certificate profile**: on the account, **Certificate profiles → Create → Public Trust**, with the identity you verified. Leave *Include street address* and *Include postal code* unticked. Note its name.
7. **Let the Release workflow sign in, with no secret**: **Microsoft Entra ID → App registrations → New registration** (any name, such as `starglance-release`). Note its *Application (client) ID* and *Directory (tenant) ID*. Then, on the registration, **Certificates & secrets → Federated credentials → Add credential**, scenario **GitHub Actions deploying Azure resources**: organization `bradqui`, repository `starglance`, entity type **Environment**, environment `release`. That trusts only this repository's runs in that environment, whichever tag they build.
8. **Let it sign, and nothing else**: on the certificate profile, **Access control (IAM) → Add role assignment → Artifact Signing Certificate Profile Signer**, assigned to that app registration (search for it by name: the list shows only users at first).
9. **On GitHub**, in this repository's settings:
   - **Environments → New environment** `release`. Under *Deployment branches and tags* choose *Selected branches and tags* and add the tag `v*` and the branch `main` (for running the workflow again by hand). Add a **required reviewer** who isn't the person who cuts releases, and tick **Prevent self-review**: every signing then waits for a second person's click, and whoever started the run can't give it. This is what stops a stolen login from getting something signed: a tag push runs the workflow file from the tagged commit, so the checks inside `release.yml` only bind someone who didn't rewrite it, while the environment's reviewer is outside the workflow. (Without *Prevent self-review* it's no protection: a waiting run can be approved with the same login that started it.)
   - **Secrets and variables → Actions → Variables**, as *repository* variables (none of them is a secret):
     - `AZURE_CLIENT_ID` and `AZURE_TENANT_ID`: the two ids from step 7;
     - `ARTIFACT_SIGNING_ENDPOINT`: the endpoint from step 3;
     - `ARTIFACT_SIGNING_ACCOUNT`: the account's name;
     - `ARTIFACT_SIGNING_PROFILE`: the certificate profile's name.

   The signing steps run once `ARTIFACT_SIGNING_ACCOUNT` is set.
10. **Release**, then check the result: `Get-AuthenticodeSignature starglance.exe` says `Valid` with your name, and on a PC with Smart App Control on, a fresh download runs and the previous version updates to it. Windows' *CodeIntegrity → Operational* event log names any file it blocked (event 3077).

### Keeping signing working

- **Keep the subscription paid**, between releases too: signing stops when it lapses. Releases already out stay valid either way (their signatures are timestamped, and deleting the account or profile revokes nothing).
- **The identity check expires.** Microsoft sends reminders from 60 days before; renew it, or certificates stop being issued.
- **The publisher has to stay the same.** A signed copy only installs updates whose certificate names the same publisher as its own: the name (CN), organisation (O), and country (C). The city and state aren't compared (`selfupdate.publisher`): the issuer fills them in from an address in its own spelling, and they'd change with a move. If the name or country must change (a legal name, another certificate service): first ship a release, still signed as before, that names the new subject in `selfupdate.ALSO_TRUSTED`; give it time to reach everyone; then sign as the new publisher. Copies that never ran the release in between have to be downloaded again by hand.
- If signing ever has to stop, the last signed release should be one whose updater accepts unsigned updates again, or signed copies stay on it for good.

### SignPath

Not in use: kept in case Starglance moves to it (see *The publisher has to stay the same* first). Its step in the workflow runs only if its variables are set and Azure's aren't, and it signs the exe alone, so for Smart App Control it would first need to sign the program files in `build/presign` as well.

SignPath Foundation signs open-source projects for free, using its own certificate. Its rules ask for a public code signing policy page: rewrite [CODE_SIGNING.md](CODE_SIGNING.md) to say which certificate signs releases, with its credit line ("Free code signing provided by SignPath.io, certificate by SignPath Foundation") at the top, roles for approvers, and SignPath's contact for reports.

#### Before applying

- Turn on two-factor authentication on GitHub (Settings → Password and authentication). SignPath requires it for everyone in the signing roles.
- Have at least one unsigned release out, so they can see the project ships an exe.

#### Apply

Apply at https://signpath.org/apply with:
- the repository: https://github.com/bradqui/starglance;
- the license (MIT);
- what's signed: `starglance.exe`, built by GitHub Actions from this repo;
- the code signing policy: https://github.com/bradqui/starglance/blob/main/docs/CODE_SIGNING.md.

They review each project by hand, and no turnaround time is published. If they ask about the PyInstaller bootloader: it's PyInstaller's own open-source bootloader, unmodified, which every PyInstaller exe contains.

#### Once accepted

In SignPath (they set up the organization and usually the project with you):

1. **Project**: slug `starglance`, linked to the GitHub repository, with *trusted build system* = GitHub.com.
2. **Artifact configuration** (the workflow uploads a zip containing `starglance.exe`):

   ```xml
   <?xml version="1.0" encoding="utf-8"?>
   <artifact-configuration xmlns="http://signpath.io/artifact-configuration/v1">
     <zip-file>
       <pe-file path="starglance.exe" product-name="Starglance">
         <authenticode-sign />
       </pe-file>
     </zip-file>
   </artifact-configuration>
   ```

3. **Signing policy** `release-signing`, with:
   - the release certificate;
   - manual approval, one approver (you);
   - origin verification for tags `v*`.
4. **A CI user** with submitter rights on that policy. Make an API token for it.

In GitHub, open **Settings → Secrets and variables → Actions**:

- **Secret** `SIGNPATH_API_TOKEN`: the CI user's token.
- **Variables**:
  - `SIGNPATH_ORGANIZATION_ID`: from SignPath's organization page;
  - `SIGNPATH_PROJECT_SLUG`: `starglance`;
  - `SIGNPATH_SIGNING_POLICY_SLUG`: `release-signing`;
  - `SIGNPATH_ARTIFACT_CONFIGURATION_SLUG`: the configuration's slug. Leave it unset for the default configuration.

The signing step in the Release workflow runs only once `SIGNPATH_ORGANIZATION_ID` is set. Until then, releases are unsigned and their notes say so.
