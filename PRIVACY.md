# Privacy

Starglance has two parts: the **agent**, which runs on your gaming PC, and the **hub**, which your org runs on its own server. There are no analytics, no ads and no tracking. The project's authors don't receive anything from your agent or your org's hub. The one service the project runs itself is optional: the **name service** that gives your PC a secure address on your home network, used only if you pair a device with *Show on other devices*, and you can switch it off (below).

## The agent (starglance.exe)

**What it reads, on your PC only**

- The game's **telemetry stream**, which the game offers on your own PC (`127.0.0.1`) once telemetry is switched on: ship, flight, warning lights, fuel, power, weapons, your vitals, seat and role. If the game's server doesn't describe its messages, the agent reads them from `StarCitizen.exe` (read-only).
- The game's **Game.log** (read-only), for what the stream lacks: your location in game terms (armistice zone, jurisdiction, server, star system, the planet or moon you're at, the landing area you're in), quantum routes, contracts, kills and losses, injuries, the ship you're aboard, and your in-game handle.
- The game's **place names**, from its own text file inside `Data.p4k` (read-only, once per game version, a few seconds), so a place shows as "Lorville" rather than `Stanton1_Lorville`. The names it keeps (about 50,000 short ones) stay in `%LOCALAPPDATA%\Starglance\names`.
- **Where the game is installed**: the usual folders on each drive, a folder you chose (Settings → Agent → Choose folder…), and, every 20 seconds, which program's window is in front: if it's `StarCitizen.exe`, its folder, which Starglance remembers if it didn't know it. Nothing else about that program, or any other, is kept or sent.
- Your **key bindings**, for Actions: the game's default bindings, with their names, from inside `Data.p4k` (read-only, once per game version; kept in `%LOCALAPPDATA%\Starglance\bindings`), and your own changes from the game's `actionmaps.xml` (read-only, again whenever you change them in the game).
- The game's **user.cfg**, only when you switch telemetry on or off (Agent settings, or `starglance on` / `off`). It keeps a backup and restores the file exactly when you switch it off.

It never reads game memory and never touches Easy Anti-Cheat. The only thing it ever sends the game is a key you bound yourself, when you press an Actions button (below).

**What it sends, and where**

- **Your cockpit view** is served on `127.0.0.1` and accepts connections from this PC only.
- **Keys to the game, only when an Actions button is used**: in the cockpit on this PC, on a phone or tablet you've switched Actions on for (*Show on other devices*), or by you, signed in on your fleet's page (the hub passes it to this PC, which checks it's you). The key you've bound to that action in the game goes to Star Citizen only while it's the window in front, never to another program. Bots and other members can't. **Pause other devices** (Settings → Agent, or the tray) stops all but the cockpit's.
- **Other devices**, only if you switch on *Show on other devices* (Settings → Agent): the same view on your home network (port 8741), to devices you've paired with a code shown on this PC. A device paired over the secure address can also use your Actions once you switch them on for it, and, with **Full control** switched on for it, do what this PC's page does (your fleets and sharing, the telemetry switch, wings, ops, crew, problem reports; never the list of devices, updates or the window). Any paired device can mark a moment for a problem report, which only tells this PC to keep those minutes; reports are made and sent on this PC, or from a device with Full control, which this PC notes. Devices paired before your PC had a secure name use plain HTTP, so someone who can watch your network's traffic could see what they see. Switching it off closes the ports (8741, and 8742 for HTTPS).
- **The name service**, only once you pair a device with *Show on other devices*, and only while its **Secure connection** setting is on (Settings → Agent → Other devices; on by default, or point it at your own name service, or switch it off). It gives your PC a name of its own on your home network, like `k3x9q2m7a1bc.home.starglance.net`, and a real certificate for it, so phones and tablets get an HTTPS page with nothing to set up. The agent sends the project's name service (`names.starglance.app`): a request to register (it answers with the random name and a secret), your PC's address on your home network (like `192.168.1.20`) whenever it changes, and a certificate request for that name, made from a key that never leaves your PC. Once a day it asks whether to renew. The name service gets the certificate from a certificate authority (Google Trust Services, or Let's Encrypt), which publishes the name in public certificate logs, as for every web certificate. The name and your home-network address are in public DNS, since that's how a phone finds your PC. Neither says anything about you: a home-network address is the same in millions of homes. The service also sees the public IP address your requests come from, used only to limit how many PCs one address can register, and not stored. It keeps your PC's random name, a hash of its secret, its home-network address, its current certificate and when it last heard from it; it forgets a PC it hasn't heard from in 180 days. Switching **Secure connection** off asks the service to forget your PC at once, and deletes the name, key and certificate here. The service's code is in this repository, so anyone can run their own (deploy/README.md).
- **To the hubs of the fleets you join, and nowhere else.** A hub's address comes from that org: in its invite link, or in the **Link this PC** link its page hands to Starglance. Opening such a link makes Starglance ask that hub whose link it is (the org's name and your name there), so it can ask you to confirm; nothing else is sent until you choose **Join**. You can be in several fleets (one per org); each hub gets only what you share with that fleet, and nothing while you've switched that fleet off. To each, it sends:
  - when you join: your display name and your PC's name, so you can tell your PCs apart;
  - while it runs: what you choose to share with that fleet (Agent settings, or `starglance share --hub <fleet>`). The categories are status (in game, on foot or seated, your seat, your in-game handle), ship, weapons, vitals, uec, location, mission and combat. Everything is on by default. Anything you switch off never leaves your PC;
  - once each time it starts: the game's list of ship names, read from your game's own files (the same file as place names), so ops can offer every ship. It's the game's list, nothing about you or what you own;
  - while it's connected: your Actions catalog (the game's action names and labels, and the keys you've bound to them) and your pages of buttons, so the fleet page can show them to you. The hub keeps them in memory only while your PC is connected, and shows them to nobody else;
  - if you give fleet members a crew role: who has which role on your ship, and the actions it covers, so their page can show those buttons (in memory while your PC is connected; your PC checks every action itself).
- **Update notices**: when it starts and every few hours, and when you click **Check now** (Settings → Agent → Updates), the agent asks this project's GitHub page which release is the latest (one request to `github.com/bradqui/starglance/releases/latest`; the answer is a redirect naming the version). GitHub sees your IP address and that it's Starglance, as for any web request; nothing about you or your game is sent. Switch it off under **Settings → Agent → Updates → Check for new versions**. Your org's hub also says which agent version is current.
- **Updates**, only when you click **Update** or switch on *Update automatically* (Settings → Agent; off by default): the app downloads that version's `starglance.exe` and its checksum file from this project's GitHub releases, and nothing else. GitHub sees the download, as for any download from a browser; nothing about you or your game is sent. The address is fixed in the app; a hub can only say which version is current, not where to download it.

- **A problem report, only when you click Send** (Report a problem → *Send to my fleet's admins*): the report file goes to the hub of the fleet you pick, with this PC's key. Its admins see the whole file: a few minutes of your telemetry, Game.log and Starglance's log, with names, IDs and addresses taken out, including what you don't otherwise share with that fleet (where you were, combat). You see all of it before sending.

If you never join a fleet and never pair a device, the agent sends nothing anywhere (except the update check above).

The **Tip** link in the app's and the fleet page's headers only opens the project's Ko-fi page in your browser. Starglance never contacts Ko-fi, and nothing about you goes with the link.

**Ship models**, only if you say yes (the Ship panel asks once; Settings → Display → Ship models changes it): the page showing your dashboard (the app's window, a browser on *Show on other devices*, or your org's fleet page) loads each ship's 3D model from FleetYards, a community site: from `api.fleetyards.net`, with the files from `storage.fltyrd.net`. The requests name only the ship model, and for fitted guns the gun's model; FleetYards sees your IP address, as for any web request. The agent itself never contacts FleetYards. Starglance stores no models: your browser caches the files, and the page keeps a list of which game ship is which FleetYards model, for a week. Until you say yes, the page draws a generic ship of its own and contacts no one. The live demos on the docs site ask the same question.

The app's window is Microsoft Edge WebView2, part of Windows: like Edge, it may contact Microsoft for its own updates and safety checks. Starglance itself sends it nothing about you.

**What it stores on your PC**

- The key that links this PC to your org's hub, in Windows Credential Manager (if Credential Manager can't be used, in a file in the folder below).
- Its settings (hub address, what you share, your display name), its window's size and position, the page's own storage (your dashboard layouts and theme), caches and a log file, all in `%LOCALAPPDATA%\Starglance`.
- **Paired devices**, if you use *Show on other devices*: for each, a rough name ("Safari on iPad"), when it was paired and last seen, and a hash of its key, in `other-devices.json` in the same folder. The device keeps the key in a cookie.
- **The secure name**, if one was set up (above): its name, your home-network address it last sent and the certificate's dates in `secure-name\state.json`, the key and certificate in `secure-name\`, and the secret that proves the name is yours in Windows Credential Manager (if Credential Manager can't be used, in `secure-name\secret`).
- **Updates**: whether automatic updates are on, and the last version installed that way, in `updates.json`. While updating, the previous exe sits next to the new one as `starglance.old.exe` for a few seconds.
- **The app itself**: the first time it's opened, `starglance.exe` copies itself to `%LOCALAPPDATA%\Programs\Starglance` and runs from there, with a Start menu entry and an entry in Windows' installed apps (`HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Uninstall\Starglance`: its name, version and folder). It offers to delete the copy you downloaded. **Uninstall** (Settings → Apps) removes the app, those entries, the `starglance:` links and Start with Windows, and keeps the folder above (your settings and fleet links).
- **`starglance:` links**: each time it starts, the app registers itself for this user under `HKEY_CURRENT_USER\Software\Classes\starglance`, so a hub page's **Link this PC** button can open it. Uninstall removes it; deleting the app by hand leaves it behind, doing nothing without the app (delete it with `reg delete HKCU\Software\Classes\starglance /f` if you like).
- **Start with Windows**, only if you switch it on (Settings → Agent, or the tray menu): one value named `Starglance` under `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run`, which starts it in the tray when you sign in. Switching it off removes the value.
- **The last 30 minutes, for problem reports** (Settings → Agent → Problem reports; on by default): what the game sent, what Starglance made of it and each Actions button you pressed (which action, its key, whether it was sent), in `recent\`, with aUEC amounts removed. Anything older is deleted, except the 10 minutes around a moment you mark, which stay for a day. Switching it off deletes it all. It never leaves your PC by itself.
- **Problem reports**, only when you make one: a file in your Downloads folder with the minutes you picked, the game's Game.log lines for them and Starglance's own log. Your handle, other players' names, account and session IDs, IP addresses, hub addresses and fleet names are replaced; you see all of it before it's saved. You choose whether to send it to your fleet's admins (above) or attach it to a GitHub issue, which is public. A hotkey to mark a moment, if you pick one, is registered with Windows only while Starglance runs.
- Recordings, only if you run the capture tool yourself (`tools/capture.py`, from the source code). They stay in a local folder, with aUEC amounts removed.

**Stopping**

- To stop sharing something, switch it off in Agent settings.
- To stop sending to a fleet for a while, switch it off in Agent settings. To leave it, use **Leave** (or `starglance unlink --hub <fleet>`): its hub forgets this PC and the key is deleted from Credential Manager.
- To switch the game's telemetry off, use Agent settings or `starglance off`.
- To remove the agent, leave your fleets first (so their hubs forget this PC), then **Uninstall** it under Windows' **Settings → Apps** (or run `starglance.exe uninstall`): that removes the app, its Start menu entry, its installed-apps entry, *Start with Windows* and the `starglance:` links. Then delete the folder `%LOCALAPPDATA%\Starglance`, which Uninstall keeps. A copy run with `--no-install`, or before 1.2.4, isn't installed: delete `starglance.exe` and that folder.

## The hub (your org's server)

**Whoever runs your org's hub can see everything you share.** That's usually someone in your org; if the sign-in page says **Hosted by**, it's that host, who runs the hub for your org (their privacy and terms page is linked there). The hub keeps:

- your account: display name, role (member, officer or admin) and your org rank if it has ranks, the wings you're in or asked to join and which one you fly with, your FleetYards username if you enter one; your Discord ID and avatar if you connect Discord, and the tokens Discord gives the hub to re-check your server role;
- ops: the ones planned in the fleet, and your sign-ups (slot, the ship you'll bring, Going / Maybe / Can't, your note);
- after-action reports of ops you took part in: your name, slot, how long you were in game during the op, the ships you flew, your kills, ships lost and downs during it, and the aUEC you earned if you share aUEC. Kept until an admin deletes the report; deleting your account takes you out of every report;
- your linked PCs: name, when last seen, and a hash of each PC's key;
- the browsers signed in as you: a rough device name ("Safari on iPhone"), how and when they signed in, and when they were last active;
- fleet events (seat changes, quantum jumps, contracts, kills…) for 30 days, by default;
- problem reports you chose to send to the admins, for 30 days by default; you can delete yours under **Your account**;
- live state (what you share right now) in memory only, while you're online.

Admins can switch ship models off for the fleet page (Admin → Settings → Ship models); the hub itself never loads them.

If the org's admins switch on **FleetYards** (Admin → Settings), the hub reads the org's public fleet from FleetYards every few hours: its ships and their owners' FleetYards usernames, and FleetYards' ship catalog. Its requests name only the fleet; nothing about members is sent. Otherwise the hub contacts nothing but Discord, and only if the org set up Discord sign-in.

Org members see the fleet page. The org's admins can also manage members and invites, can create API keys for bots, which can read the same fleet information, and can download the hub's whole database (Admin → Settings → Download everything) as a backup or to move the org to another hub; the download leaves out Discord tokens.

On the hub's fleet page, **Your account** lets you unlink PCs, sign out devices and delete your account. Deleting your account removes your history from the hub.

## Questions

Open an issue at https://github.com/bradqui/starglance/issues. For your org's data, ask whoever runs your hub.
