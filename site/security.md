---
description: "How Starglance protects each link between the game, the app, your phones and tablets, your org's hub and its downloads, and what it doesn't protect against."
---

# Security

Starglance is a few parts that talk to each other: the game and the app on your PC, the cockpit page, phones and tablets at home, an optional name service, your fleet's hub, the browsers that open it, and the downloads that bring you new versions. This page goes through each link: what protects it, and what it doesn't protect against.

What each part reads, sends and keeps is on the [Privacy](/privacy) page. Found a security problem? Please report it privately: [SECURITY.md](https://github.com/bradqui/starglance/blob/main/SECURITY.md).

## At a glance

| Link | Protected by |
|---|---|
| The game → Starglance | Your PC only (`127.0.0.1`); Game.log read-only; no game memory, nothing near Easy Anti-Cheat |
| Starglance → the game (Actions) | Only Star Citizen, only while it's in front; a fixed catalog with a never list; 10 a second |
| The cockpit page | Your PC only, and on it your Windows account only: pages Starglance opened, or this PC's key |
| Phones and tablets at home | Off until you switch it on; pairing codes; HTTPS with a real certificate; Actions per device, off until you allow them |
| The name service | Signed DNS updates limited to one zone; names only point at home-network addresses; your PC's key never leaves it |
| Your PC → your fleet's hub | Outgoing only, over HTTPS; a key per PC, stored as a hash; you choose what's shared |
| Browsers → the hub | HTTPS; sessions stored as hashes; same-origin checks; roles |
| Downloads and updates | Code-signed, with a build attestation and checksums; updates only from this project's releases |
| Problem reports | Names and addresses taken out, previewed, sent only where you choose |

## The game and Starglance

Starglance reads two things the game offers on your own PC:

- **The telemetry stream**, which the game serves on `127.0.0.1` once you switch it on in its `user.cfg` (from Star Citizen 5.0, or in its Options). Starglance only ever connects to it on this PC: it refuses any other address.
- **Game.log**, the game's text log, read-only.

It also reads, read-only, the game's own files for place names, your key bindings and, from Star Citizen 5.0, the Options the game saved: whether Game Telemetry is on and the passphrase the game asks apps for. That passphrase goes back to the game on `127.0.0.1` and nowhere else: not to a hub, another device, a log or a problem report. It never reads or writes game memory, and never touches Easy Anti-Cheat. The only file of the game's it changes is `user.cfg`, when you switch telemetry on or off: it saves a backup beside it first, and switching off puts it back exactly.

**What it doesn't protect against:** the stream is the game's, not Starglance's. Up to 4.x the game serves it unencrypted and without a password on `127.0.0.1`, so any program running on your PC can read it too; 5.0 adds a passphrase, which keeps out programs that can't read your game's files, and still doesn't encrypt it. Never set the game's **Local Services Access** to *External* unless you mean every computer on your network to reach your game: Starglance warns you when it is. That's how the game made it; Starglance can't change it.

## Actions: keys to the game

[Actions](/guide/actions) are buttons that use your own key bindings. They're the one thing Starglance sends the game, and they come with fixed rules that no setting, device or hub can loosen:

- **Only Star Citizen, only while it's in front.** Before every action, Starglance checks that the window in front belongs to `StarCitizen.exe`. If it doesn't, nothing is sent and the button says why. Keys never go to another program.
- **Only actions from the catalog, by name.** A page asks for an action by the game's name for it (like "landing gear"), never for a key, so nothing else can be typed into the game. The catalog is the game's own labeled actions, minus a **never list**: self-destruct, firing guns or missiles, and steering, aiming or walking. Those can't be used from anywhere.
- **A button box, not a bot.** One request, one action, at most 10 a second from each source. No macros, no sequences, nothing set off by telemetry. A held key is let go after 30 seconds if the button never says it's released.
- **Guarded actions** (eject, emergency exit, respawn, jettisoning cargo, door locks: what can't be undone) sit behind a cover on the page, and a phone or tablet needs a second switch for them.
- **Every action is noted**, sent or not, in the last 30 minutes kept for [problem reports](/guide/problem-reports), with where it came from.

Who can use Actions: the cockpit page on this PC; a phone or tablet you've paired over the secure address and switched Actions on for ([below](#actions-from-a-phone-or-tablet)); you, signed in on the page of a fleet you've switched this on for ([below](#actions-from-your-fleet-s-page)); and fleet members you've made [crew](#crew), for ship systems only. Bots never can. **Pause Actions from other devices** (Settings → Agent → Other devices, or the tray menu) stops all of them but the cockpit on the PC.

**What it doesn't protect against:** Actions use Windows' normal keyboard input, the same way Stream Deck profiles and voice tools do. Anyone who can use your PC can use them too, like the keyboard itself.

## The cockpit page on your PC

Starglance serves the cockpit page at `http://127.0.0.1:8740`, and only there: it never listens on your network for it.

- **Only this PC.** A request must name `127.0.0.1` or `localhost`, which stops a website from reaching it through a trick called DNS rebinding.
- **Not from other websites.** A browser page must come from the cockpit itself (its Origin), so a website you visit can't read your telemetry through your browser or change anything.
- **Only your Windows account.** Starglance answers a page only if Starglance opened it: its own window, or a browser you opened from its tray icon (**Open in browser**). That browser stays connected afterwards. A page that turns up by itself is told how to open it properly, and gets nothing else. Other programs need this PC's key, which Starglance keeps in your Windows user's own folder and sets so that only your account can read it. So someone else with an account on your PC, or a program running as another user, can't read your cockpit or change anything through it, even though they can reach the same address.
- **Changes come from the page.** A request that isn't from the connected page (its Origin) changes nothing unless it carries the key itself, which is how the command line and the app's second copy work.

**What it doesn't protect against:** programs running as you, and administrators of the PC. They can read the key, as they could use your keyboard. In a browser, the connection is a cookie, and browsers keep cookies by address, not port: another local web page you open at `127.0.0.1` in the same browser is sent it. And the game's own telemetry is the game's: up to 4.x any program on the PC can read it straight from the game (see [above](#the-game-and-starglance)).

## Phones and tablets at home

*Show on other devices* (Settings → Agent → Other devices) shows the cockpit view on your home network. It's off until you switch it on, and only devices you pair get in. [How to use it](/guide/other-devices#a-tablet-or-another-pc-at-home).

- **Pairing:** the PC shows a 6-digit code (and a QR code with it) that lasts 5 minutes and allows 5 tries; then it's gone and you make a new one. A paired device gets a random key in a cookie that pages can't read (HttpOnly) and that browsers leave out of what other sites send or embed (SameSite=Lax); anything that changes something must also come from Starglance's own page. The PC keeps only a hash of the key, at most 20 devices, and you can remove any of them, which cuts it off at once. The pairing page can read the QR code with the device's camera, if you tap **Scan the QR code** and allow it: the pictures stay on the device, and it takes nothing from the code but the six digits.
- **Only your PC's address.** A request must name the PC's IP address, its name on your network or its secure name, and a browser page must come from that same address, so websites can't reach it through DNS rebinding.
- **Watching, unless you allow more.** Devices get the view, the fleet and the Hangar, and can **mark a moment** for a problem report. Actions and **Full control** are separate switches for each device, off until you switch them on, and only for a device paired over the secure address ([below](#full-control)).

### The secure address

The first time you pair a device, Starglance gets your PC a name of its own, like `k3x9q2m7a1bc.home.starglance.net`, pointing at its home-network address, and a real certificate for it, from the [name service](#the-name-service). The QR code then opens `https://` on port 8742.

- **Your PC's key never leaves it.** It makes its own key (ECDSA P-256), a new one with every certificate, and sends only a certificate request. The name service gets the certificate from a public certificate authority and hands it back; your PC never contacts the authority itself.
- **Kept current.** Once a day the PC asks whether to renew. The name service checks each certificate authority's renewal information daily, so a certificate the authority is going to revoke is replaced in time.
- **What HTTPS gives you:** nobody else on your network can read what a device sees, copy its key or change the page on the way. A device paired over HTTPS keeps its key in a cookie marked Secure, sent only over HTTPS.

### Actions from a phone or tablet

- Only a device **paired over the secure address**, and only after you switch **Actions** on for it on the PC. Every device starts with them off.
- **Guarded actions** need a second switch for that device.
- Every request must come over HTTPS, with that device's cookie and the page's own Origin. Then the PC applies the same rules as for the cockpit ([Actions](#actions-keys-to-the-game)), with a limit of 10 a second for each device.
- The PC shows each action a device uses. **Pause other devices** stops every device at once and lets go of any key one is holding. Switching a device's Actions off, or removing it, cuts its connection.

### Full control

A device with **Full control** can act as your PC: what you share with your fleets (and switching one off, or leaving it), the game's telemetry switch, wings and op sign-ups, crew and Actions as crew, Fleet settings (the device is handed the hub's one-time sign-in link), problem reports, update checks and your pages of Actions.

- Only a device **paired over the secure address**, and only after you switch **Full control** on for it on the PC. Every device starts with it off.
- Every request must come over HTTPS, with that device's cookie, the page's own Origin and the switch, at most 30 every 10 seconds.
- **Never from a device**, whatever its switches: the list of devices itself (pairing, switches, removing, Pause), installing an update, and the app's window. So a device can't give itself or another device more. Nor what decides whom your PC trusts: joining a fleet or linking your PC to one, answering a **Link this PC** request, and a fleet's **Actions from its page** switches. Those are done at the PC.
- The PC shows a notice for every change a device makes, naming the device, and notes it for problem reports. **Pause other devices** stops every change from devices; switching Full control off, or removing the device, cuts it off at once.

**What it trusts:** the device. Anyone holding it unlocked can do what you can at the PC, except manage devices and join fleets. That includes opening your fleet's page signed in as you: the sign-in link works once and for two minutes, the PC shows a notice when a device asks for one, and the browser it signs in shows under **Signed-in devices** on the hub, where you can sign it out. If you're an admin of that fleet, it's an admin's sign-in. Switch it on only for a phone or tablet that's yours and locks.

### Without the secure address

If the secure name can't be set up (you switched **Secure connection** off, the name service can't be reached, or your router refuses the name), devices pair over plain `http://` on port 8741.

**What it doesn't protect against:** plain HTTP is unencrypted. Someone who can watch your network's traffic could see what a device shows, or copy its key and watch too. That's all they'd get: devices paired over plain HTTP can only watch, and can't use Actions even if they copy a key. Use it at home, not on public Wi-Fi. And on any address, someone holding your unlocked, paired phone sees what it sees, and uses what you've allowed it (Actions, or Full control); remove the device on the PC if you lose it.

## The name service

The name service gives each PC its secure name and certificate. The project runs one (`names.starglance.app`); its code is in the repository, and anyone can [run their own](/hub/name-service). It's only used once you pair a device, and **Secure connection** switches it off.

- **A name only points at a home network.** The service accepts only private addresses (10.x, 172.16–31.x, 192.168.x, and 100.64–127.x as used by Tailscale), so a name can never be used to point at a public site.
- **Changes to DNS are signed and limited.** The service changes its zone only through signed updates (RFC 2136 with a TSIG key) to an ordinary DNS server, and the server lets that key change only address (A) and challenge (TXT) records inside that one zone. The service itself refuses any name outside the zone.
- **Certificates by DNS check.** The service answers the certificate authority's DNS-01 check in the zone and removes the record afterwards. It tries Google Trust Services first, then Let's Encrypt.
- **Secrets as hashes.** Each PC gets a random id and a secret. The PC keeps the secret in Windows Credential Manager; the service keeps only its hash.
- **Limits.** At most 10 new PCs an hour from one address (300 an hour in all), a new certificate at most once a day per PC unless the authority wants it replaced, and small requests only.
- **What it keeps, and forgets:** each PC's random id, its secret's hash, its home-network address (which is in public DNS anyway), its current certificate and when it was last heard from. The address a request comes from is used only for the rate limit, in memory. A PC that never gets a certificate is forgotten after 7 days, one not heard from in 180 days along with its name, and switching **Secure connection** off or to another service asks it to forget your PC at once. Details: [Privacy](/privacy).

**What it doesn't protect against:** you trust whoever runs the name service. Because it controls the zone, its operator (or anyone who took over its DNS key) could get a certificate for your PC's name. To use one against you they'd also need to reach your home network or redirect its traffic, and every certificate is published in public certificate logs, where it can be seen. Your PC's name and home-network address are public in DNS and in those logs; neither says who you are. If you'd rather trust no one for this, switch **Secure connection** off (devices then pair over plain HTTP and can only watch), or run your own.

## Your PC and your fleet's hub

- **Your PC only connects out.** The agent opens a connection to the hub; the hub never connects to your PC, and nothing on your PC listens for it.
- **Encrypted.** Hubs use HTTPS and secure WebSockets. Starglance refuses a plain `http://` hub unless it's on this PC or your home network.
- **One key per PC.** Joining gives your PC its own random key. On your PC it's in Windows Credential Manager; the hub keeps only a hash. **Leave** (or `starglance unlink`) deletes it, and **Your account** on the hub's page, or an admin, can revoke it.
- **Linking asks first.** A **Link this PC** link from a hub's page only makes Starglance ask that hub whose link it is and show you the hub, org and name. Nothing is linked until you choose **Join**, and the link's secret never reaches a page.
- **You choose what's shared, per fleet.** Anything you switch off is filtered out on your PC and never sent. The hub checks too: it drops anything that arrives in a category your PC said is off.
- **Limits.** The hub limits how fast each PC can send and refuses oversized messages.

### Actions from your fleet's page

Joining a fleet doesn't let its page use Actions on your PC. That's a switch on the PC, one per fleet and off until you switch it on: **Settings → Agent**, in the fleet's card, **Actions from its page**. A second switch under it covers guarded actions (eject, emergency exit, respawn, door locks). Only the cockpit page on the PC itself can change them: not a hub, and not a paired phone or tablet, even one with Full control.

With it on, signed in on that fleet's page as yourself, you can use Actions on your own PC while it's connected. The hub passes the request down your PC's own connection, and **your PC decides**: it only accepts actions for its own member, checks that fleet's switches and Pause, and then applies every rule above. With it off, your PC refuses, and the page says where the switch is; your pages of buttons aren't sent to that hub at all. Other members can't unless you make them crew (below), and bots never can: the hub refuses them, and so would your PC. Your Actions pages and key bindings go to the hub so the page can show your buttons; it keeps them in memory while your PC is connected and shows them to nobody else.

### Crew

From the pilot seat you can give fleet members a role on your ship (Co-pilot, Engineer, Captain), so they can use those Actions from their fleet page. [How](/fleet/fleet-page#anyone-s-dashboard).

- **Your PC keeps the grants and checks every action.** The hub only learns who has which role so their page can show the buttons; it can't grant anyone anything, and an action without a grant is refused on your PC.
- **Ship systems only.** Crew actions are keys on your PC, acting as if you pressed them from your seat, so a role never includes anything personal (eject, exit seat, respawn, push to talk, your view) or guarded.
- **Nobody by default, and not for long.** Grants are kept in memory only and end when you take them back, use **Revoke all** (the Crew window or the tray), or close the game. Leaving your seat asks whether to revoke them. The cockpit shows who used what.

**What it doesn't protect against:** whoever runs your org's hub can see everything you share with that fleet: choose what to share with that in mind. For Actions, a hub can do nothing on your PC unless you switched **Actions from its page** on for that fleet, or made someone crew. Once you have, your PC trusts the hub's word about who a request comes from, so someone who gets into your hub account, or controls the hub's server, could use Actions on your PC (within the rules above, and guarded ones only if you switched those on too), or act as one of your crew, while it's connected. Switch it on only for a hub you trust that far. **Pause Actions from other devices** stops it, and **Signed-in devices** on the hub's page lets you sign out any browser.

## Browsers and the hub

- **HTTPS**, from the reverse proxy the hub runs behind ([Setting up a hub](/hub/running)). Over HTTPS, the hub's session cookies are marked Secure.
- **Sessions:** a random id in a cookie pages can't read (HttpOnly, SameSite=Lax), for 30 days; the hub keeps only a hash. **Your account → Signed-in devices** lists every browser signed in as you and signs any of them out.
- **Same-origin checks:** every change a browser makes must carry the hub's own Origin, so another website can't act as you. The hub's pages can't be framed by other sites.
- **Hashes, not secrets:** invites, sign-in links and codes, PCs' keys, sessions and API keys are stored only as hashes. The exceptions are what the hub has to send on: the org's Discord client secret and members' Discord tokens. **Download everything** leaves those out, and the tokens are encrypted in the database when the hub has been given a key (`HUB_SECRET_KEY`), kept apart from the database and its backups.
- **Short-lived codes:** a sign-in link from the app works once, for 2 minutes; a code for another device once, for 10 minutes, with wrong guesses limited.
- **Discord sign-in** is optional and uses the org's own Discord application. With a member role set, the hub re-checks each member who connected Discord about hourly: losing the role suspends them. Discord's permission for that check (your member info) isn't limited to the org's server, because Discord has no narrower one; the hub asks only about the org's server, and can't list a member's servers or read messages. The sign-in page says so.
- **Roles:** members, officers and admins. Officers can do only what the admins allow them; managing members, invites, API keys and settings is for admins only. API keys for bots can read the fleet and make invites, nothing more: no Actions, no settings.

**What it doesn't protect against:** the hub is only as safe as the server it runs on and the people who run it. Keep its server updated, and give admin to people you trust.

## Downloads and updates

- **Code-signed** from 1.2.4 on, with Azure Artifact Signing: the exe, and every program file packed inside it. The signing key stays in Microsoft's service, and only this repository's release workflow can use it; the repository holds no signing secret. The one job that can sign runs none of the page's build tools or the tests, only the packages that are in the exe and the packer, and it waits for a second person's approval.
- **Built in the open.** Each release is built by this repository's release workflow on GitHub from a tagged commit, with a **build attestation** (a record, signed by GitHub, of the workflow, tag and commit) and a `SHA256SUMS.txt`. Nobody uploads an exe by hand.
- **Updates only from this project.** The app downloads an update from a fixed address on this project's GitHub releases, built from the version number. A hub can say which version is current, never where to get it. Before installing, the app checks the checksum, and, once it's signed itself, that the new file is signed by the same publisher; a broken signature is always refused.
- **Your choice.** **Update automatically** is off unless you switch it on, and then only updates while the game isn't running. **Check for new versions** (Settings → Agent → Updates) can be switched off.

How to check a download yourself: [Updating and checking downloads](/guide/updates).

**What it doesn't protect against:** the checksum comes from the same release page as the file, so on its own it shows the file arrived intact, not who made it; the signature and the attestation are what show that. And what those show is that a file came from this project's release pipeline, not that the people behind it weren't fooled or their accounts taken over: that's what the second person's approval, and switching **Update automatically** on only if you're comfortable with it, are for. If a release ever has to be pulled, it's deleted, its signature can be revoked, and the next release says so. Windows SmartScreen may still warn about a brand-new release until enough people have run it.

## Problem reports

- **Made on your PC, only when you ask.** The last 30 minutes are kept on your PC only (aUEC amounts removed), and you can switch that off.
- **Cleaned:** your handle, other players' names, account and session IDs, IP addresses, hub addresses, fleet names, your PC's name and your Windows user name are replaced or removed in every file of the report.
- **Previewed:** you can read every file, exactly as it will be sent.
- **Sent only where you choose:** to one fleet's admins, through its hub, or saved to your Downloads for a GitHub issue. Nothing goes anywhere by itself, and the hub never contacts GitHub.

**What it doesn't protect against:** cleaning finds names in the lines Starglance recognizes; a line it doesn't know could still hold one, which is why you see everything first. A fleet's admins see the whole report, including things you don't otherwise share with that fleet (where you were, combat). GitHub issues are public.

## Open source, and nothing sent to us

Starglance is open source under the MIT license: everything above can be read and checked in [the repository](https://github.com/bradqui/starglance). Each org runs its own hub, and there's no central service holding your fleet's data.

The project's authors receive nothing from your agent or your org's hub, unless the project hosts that hub for your org (its sign-in page then says **Hosted by**). The only other service the project runs is the optional name service, which sees what it needs for your PC's secure name ([above](#the-name-service)) and which you can switch off or replace with your own. Asking GitHub for the latest version can be switched off too. [Self-hosting](/hub/self-hosting) lists every service Starglance can use and how to run or switch off each.
