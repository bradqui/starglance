# Code signing and verifying downloads

**Releases of `starglance.exe` are code-signed, from 1.2.4 on**, with [Azure Artifact Signing](https://learn.microsoft.com/azure/artifact-signing/overview), Microsoft's signing service: the exe and every program file inside it. [Signed releases](#signed-releases) below says how it works and how to check a download. Releases before 1.2.4 aren't signed.

- Windows SmartScreen may still warn the first time you run a newly downloaded release, until enough people have run it: choose **More info**, see that the publisher is **Brad Quillen**, then **Run anyway**. If it says **Unknown publisher** or another name, the file isn't one of this project's releases: don't run it. Updates that Starglance installs itself don't show the warning.
- Windows 11's **Smart App Control** blocks a program Microsoft doesn't recognise unless it's signed by a trusted publisher, which is why unsigned releases couldn't run at all on a PC with it on, an update included. Signed releases meet that rule. If Windows still refuses to start an update, the updater puts the running version back under the app's name (1.2.4 and later) and says why; please tell us in an issue.

Signed or not, every release has a **build attestation**: a record, signed by GitHub, of which workflow built the exact file, from which tag and commit. You can check it yourself (below).

## How releases are built

`starglance.exe`, the Windows agent attached to each [release](https://github.com/bradqui/starglance/releases), is built by the [Release workflow](../.github/workflows/release.yml) on GitHub-hosted runners, from a tagged commit of this public repository. One job, with no access to signing, runs the tests and builds the web UI; a second packages the agent with PyInstaller from that built UI and signs it, and that job waits for the approval of a second person before it starts. The same workflow run records the attestation and the file's SHA-256 (`SHA256SUMS.txt`) and publishes the release. We never upload an exe by hand. That's our practice, not something GitHub enforces: someone with write access could make a release by hand, which is why the checks below look at the file itself.

The exe contains this project's code plus open-source dependencies, unmodified, as installed from PyPI and npm. The full list is in `pyproject.toml`, `uv.lock` (PyInstaller included, in the `build` group), and `web/package-lock.json`; the release build installs exactly those (`uv sync --locked`, `npm ci --ignore-scripts`: no npm package's install script runs), with actions pinned by commit; the job that signs runs no npm package, test, or development tool, only the Python packages that are in the exe and PyInstaller, and it doesn't install this project or take anything from a cache. One of those packages has no ready-built file on PyPI and is built there from its source, with build tools pinned in `pyproject.toml`. Only our own and our packages' program files are signed: the built page comes from the other job, the build stops if it holds a program file, and the last check fails on any file signed by someone other than this project, Microsoft, or the Python Software Foundation. The build uses PyInstaller's own open-source bootloader. The hub image installs from `uv.lock` and `web/package-lock.json` (`npm ci --ignore-scripts`) with hashes, on base images pinned by digest, and is pushed only after the release's approval; its digest is in the release, as `hub-image.txt`.

Once the project has a token for UEX, the community site the price lists come from, a release also holds that: one line of text, `starglance/uex-token`, which tells UEX that the app asking is Starglance. It's the one thing in the exe that isn't in this repository, it isn't a program, and it gives no access to anything of yours. The workflow takes it from a secret of the repository, which has nothing to do with signing; unsigned test builds hold it too ([docs/RELEASING.md](RELEASING.md#the-uex-token)).

## Checking a download

Start with the signature ([Signed releases](#signed-releases) has the command): `Valid`, and signed by `CN=Brad Quillen`. It's the one check that doesn't depend on the page the file came from.

Then the attestation, with the [GitHub CLI](https://cli.github.com), putting the version you downloaded in place of `1.5.0`:

```
gh attestation verify starglance.exe --repo bradqui/starglance --signer-workflow bradqui/starglance/.github/workflows/release.yml --source-ref refs/tags/v1.5.0
```

It prints the workflow, tag, and commit the file was built from, or fails if the file wasn't built by the Release workflow for that tag. Without the last two options it also passes for a file built by any other workflow in this repository, on any branch. The workflow it names is the tagged commit's own copy, so the attestation says where a file was built, not that a second person approved it: the signature is the check that says that. Every attestation is also listed on the repository's [Attestations](https://github.com/bradqui/starglance/attestations) page.

Without the CLI, compare the file's SHA-256 with the release's `SHA256SUMS.txt`, in PowerShell:

```
Get-FileHash starglance.exe
```

That shows the file wasn't damaged or swapped on the way, as long as you trust the release page itself.

## Antivirus warnings

Programs packaged with PyInstaller, especially unsigned ones, are sometimes flagged by antivirus software even though nothing is wrong with them. If Microsoft Defender flags a release, check it as above and report it to Microsoft as a false positive at <https://www.microsoft.com/en-us/wdsi/filesubmission> (that usually clears it in a day or two), and please tell us in an issue. For other antivirus products, use that product's false-positive form.

## Team roles

| Role | Members |
|---|---|
| Committer and release manager | [@bradqui](https://github.com/bradqui) (owner) |
| Reviewer, and the second person who approves each release | [@aukteris](https://github.com/aukteris) |

What GitHub enforces, for everyone, the owner included (nobody can bypass it):

- `main` changes only through pull requests. Each needs the approval of someone other than its author and other than whoever pushed to it last, and a new push clears an approval.
- The one job that can sign waits for the approval of someone other than whoever started the run.
- A published release can't be changed, and its tag can't be moved or deleted.
- Nobody can create a branch named like a release tag (`v*`), so a release's name only ever means its tag.

What GitHub enforces for everyone but the owner:

- Only the owner can create a release tag (`v*`) or a `stable/<x.y>` branch.

What is checked, not enforced:

- Releases are tagged from `main`, or for an urgent fix from a `stable/<x.y>` branch that takes changes the same way. The workflow's first job refuses any other tag, but that check is the tagged commit's own copy of the workflow. So the second person looks before approving: the tagged commit is on `main`, and the workflow file there is `main`'s ([docs/RELEASING.md](RELEASING.md), step 4).
- We use two-factor authentication on GitHub. GitHub can't require it on a personal repository, so that's our word, not a setting.

## Signed releases

A signed release is signed throughout: the exe, and every program file inside it.

- **Why the files inside.** `starglance.exe` is one file that carries Python and the libraries the app uses, about a hundred `.dll` and `.pyd` files, and unpacks them into a temporary folder each time it starts. Smart App Control checks each of those as it's loaded, so a signature on the exe alone wouldn't be enough.
- **How.** The files that their makers signed already (Microsoft's, and Python's own) are left as they are. The release workflow signs the rest before they're packed, builds the exe from the signed copies, signs the exe, then unpacks it again, and fails the release unless the exe and every program file in it carries a valid, timestamped signature ([`packaging/presign.py`](../packaging/presign.py)).
- **Who signs.** Azure Artifact Signing, for the maintainer as an individual: Microsoft checks their identity against government ID, and the certificate names them (name, city, state, and country). The signing key never leaves Microsoft's service. For each release the workflow signs in to Azure as itself (OpenID Connect), so the repository holds no signing secret. Azure accepts that sign-in only from a run of this repository in its `release` environment, and GitHub lets a run in there only once the second person has approved it. That approval is the lock: Azure doesn't look at which workflow file is running.
- **What's signed.** Only releases the Release workflow builds from a tag on `main` (or on a `stable/<x.y>` branch, for an urgent fix), after the second person's approval. Nothing is signed by hand, and trial runs of the workflow never sign.
- **Timestamps.** The service's certificates last three days, so every signature is timestamped, which keeps it valid after its certificate has expired.

To check a signed download, in PowerShell:

```
Get-AuthenticodeSignature starglance.exe | Format-List Status, SignerCertificate
```

`Status` is `Valid` for a signed release (`NotSigned` for an earlier one). The build attestation and the checksum above apply as before.

Signing doesn't remove SmartScreen's warning at once: Windows stops showing it for a release once enough people have run it.

**Updates.** Starglance's updater installs a signed update over an unsigned copy, and once a copy is signed it only accepts updates signed by the same publisher (the name and country on the certificate: the certificate itself is replaced every few days, and its city and state are left out of the comparison, so a move doesn't stop updates). So the first signed release reaches everyone as a normal update, and from then on the publisher stays the same.

## Privacy

This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it.

In particular, the agent connects only to the game on the same PC and to the fleet hubs the user links it to (each from an invite link, or a link from that hub's page that the user confirms in the app). It sends each hub only what the user chooses to share with that fleet. Once the user pairs a phone or tablet with *Show on other devices*, it also asks a name service for the PC's secure address on the home network (the project's by default, one the user names, or none: the user can switch it off), sending a random id, the PC's home-network address, and a certificate request. At start and every few hours it asks this repository's GitHub page which release is the latest (unless switched off), and on the Beta channel also GitHub's list of this repository's releases, sending nothing else. If the user switches on UEX's public price lists (off by default), it downloads its lists of prices, shops, and ships from `api.uexcorp.uk` while a tool that shows them is in use, sending nothing about the user or what they search for. When the user clicks **Update**, or has switched on automatic updates, it downloads the new release's `starglance.exe` and checksums from this repository's GitHub releases. Before replacing itself it checks the checksum and, for a signed build, that the new file is signed by the same publisher. See the [privacy policy](../PRIVACY.md) for exactly what's read, sent, and stored.

## Reporting

If you think a release is malicious or was not built from this repository, tell us via a [GitHub security advisory](https://github.com/bradqui/starglance/security/advisories/new) or an issue.
