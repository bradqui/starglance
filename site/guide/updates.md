---
description: "How Starglance updates itself from its GitHub releases, and how to check that your download is the real, signed starglance.exe."
---

# Updating and checking downloads

## Updating

When there's a new version, an **Update** button shows up in the top bar. Click it, and Starglance downloads the new version from the project's GitHub releases, checks it, and restarts in a few seconds. Your settings stay the way they were.

- Starglance asks GitHub for the latest version when it starts and every 6 hours, so you'll see the button whether or not you're in a fleet. Your fleet's hub will also tell you when you're behind.
- If you hear about a release before Starglance does, choose **Settings → Agent → Updates → Check now**.
- **Update automatically** installs new versions by itself when the game isn't running. On Stable, it waits 24 hours after it first sees a release, so if we have to pull one, you most likely won't get it. The **Update** button doesn't wait.
- If you turn off **Check for new versions**, you'll only hear about them from your fleet's hub or the [releases page](https://github.com/bradqui/starglance/releases).

Updates only ever come from the project's GitHub releases, at a fixed address. A hub can tell Starglance which version is current, but not where to get it. Before installing an update, Starglance checks it against the release's checksums.

If a new version doesn't start, the old one comes back by itself after about two minutes and tells you what happened.

## What's new

The first time Starglance opens after an update, it shows what changed in that version: the same notes as the release on GitHub and the announcement on Discord. On Beta, that's what changed since the beta before. Close it and it won't open by itself again until the next release. To read it again, choose **What's new** at the bottom of **Settings**, or under **More** on a phone. It's there on a paired phone or tablet and on your fleet's page too, but it only opens by itself in the app on your PC.

It shows the version you have. If you skipped some versions, **Every release, on GitHub** at the bottom of it has the notes for all of them. When a Stable release follows the betas you had, it shows that release's notes too, which cover all of its betas. Changes to this website are on [What changed on the site](/changelog).

## Stable and Beta

**Settings → Agent → Updates → Channel** picks which releases you get:

- **Stable** is for everyone, and it's what you have unless you change it. These releases have been tried for a while first.
- **Beta** gets new versions early, so some things may not work yet. If you find a problem, please [tell us](https://github.com/bradqui/starglance/issues) or use **Report a problem**. You'll get the Stable release too when it comes out.

Your fleet's hub can be on a different channel than you are, and everything still works together. A hub on Beta never moves you to a beta. If a new feature needs something your hub doesn't have yet, it stays hidden.

### Going back to Stable {#back-to-stable}

Choose **Stable** under **Settings → Agent → Updates**. You stay on the beta you have until a Stable release is newer, or you can choose **Go back** to install the latest Stable release right away. Your settings and fleet links stay either way.

An older version doesn't have what came after it. Going back to 1.6.0, that's the tools, other languages, custom layouts, and your own themes. It leaves what you saved there alone, and it's all back when you update again.

If a beta is broken enough that you can't get to Settings, you have three more ways back:

1. Right-click Starglance's icon in the tray and choose **Go back to Stable…**
2. Open a terminal and run this:

   ```
   & "$env:LOCALAPPDATA\Programs\Starglance\starglance.exe" update --channel stable
   ```

3. Download `starglance.exe` from the [latest release](https://github.com/bradqui/starglance/releases/latest) and run it. It asks if you want to replace the beta.

## Checking a download

Start with the signature, because it's the one check that doesn't depend on the page you downloaded from. Releases have been code-signed since 1.2.4, including every program file inside the exe. In PowerShell:

```
Get-AuthenticodeSignature starglance.exe | Format-List Status, SignerCertificate
```

`Status` should say `Valid`, and the certificate's subject should start with `CN=Brad Quillen`. That's also the publisher Windows shows when you start the file. If the status is anything else, or the name is someone else's, don't run it.

Every `starglance.exe` also comes with a **build attestation**. That's a record, signed by GitHub, showing that this exact file was built by the project's release workflow from that release's source, and anyone can check it.

With the [GitHub CLI](https://cli.github.com):

```
gh attestation verify starglance.exe --repo bradqui/starglance --signer-workflow bradqui/starglance/.github/workflows/release.yml --source-ref refs/tags/v1.5.0
```

Put the version you downloaded in place of `1.5.0` (a beta's tag looks like `v1.5.0-beta.1`). It names the workflow, tag, and commit the file was built from, and it fails if the file wasn't built by the release workflow for that version's tag. The last two options matter. Without them the check also passes for a file that any other workflow in this repository built. You can also see every attestation on the repository's [Attestations](https://github.com/bradqui/starglance/attestations) page. Versions 0.7.0 and earlier don't have one.

If you don't have the CLI, compare the file's SHA-256 with the one in the release's `SHA256SUMS.txt`. In PowerShell:

```
Get-FileHash starglance.exe
```

## If Smart App Control blocks it

Windows 11 has a feature called **Smart App Control** (under Windows Security → App & browser control) that only lets a program run if Microsoft already recognizes it or it's code-signed. Starglance has been signed since 1.2.4, so it should run, but earlier versions could be blocked with "Smart App Control blocked an app that may be unsafe." If it blocks 1.2.4 or later, please [open an issue](https://github.com/bradqui/starglance/issues), because it shouldn't.

- **If it happens during an update**, Starglance puts your current version back and the top bar says **Update failed**. Hover over it, or look under **Settings → Agent → Updates**, to see why. Versions before 1.2.4 didn't put it back. If Starglance won't start after a failed update from one of those, open the folder it's in, delete `starglance.exe`, and rename `starglance.old.exe` to `starglance.exe`.
- **If you want to update anyway**, you can switch Smart App Control off in Windows Security, run the new version, and switch it back on. Older builds of Windows 11 can't turn it back on without resetting Windows, so check yours first. It's a security feature, so that's your call.
- Updating from a version before 1.2.4 to a signed one works like any other update, because Windows checks the new version and not the one you have.

## If your antivirus flags it

Antivirus software sometimes flags programs packaged the way Starglance is (Python with PyInstaller), especially unsigned ones, even when nothing is wrong with them. If Microsoft Defender flags a release:

1. Check the file using the steps above.
2. Report it to Microsoft as a false positive at [microsoft.com/wdsi/filesubmission](https://www.microsoft.com/en-us/wdsi/filesubmission). That usually clears it up within a day or two.
3. Please [open an issue](https://github.com/bradqui/starglance/issues) so other people know.

If you use another antivirus, look for its false-positive form. You can read more about how releases are built in [CODE_SIGNING.md](https://github.com/bradqui/starglance/blob/main/docs/CODE_SIGNING.md).
