---
description: "How Starglance protects each connection between the game, the app, your phones and tablets, your org's hub, and its downloads, and what it doesn't protect against."
---

# Security

Starglance has several parts that talk to each other. There's the game and the app on your PC, the cockpit page, phones and tablets at home, an optional name service, your fleet's hub, the browsers that open it, and the downloads that bring you new versions. This page covers how each connection is protected and what that protection doesn't do.

[Privacy](/privacy) covers what each part reads, sends, and keeps. If you find a security problem, please report it privately using [SECURITY.md](https://github.com/bradqui/starglance/blob/main/SECURITY.md).

## At a glance

| Connection | How it's protected |
|---|---|
| The game to Starglance | It stays on your PC (`127.0.0.1`). Game.log is read-only, and Starglance never touches game memory or Easy Anti-Cheat. |
| Starglance to the game (Actions) | Actions only go to Star Citizen while it's in front, from a fixed list, at most 10 a second. |
| The cockpit page | Only your Windows account on your PC can use it, through pages Starglance opened or this PC's key. |
| Phones and tablets at home | They're off until you switch them on. They need a pairing code, use HTTPS with a real certificate, and can't use Actions until you allow it for each one. |
| The name service | Its DNS updates are signed and limited to one zone, names can only point to home networks, and your PC's key never leaves it. |
| Your PC to your fleet's hub | Your PC connects out over HTTPS with its own key, and you choose what's shared. |
| Browsers to the hub | HTTPS, sessions stored as hashes, same-origin checks, and roles. |
| Downloads and updates | They're code-signed, with a build attestation and checksums, and updates only come from this project's releases. |
| Problem reports | Names and addresses are taken out, you see everything first, and they only go where you send them. |

## The game and Starglance

Starglance reads two things the game offers on your own PC:

- **The telemetry**, which the game serves on `127.0.0.1` once you switch it on in its `user.cfg`, or in its Options from Star Citizen 5.0 on. Starglance only connects to it on this PC and refuses any other address.
- **Game.log**, which is the game's text log. Starglance only reads it.

It also reads the game's own files for place names and your key bindings, and from Star Citizen 5.0 on, the Options the game saved. Those tell it whether Game Telemetry is on and what passphrase the game asks for. Starglance sends that passphrase back to the game on `127.0.0.1` and nowhere else, so it never goes to a hub, another device, a log, or a problem report.

Starglance never reads or writes the game's memory, and it never touches Easy Anti-Cheat. The only game file it changes is `user.cfg`, when you switch telemetry on or off. It saves a backup next to it first, and switching telemetry off puts the file back exactly how it was.

**What it doesn't protect against:** The telemetry belongs to the game, and Starglance can't change how it works. Up to 4.x, the game serves it without encryption or a password, so any program on your PC can read it too. 5.0 adds a passphrase, which keeps out programs that can't read your game's files, but it still isn't encrypted. Don't set the game's **Local Services Access** to *External* unless you want every computer on your network to be able to reach your game. Starglance warns you when it's on.

## Actions: keys to the game

[Actions](/guide/actions) are buttons that use your own key bindings or, on Star Citizen 5.0, the game's own way for apps to use an action. Apart from the passphrase the game asks for, they're the only thing Starglance sends to the game, and they follow rules that no setting, device, or hub can loosen:

- **They only go to Star Citizen, and only while it's in front.** Starglance checks before every action that the window in front belongs to `StarCitizen.exe`. If it doesn't, nothing is sent and the button says why. Keys never go to another program.
- **They only come from a fixed list.** A page asks for an action by the game's name for it, like "landing gear," and never for a key, so nothing else can be typed into the game. The list is the game's own labeled actions, without the ones on our **never list**. Those are self-destruct, firing guns or missiles, and steering, aiming, or walking, and you can't use them from anywhere.
- **Each request is one action.** Starglance takes at most 10 a second from each source. There are no macros or sequences, and telemetry never sets anything off. If a button never says it was released, Starglance lets go of the key after 30 seconds.
- **Guarded actions have a cover.** These are the ones you can't undo, which are eject, emergency exit, respawn, jettisoning cargo, and the door locks. A phone or tablet needs a second switch before it can use them.
- **Every action is noted,** whether or not it was sent, along with where it came from. That's kept with the last 30 minutes for [problem reports](/guide/problem-reports).

Here's who can use Actions:

- The cockpit page on this PC can.
- A phone or tablet can if you paired it over the secure address and switched Actions on for it ([below](#actions-from-a-phone-or-tablet)).
- You can from a fleet's page, if you're signed in and you've switched this on for that fleet ([below](#actions-from-your-fleet-s-page)).

Bots never can. **Pause other devices**, under Settings → Agent → Other devices and in the tray menu, stops Actions from everywhere except the cockpit on the PC. Devices can still watch.

**What it doesn't protect against:** Actions sent as keys use Windows' normal keyboard input, the same way Stream Deck profiles and voice tools do. Anyone who can use your PC can use them too, just like they could use your keyboard.

## The cockpit page on your PC

Starglance serves the cockpit page at `http://127.0.0.1:8740`, and it never listens on your network for it.

- **Only this PC can reach it.** A request has to name `127.0.0.1` or `localhost`, which stops websites from reaching it through a trick called DNS rebinding.
- **Other websites can't use it.** A browser page has to come from the cockpit itself, so a website you visit can't read your telemetry through your browser or change anything.
- **Only your Windows account can use it.** Starglance only answers a page it opened, which is its own window or a browser you opened with **Open in browser** in the tray menu. That browser stays connected afterward. Any other page gets told how to open it properly and nothing else. Other programs need this PC's key, which Starglance keeps in your Windows user's folder where only your account can read it. Starglance itself never sends that key anywhere: a second copy of the app first has the running one prove it holds the key, and then proves each of its own requests, so a program that got to the port first learns nothing. Someone with another account on your PC, or a program running as another user, can reach the address but can't read your cockpit or change anything through it.
- **Changes have to come from the page.** A request from anywhere else can't change anything unless it has the key, which is how the command line works.
- **The page can only load and run its own files.** The browser holds it to that. Besides Starglance itself, it can only load ship models and pictures of items from FleetYards, each only if you said yes to it, and members' pictures from Discord. Your fleet's page can't load pictures of items at all.
- **A shared layout or theme can't have code in it.** A `.starglance` file is a list of settings, and Starglance checks each one, by itself, before it uses it. There's a picture in it for bots, which Starglance never uses. What it doesn't recognize is left out, and a file that's too big or isn't one of ours is turned away. If something ever got past that, the rule above would still stop it from running. Layouts and themes you get from someone in your fleet go through the same checks, and the browser holds your fleet's page to the same rule. For a layout with Actions buttons, you see what each one really does before you add it, and anything you can't take back always has a cover on it.

**What it doesn't protect against:** Programs running as you and administrators of the PC can read the key, the same way they could use your keyboard. In a browser, the connection is a cookie, and browsers keep cookies by address and not by port, so another local page you open at `127.0.0.1` in the same browser gets sent that cookie too. The program that serves that page receives the cookie, and with it that program can read and change whatever the cockpit can, for as long as this PC's key stays the same. That only applies to a browser you connected yourself, not to Starglance's own window. And up to 4.x, any program on the PC can read the telemetry straight from the game, as explained [above](#the-game-and-starglance).

## Phones and tablets at home

*Show on other devices*, under Settings → Agent → Other devices, shows the cockpit view on your home network. It's off until you switch it on, and only devices you pair can get in. [Second screens, tablets and phones](/guide/other-devices#a-tablet-or-another-pc-at-home) explains how to use it.

- **Pairing:** The PC shows a 6-digit code and a QR code that last 5 minutes and allow 5 tries. A paired device gets a random key in a cookie that pages can't read (HttpOnly) and that browsers leave out when another site sends or embeds something (SameSite=Lax). Anything that makes a change also has to come from Starglance's own page. The PC only keeps a hash of the key. You can pair up to 20 devices, and removing one cuts it off right away. If you tap **Scan the QR code** on the pairing page and allow the camera, the pictures stay on the device and Starglance only takes the six digits from the code.
- **Only your PC's address works.** A request has to name the PC's IP address, its name on your network, or its secure name, and a browser page has to come from that same address. That keeps websites from reaching it through DNS rebinding.
- **Devices can only watch unless you allow more.** They get the cockpit view, the fleet, and the Hangar, and they can **mark a moment** for a problem report. Actions and [**Full control**](#full-control) have their own switches for each device. Both start off, and both need the secure address.

### The secure address

The first time you pair a device, Starglance gets your PC a name from the [name service](#the-name-service), like `k3x9q2m7a1bc.home.starglance.net`, along with a real certificate for it. The name points to your PC's address on your home network, and the QR code opens `https://` on port 8742.

- **Your PC's key never leaves it.** Your PC makes its own key (ECDSA P-256), makes a new one with every certificate, and only sends a certificate request. The name service gets the certificate from a public certificate authority and hands it back, so your PC never contacts the authority itself.
- **Certificates stay current.** Your PC asks once a day whether it should renew. The name service also checks each authority's renewal information daily, so a certificate that's about to be revoked gets replaced in time.
- **HTTPS keeps other people on your network out.** They can't read what a device sees, copy its key, or change the page along the way. The device's cookie is marked Secure, so it's only ever sent over HTTPS.

### Actions from a phone or tablet

- A device can only use Actions if you **paired it over the secure address** and switched **Actions** on for it on the PC. It's off for every device until you do.
- **Guarded actions** have a second switch for each device.
- Every request has to come over HTTPS, with that device's cookie, from Starglance's own page. After that, the PC applies the same [rules](#actions-keys-to-the-game) it does for the cockpit, with a limit of 10 a second for each device.
- The PC shows each action a device uses. **Pause other devices** stops all of them at once and lets go of any key one is holding. Switching a device's Actions off or removing it cuts its connection.

### Full control

A device with **Full control** can act as your PC. It can use every Action, guarded ones too, because switching Full control on switches those on for that device. It can change what you share, in either direction, switch off or leave a fleet, use the game's telemetry switch, manage wings and op sign-ups, open Fleet settings with the hub's one-time sign-in link, make problem reports, check for updates, and edit your pages of Actions.

- It only works if you **paired the device over the secure address** and switched **Full control** on for it on the PC. It's off for every device until you do.
- Every request has to come over HTTPS, with that device's cookie, from Starglance's own page, and with the switch on. The limit is 30 every 10 seconds.
- **Some things can only be done on the PC,** whatever a device's switches say. A device can't change the list of devices, so it can't give itself or another device more access. It can't install an update or control the app's window. It also can't change who your PC trusts, so it can't join a fleet, link your PC to one, answer a **Link this PC** request, or change a fleet's **Actions from its page** switches.
- **The fleet's page it opens stays signed in as you for a day.** The PC tells the hub that a device asked, and the hub signs that page in for one day, where the PC's own is signed in for 30. That page can do what you can on the fleet's page, admin settings included if you're an admin, except what would outlast the day: it can't link a PC, show a code to sign in another device, connect Discord, or make an API key. You can sign it out sooner under **Your account → Signed-in devices**.
- The PC shows a notice with the device's name for every change it makes, and notes it for problem reports. **Pause other devices** stops all of them, and switching Full control off or removing the device cuts it off right away.

**What you're trusting:** Anyone holding the device unlocked can do what you can do on the PC, except manage devices and join fleets. That includes using any Action in your game and opening your fleet's page signed in as you, and if you're an admin of that fleet, they'd be signed in as an admin. The sign-in link works once and lasts two minutes, the PC shows a notice when a device asks for one, and you can sign that browser out under **Signed-in devices** on the hub. Only switch this on for a phone or tablet that's yours and has a lock.

### Without the secure address

Devices pair over plain `http://` on port 8741 if you switched **Secure connection** off, the name service can't be reached, or your router refuses the name.

**What it doesn't protect against:** Plain HTTP isn't encrypted. Someone who can watch your network's traffic could see what a device shows, or copy its key and watch too. That's all they could do, because a device paired over plain HTTP can't use Actions. You should still only use it at home and not on public Wi-Fi. Whichever address you use, someone holding your unlocked phone can see what it sees and use whatever you've allowed it, so remove the device on the PC if you lose it.

## The name service

The name service gives each PC its secure name and certificate. The project runs one at `names.starglance.app`, its code is in the repository, and anyone can [run their own](/hub/name-service). It's only used once you pair a device, and you can switch it off with **Secure connection**.

- **A name can only point to a home network.** The service only accepts private addresses (10.x, 172.16–31.x, 192.168.x, and 100.64–127.x, which Tailscale uses), so nobody can use a name to point to a public site.
- **DNS changes are signed and limited.** The service changes its zone through signed updates (RFC 2136 with a TSIG key) to an ordinary DNS server. The server only lets that key change address (A) and challenge (TXT) records inside that one zone, and the service refuses any name outside it.
- **Certificates use a DNS check.** The service answers the certificate authority's DNS-01 check in the zone and removes the record afterward. It tries Google Trust Services first, and then Let's Encrypt.
- **A PC can only get a certificate for its own name.** The service checks the request, checks what the authority is asked for, and checks the certificate that comes back. A request that names anything else is refused.
- **Secrets are stored as hashes.** Each PC gets a random ID and a secret. The PC keeps the secret in Windows Credential Manager, and the service only keeps its hash.
- **There are limits.** The service takes at most 10 new PCs an hour from one address and 300 an hour in all. A PC can get a new certificate once a day at most, unless the authority wants it replaced.
- **It keeps very little.** It has each PC's random ID, its secret's hash, its home network address (which is in public DNS anyway), its current certificate, and when it last heard from the PC. It only uses the address a request comes from for the limits, and only in memory. It forgets a PC that never gets a certificate after 7 days, and one it hasn't heard from in 180 days. If you switch **Secure connection** off or move to another service, it's asked to forget your PC right away. [Privacy](/privacy) has the details.

**What it doesn't protect against:** You're trusting whoever runs the name service. They control the zone, so they could get a certificate for your PC's name and point that name at a server of their own, and so could anyone who took over its DNS key. A paired device that opened its page would then be talking to them, and they could do whatever that device is allowed to do on your PC. Every certificate shows up in public certificate logs. Your PC's name and home network address are public in DNS and in those logs, but neither one says who you are. If you'd rather not trust anyone with this, run your own, or switch **Secure connection** off. Devices then pair over plain HTTP and can only watch.

## Your PC and your fleet's hub

- **Your PC only connects out.** The hub never connects to your PC, and nothing on your PC listens for it.
- **The connection is encrypted.** Hubs use HTTPS and secure WebSockets. Starglance refuses a plain `http://` hub unless it's on this PC or your home network.
- **Each PC has its own key.** Your PC gets a random one when you join and keeps it in Windows Credential Manager, and the hub only keeps a hash. **Leave**, or `starglance unlink`, deletes it. You can also revoke it from **Your account** on the hub's page, and so can an admin.
- **Linking asks you first.** When you click **Link this PC** on a hub's page, Starglance asks that hub whose link it is and shows you the hub, the org, and the name. Nothing is linked until you choose **Join**, and the link's secret never reaches a page.
- **You choose what each fleet gets.** Anything you switch off is filtered out on your PC and never sent to that fleet. The hub checks too, and drops anything in a category your PC said is off.
- **There are limits.** The hub limits how fast each PC can send and refuses messages that are too big.

### Actions from your fleet's page

Joining a fleet doesn't let its page use Actions on your PC. You have to switch on **Actions from its page** in that fleet's card under **Settings → Agent**, and it's off for every fleet until you do. A second switch covers the guarded actions, which are eject, emergency exit, respawn, and the door locks. Only the cockpit page on the PC can change them, so a hub can't, and neither can a phone or tablet, even with Full control.

When it's on and you're signed in on that fleet's page, you can use Actions on your own PC while it's connected. The hub passes the request along, and **your PC decides**. It only accepts actions for its own member, checks that fleet's switches and Pause, and then applies every rule above. When it's off, your PC refuses, the page tells you where the switch is, and your pages of buttons aren't sent to that hub at all.

Other members and bots can't use Actions on your PC, because both the hub and your PC refuse them. The hub does get the list of game actions with your key bindings, so it can show buttons to you. It keeps that and your pages in memory while your PC is connected, and it doesn't show your pages to anybody else.

**What it doesn't protect against:** Whoever runs your org's hub can see everything you share with that fleet, so keep that in mind when you choose what to share. A hub can't do anything on your PC unless you switched on **Actions from its page** for that fleet. Once you have, your PC trusts what the hub says about who a request comes from. Someone who gets into your hub account, or controls the hub's server, could use Actions on your PC while it's connected. They'd still be limited by the rules above, and they'd only get guarded actions if you switched those on too. Only switch this on for a hub you trust that much. **Pause other devices** stops it, and **Signed-in devices** on the hub's page lets you sign out any browser.

## Browsers and the hub

- **The connection uses HTTPS,** which comes from the reverse proxy the hub runs behind ([Setting up a hub](/hub/running)). Over HTTPS, the hub's session cookies are marked Secure.
- **Sessions** are a random ID in a cookie that pages can't read (HttpOnly, SameSite=Lax). They last 30 days (one day for the page a paired device opens with [Full control](#full-control)), and the hub only keeps a hash. **Your account → Signed-in devices** lists every browser signed in as you, and you can sign any of them out.
- **Changes have to come from the hub's own page,** so another website can't act as you. Other sites also can't put the hub's pages in a frame.
- **Secrets are stored as hashes.** That covers invites, sign-in links and codes, PCs' keys, sessions, and API keys. The hub has to keep two things it can send on, which are the org's Discord client secret and its members' Discord tokens. **Download everything** leaves both out, and the tokens are encrypted in the database if the hub has a key (`HUB_SECRET_KEY`), which belongs somewhere apart from the database and its backups.
- **Codes don't last long.** A sign-in link from the app works once, for 2 minutes. A code for another device works once, for 10 minutes, and wrong guesses are limited.
- **Discord sign-in** is optional and uses your org's own Discord application. If your org sets a member role, the hub checks about once an hour whether each member who connected Discord still has it, and suspends them if they don't. Discord doesn't offer a permission for this that's limited to your org's server. The hub only asks about your org's server, though, and it can't list a member's servers or read messages. The sign-in page explains this too.
- **There are three roles,** which are members, officers, and admins. Officers can only do what the admins allow, and only admins can manage members, invites, API keys, and settings. API keys for bots can read the fleet and make invites, but they can't use Actions or change settings.

**What it doesn't protect against:** A hub is only as safe as the server it runs on and the people who run it. Keep the server updated, and only make people admins if you trust them.

## Downloads and updates

- **Releases are code-signed.** Since 1.2.4, that covers the exe and every program file inside it, using Azure Artifact Signing. The signing key stays in Microsoft's service, and the repository doesn't hold any signing secret. Microsoft's service only signs for a run of this repository that a second person has approved. The one job that can sign doesn't run the page's build tools or the tests. It only runs the packages that go into the exe and the tool that packs it, and it waits for a second person to approve it.
- **They're built in the open.** GitHub builds each release with this repository's release workflow, from a tagged commit. It comes with a **build attestation**, which is a record signed by GitHub of the workflow, tag, and commit, and with a `SHA256SUMS.txt`. We never upload an exe by hand, and the attestation is how you can check that for any file.
- **Updates only come from this project.** The app downloads them from a fixed address on this project's GitHub releases, which it builds from the version number. A hub can say which version is current but not where to get it. Before installing an update, the app checks its checksum and, if the app itself is signed, that the same publisher signed the new file. It always refuses a broken signature.
- **It's up to you.** **Update automatically** is off unless you switch it on, and it only updates while the game isn't running. On the Stable channel, it also waits 24 hours after it first sees a release and checks that the release is still there. You can also switch off **Check for new versions** under Settings → Agent → Updates.

[Updating and checking downloads](/guide/updates) shows you how to check a download yourself.

**What it doesn't protect against:** The checksum comes from the same release page as the file, so by itself it only shows that the file arrived intact. The signature and the attestation show who made it. But all they prove is that a file came from this project's release pipeline. They can't prove that the people behind it weren't fooled or had their accounts taken over. That's why a second person has to approve each release, and why you should only switch on **Update automatically** if you're comfortable with it. If we ever have to pull a release, we'll delete it, we can revoke its signature, and the next release will say so. Windows SmartScreen may still warn you about a brand-new release until enough people have run it.

## Problem reports

- **They're made on your PC, and only when you ask.** The last 30 minutes are kept on your PC only, with aUEC amounts removed, and you can switch that off.
- **They're cleaned.** Your handle, other players' names, account and session IDs, IP addresses, hub addresses, fleet names, your PC's name, and your Windows user name are replaced or removed in every file.
- **You see them first.** You can read every file exactly as it will be sent.
- **They only go where you send them.** That's either one fleet's admins, through its hub, or your Downloads folder for a GitHub issue. Nothing is sent by itself, and the hub never contacts GitHub.

**What it doesn't protect against:** Starglance can only clean names out of lines it recognizes, so one could still be in a line it doesn't. That's why you see everything first. A fleet's admins see the whole report, including things you don't normally share with that fleet, like where you were. GitHub issues are public.

## Open source, and nothing sent to us

Starglance is open source under the MIT license, so you can check everything above in [the repository](https://github.com/bradqui/starglance). Each org runs its own hub, and there's no central service that holds your fleet's data.

We don't receive anything from your app or your org's hub, unless the project hosts that hub for your org. If we do, its sign-in page says **Hosted by**. The only other service we run is the optional [name service](#the-name-service), which sees what it needs to give your PC a secure name, and you can switch it off or use your own. You can also switch off the check for new versions on GitHub. [Self-hosting](/hub/self-hosting) lists every service Starglance can use and how to run or switch off each one.
