# Privacy

Starglance has two parts. The **agent** runs on your gaming PC, and the **hub** is a server your org runs. There aren't any analytics, ads, or tracking. We don't receive anything from your agent or your org's hub, unless we host that hub for your org. If we do, its sign-in page says **Hosted by** (see [The hub](#the-hub-your-orgs-server)).

We do run one other service, and it's optional. The **name service** gives your PC a secure address on your home network. It's only used if you pair a device with *Show on other devices*, and you can switch it off. It's covered below.

## The agent (starglance.exe)

### What it reads on your PC

- **The game's telemetry.** The game offers this on your own PC (`127.0.0.1`) once telemetry is switched on. It has your ship, flight data, warning lights, fuel, power, weapons, vitals, seat, and role. From Star Citizen 5.0, it also has where you are by name, your CrimeStat, the contract you're tracking, and, if you switch on **Game Telemetry Debug Info** in the game, figures like your FPS and ping. Those figures are only shown on your own pages and never go to a hub. If the game's server doesn't describe its messages, the agent reads their definitions from `StarCitizen.exe`.
- **The game's Game.log.** This has what the telemetry doesn't, including where you are in the game (armistice zone, jurisdiction, server, star system, planet or moon, and landing area), quantum routes, contracts, kills, losses, injuries, the ship you're aboard, and your in-game handle.
- **The game's place names.** They come from a text file inside `Data.p4k`, so you see "Lorville" and not `Stanton1_Lorville`. The agent reads it once per game version, which takes a few seconds, and keeps about 50,000 short names in `%LOCALAPPDATA%\Starglance\names`.
- **Where the game is installed.** The agent looks in the usual folders on each drive and in a folder you chose under Settings → Agent → Choose folder…. Every 20 seconds, it also checks which program's window is in front. If that's `StarCitizen.exe`, it looks at the program's folder, remembers it if it's new, and reads the game from there if you started a different copy than the one it was reading, such as PTU instead of LIVE. It also looks at when each copy's `Game.log` was last written, because the one being written is the one you're playing. The game's anti-cheat decides what other programs can ask about the game, so if Windows won't give the folder, the agent goes by the name in Windows' list of running programs. It doesn't keep or send anything else about that program or any other.
- **Whether the game is running.** When the game starts, the agent finds its process once, by the name `StarCitizen.exe` and the folder it runs from. It keeps a handle to it that only says whether it's still running, so a crash doesn't leave you shown as playing. If Windows or the game's anti-cheat doesn't allow a handle, the agent looks for the name in the list of running programs while the game's log is fresh, every 15 seconds at most.
- **Your key bindings**, for Actions. The game's default bindings and their names come from inside `Data.p4k`, once per game version, and are kept in `%LOCALAPPDATA%\Starglance\bindings`. Your own changes come from the game's `actionmaps.xml`, which the agent reads again whenever you change them in the game.
- **The game's user.cfg.** The agent only changes this file when you switch telemetry on or off, in Agent settings or with `starglance on` and `off`. It keeps a backup and restores the file exactly when you switch telemetry off. It also reads the port and passphrase you may have set there for Star Citizen 5.0, without changing anything.
- **Which settings your game has.** Star Citizen 5.0 switches telemetry on differently, so the agent looks for the names of two settings in `StarCitizen.exe`, once per game version. It remembers the answer in `%LOCALAPPDATA%\Starglance\game-builds.json`.
- **The Options the game saved**, from Star Citizen 5.0 on, in `USER\Client\0\Profiles\default\attributes.xml`. They say whether Game Telemetry is on, whether other computers can connect to the game, and what the **Game Telemetry passphrase** is. The game asks every app for that passphrase, so the agent reads it each time it connects and sends it to the game on your own PC (`127.0.0.1`). It never goes to a hub or another device, and it's never written to a log, the last 30 minutes, or a problem report. If the agent can't find it, you can paste it in Settings → Agent. That one is kept in Windows Credential Manager, like your fleets' keys, until you choose **Forget it**.

Except for `user.cfg`, the agent only reads these files and never changes them. It never reads the game's memory or touches Easy Anti-Cheat.

It only ever sends the game two things. One is the game's own passphrase, when it connects for telemetry on Star Citizen 5.0. The other is an action when you use an Actions button. That's either a key you bound yourself or, if Star Citizen 5.0 lets apps use that action directly, the action's name.

### What it sends, and where

**Your cockpit view** is served on `127.0.0.1`, so only this PC can open it, and only your Windows account can use it. That means Starglance's own window, a browser you opened from its tray icon, or a program that has this PC's key. The key is `local-secret` in Starglance's data folder, and only your account can read it.

**Keys to the game** are only sent when someone uses an Actions button, and only to Star Citizen while it's the window in front. That can come from:

- The cockpit on this PC.
- A phone or tablet you've switched Actions on for, with *Show on other devices*.
- You, signed in on a fleet's page or in Starglance's Fleet view on another PC of yours. This only works for a fleet you've switched **Actions from its page** on for, under Settings → Agent, and it's off until you turn it on. The hub passes the request to this PC, which checks its own switch.

Bots and other members can't use them. **Pause other devices**, in Settings → Agent or the tray, stops all of these except the cockpit.

**Other devices** can show the cockpit view on your home network (port 8741), but only if you switch on *Show on other devices* under Settings → Agent, and only if you've paired them with a code shown on this PC. What a device can do depends on you:

- Any paired device can watch, and can mark a moment for a problem report. That only tells this PC to keep those minutes.
- A device you paired over the secure address can use your Actions once you switch them on for it.
- With **Full control** switched on for it, that device can also do most of what this PC's page does, and Actions are switched on for it too. That includes changing what you share with your fleets, the telemetry switch, wings, ops, Fleet settings signed in as you, and problem reports. It can't join a fleet, change a fleet's **Actions from its page** switches, change the list of devices, install updates, or control the window. This PC notes what it does.
- A device uses plain HTTP if you paired it before your PC had a secure name, or while it couldn't have one because **Secure connection** is off, the name service can't be reached, or your router refuses the name. Someone who can watch your network's traffic could then see what it shows. A device like that can only watch and mark a moment.

Switching *Show on other devices* off closes both ports (8741, and 8742 for HTTPS).

**The name service** is only used once you pair a device with *Show on other devices*, and only while **Secure connection** is on under Settings → Agent → Other devices. It's on by default. You can switch it off or use your own name service instead. It gives your PC a name on your home network, like `k3x9q2m7a1bc.home.starglance.net`, and a real certificate for it, so phones and tablets get an HTTPS page without you setting anything up.

- The agent sends three things to the project's name service at `names.starglance.app`. It asks to register, and gets back the random name and a secret. It sends your PC's address on your home network, like `192.168.1.20`, whenever that changes. It also sends a certificate request for the name, made from a key that never leaves your PC. Once a day, it asks whether to renew.
- The name service gets the certificate from a certificate authority, which is Google Trust Services or Let's Encrypt. The authority publishes the name in public certificate logs, the way it does for every web certificate.
- The name and your home network address are in public DNS, because that's how a phone finds your PC. Neither one says anything about you, since millions of homes use the same home network addresses.
- The service sees the public IP address your requests come from. It only uses that to limit how many PCs one address can register, and doesn't store it.
- It keeps your PC's random name, a hash of its secret, its home network address, its current certificate, and when it last heard from your PC. It forgets a PC it hasn't heard from in 180 days.
- When you switch **Secure connection** off, the agent asks the service to forget your PC right away and deletes the name, key, and certificate here.

The service's code is in this repository, so anyone can run their own ([deploy/README.md](deploy/README.md)).

**The hubs of the fleets you join** are the only hubs the agent sends anything to. A hub's address comes from that org, either in its invite link or in the **Link this PC** link its page hands to Starglance. When you open one of those links, the agent asks that hub whose link it is, so it can show you the org's name and your name there and ask you to confirm. It doesn't send anything else until you choose **Join**. You can be in several fleets, and each hub only gets what you share with that fleet, and nothing while you've switched that fleet off. This is what each one gets:

- **When you join,** it gets your display name and a name for this PC, so you can tell your PCs apart. The join dialog fills in your Windows computer name, and you can change it before anything is sent (or with `--machine` on the command line). The hub keeps it while the PC is linked, and forgets it when the PC leaves or is unlinked, also on any problem report it holds from that PC.
- **While the agent runs,** it gets what you choose to share with that fleet, in Agent settings or with `starglance share --hub <fleet>`. The categories are status (whether you're in the game, on foot or seated, your seat, and your in-game handle), ship, weapons, vitals, uec, location, mission, and combat. They're all on by default, and whatever you switch off never gets sent to that fleet.
- **Each time the agent starts,** it sends the game's list of ship names once, so ops can offer every ship. That comes from the same game file as the place names, and it doesn't say anything about you or what you own.
- **If you switched Actions from its page on for that fleet,** the hub gets the list of game actions, with their names, labels, and the keys you've bound to them, and your pages of buttons, while your PC is connected. This is so the fleet page can show you your buttons. A fleet you haven't switched it on for is only told that it's off. The hub keeps all of it in memory only while your PC is connected. It doesn't show any of it to other members.

**A problem report** is only sent when you click Send, under Report a problem → *Send to your fleet's admins*. The file goes to the hub of the fleet you pick, with this PC's key. Its admins see the whole file, which is a few minutes of your telemetry, Game.log, and Starglance's log, with names, IDs, and addresses taken out. It includes things you don't normally share with that fleet, like where you were and combat. You can read all of its text before you send it. The telemetry recording itself isn't shown, and has the same names taken out.

**GitHub** is contacted for two things:

- **To check for a new version,** the agent asks this project's GitHub page which release is the latest. It does that when it starts, every few hours, when you click **Check now** under Settings → Agent → Updates, when your org's hub mentions a newer version, and just before an automatic update. It's one request to `github.com/bradqui/starglance/releases/latest`, and the answer is a redirect that names the version. GitHub sees your IP address and that it's Starglance, but nothing about you or your game is sent. If you choose the **Beta** channel, the agent also asks `api.github.com/repos/bradqui/starglance/releases` for the list of releases, because that's where betas are. GitHub gets the same from that request and nothing more. You can switch both off with **Check for new versions** in the same place. Your org's hub also says which version is current.
- **To update,** the app downloads that version's `starglance.exe` and its checksum file from this project's GitHub releases. It only does that when you click **Update**, when you go back from a beta, or if you switched on *Update automatically*, which is off by default. GitHub sees the download, like it would from a browser, but nothing about you or your game is sent. The address is fixed in the app, so a hub can say which version is current but not where to get it.

**UEX** (uexcorp.space, a community site where players report prices) is only contacted if you switch on **Public price lists from UEX**, in the Finder under Tools. It's off by default, and only this PC can switch it on. The agent then downloads UEX's public lists of prices, shops, ships, and game versions from `api.uexcorp.uk`, whole, and searches them on your PC. It downloads a list again only while you have a tool that uses it open and your copy is more than 12 hours old (a day for everything but prices). UEX sees your IP address and that it's Starglance, as it would for any program that uses its lists. It never gets what you search for, where you are, or anything about you or your game. A paired device asks your PC, never UEX. Switching the lists off stops the downloads and deletes the lists.

If you never join a fleet, pair a device, or switch on UEX's price lists, the update check is the only thing the agent sends.

### What the page and the window contact

**The Tip link** in the app and on the fleet page only opens the project's Ko-fi page in your browser. Starglance never contacts Ko-fi, and nothing about you goes with the link.

**Ship models** are only loaded if you say yes. The Ship panel asks once, and you can change your answer under Settings → Display → Ship models. The page showing your dashboard then loads each ship's 3D model from FleetYards, a community site. That page can be the app's window, a browser on *Show on other devices*, or your org's fleet page. The requests go to `api.fleetyards.net`, and the files come from `storage.fltyrd.net`. They only name the ship model and, for the guns you've fitted, the gun's model, but FleetYards sees your IP address, like any website would. The agent itself never contacts FleetYards.

Starglance doesn't store any models. Your browser caches the files, and the page keeps a list of which game ship is which FleetYards model for a week. Until you say yes, the page draws its own generic ship and doesn't contact anyone. The live demos on the docs site ask you the same question.

**Discord pictures** are shown for members who connected Discord: yours in the fleet page's top bar, and a member's when you open them. The page loads each picture straight from Discord (`cdn.discordapp.com`), not from the hub. That page can be your org's fleet page, the Fleet view in the app's window, or a browser on *Show on other devices*. The request only names the picture and doesn't say which page asked for it, but Discord sees your IP address, like any website would. A member's picture is never loaded from anywhere else.

**The app's window** is Microsoft Edge WebView2, which is part of Windows. Like Edge, it may contact Microsoft for its own updates and safety checks. Starglance doesn't send it anything about you.

### What it stores on your PC

- **The key that links this PC to your org's hub** is in Windows Credential Manager. If Credential Manager can't be used, it's in a file in the folder below.
- **Its settings** (the hub address, what you share, and your display name), the window's size and position, the page's own storage (your dashboard layouts and theme), caches, and a log file are all in `%LOCALAPPDATA%\Starglance`.
- **What you made** is in the same folder: your layouts in `layouts.json`, your themes in `themes.json`, and your Actions pages in `actions.json`. No hub gets your layouts or themes.
- **Files you share or back up** (`.starglance`) only go where you save them, and Starglance never sends one anywhere. A shared layout or theme has nothing about you, your org, or your PC in it, except the names and text you typed on it and the name you put in *Made by*, if you did. It also has a picture of the layout or theme, drawn with made-up readings, so a bot can show it where you post it. A backup has your layouts, themes, Actions pages, and look settings. It doesn't have your fleets, your paired devices, the game's telemetry passphrase, this PC's key, recordings, or logs. When you restore a backup, the page keeps a copy of what you had before in its own storage, so you can undo it. The copy is deleted when you do, or replaced the next time.
- **Paired devices** are in `other-devices.json` in the same folder, if you use *Show on other devices*. For each one, it keeps a rough name ("Safari on iPad"), its model if its browser says ("Pixel 9"), the name you gave it, when it was paired and last seen, and a hash of its key. The device keeps the key itself in a cookie.
- **The secure name**, if you have one, is in `secure-name\`. `state.json` has the name, the home network address the agent last sent, and the certificate's dates. The key and certificate are next to it. The secret that proves the name is yours is in Windows Credential Manager, or in `secure-name\secret` if Credential Manager can't be used.
- **Updates** use `updates.json`, which has your channel, whether automatic updates are on, the last version installed that way, and when Starglance first saw the newest one. During an update, the old exe stays next to the new one as `starglance.old.exe` until the new one has started.
- **The app itself** copies `starglance.exe` to `%LOCALAPPDATA%\Programs\Starglance` the first time you open it, and runs from there. It adds a Start menu entry and an entry in Windows' installed apps (`HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Uninstall\Starglance`, with its name, version, and folder), and offers to delete the copy you downloaded. **Uninstall**, under Windows' Settings → Apps, removes the app, those entries, the `starglance:` links, and Start with Windows. It keeps `%LOCALAPPDATA%\Starglance`, which has your settings and fleet links.
- **`starglance:` links** let a hub page's **Link this PC** button open the app. Each time it starts, the app registers itself for your user under `HKEY_CURRENT_USER\Software\Classes\starglance`. Uninstall removes that. If you delete the app by hand, the entry stays behind but doesn't do anything, and you can delete it with `reg delete HKCU\Software\Classes\starglance /f`.
- **Start with Windows**, if you switch it on in Settings → Agent or the tray menu, is one value named `Starglance` under `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run`. It starts the app in the tray when you sign in, and switching it off removes it.
- **Capture Cargo** (Mining, when you click it) presses the game's own screenshot key (Print Screen) and opens the screenshot the game saves, in its `screenshots` folder, or, when the game isn't the window in front, your newest one from the last 10 minutes. It reads only its bottom-right corner, where the cargo panel is, on this PC. Nothing of the picture or what was read is kept or sent anywhere. Starglance never takes a picture of your screen itself. It remembers which screenshots Capture Cargo had the game take, in your tool records, and deletes those only when you click Delete them or switch on deleting each once it's read (off by default). Your own screenshots are never moved, changed or deleted.
- **Your tool records** (sessions, such as a mining run: when, how long you were in the game for it, which ships and places; your ships and mining bags, what you entered as being in them, what each session mined, and your rates; your shopping lists, what you got for them, where you said it is, and what you said you paid) are in `tools\tools.db`, readable by your Windows account only, with a copy a day in `tools\backups\` (the last 7 kept). They stay on this PC: they're never in a problem report or the last 30 minutes, and nothing in them goes to a hub. Paired devices can read them while the app runs. A replay keeps nothing.
- **UEX's price lists** are in `public-lists\`, if you switched them on: public prices, shops, and ships from UEX, and nothing about you. Whether they're on is in `public-lists.json`. What you search for isn't kept, logged, or put in a problem report.
- **The last 30 minutes, for problem reports,** are in `recent\`. That's what the game sent, what Starglance made of it, and each Actions button you used, including which action it was, its key or that it went through the game, and whether it was sent. Your aUEC balance is removed, and so is your own name, which the game sends from Star Citizen 5.0 on. What the game's log says a contract paid you stays ("Awarded 12,000 aUEC"). Anything older is deleted, except for the 10 minutes around a moment you mark, which stay for a day. This is on by default, and switching it off under Settings → Agent → Problem reports deletes all of it. It never leaves your PC by itself.
- **Problem reports** are only made when you make one. Each is a file in your Downloads folder with the minutes you picked, the game's Game.log lines for them, and Starglance's own log. Your handle, other players' names, account and session IDs, IP addresses, hub addresses, and fleet names are replaced, and you can read all of its text before it's saved (the telemetry recording is cleaned the same way, but isn't shown). You choose whether to send it to your fleet's admins or attach it to a GitHub issue, which is public. If you pick a hotkey for marking a moment, it's only registered with Windows while Starglance runs.
- **Recordings** are only made if you run the capture tool yourself (`tools/capture.py`, from the source code). They stay in a local folder, with your aUEC amounts and your own name removed.

### Stopping

- To stop sharing something, switch it off in Agent settings.
- To stop sending to a fleet for a while, switch that fleet off in Agent settings. To leave it, use **Leave** or `starglance unlink --hub <fleet>`. Its hub then forgets this PC, and the key is deleted from Credential Manager.
- To switch the game's telemetry off, use Agent settings or `starglance off`.
- To remove the agent, leave your fleets first, so their hubs forget this PC. Then choose **Uninstall** under Windows' **Settings → Apps**, or run `starglance.exe uninstall`. That removes the app, its Start menu entry, its installed-apps entry, *Start with Windows*, and the `starglance:` links. Last, delete the folder `%LOCALAPPDATA%\Starglance`, which Uninstall keeps. If you run a copy with `--no-install`, or one from before 1.2.4, it isn't installed, so just delete `starglance.exe` and that folder.

## The hub (your org's server)

**Whoever runs your org's hub can see everything you share.** That's usually someone in your org. If the sign-in page says **Hosted by**, that host runs the hub for your org, and the page links to their privacy and terms. The hub keeps:

- **Your account.** That's your display name, your role (member, officer, or admin), your org rank if it has ranks, the wings you're in or asked to join, which one you fly with, and your FleetYards username if you enter one.
- **Your Discord details, if you connect it.** That's your Discord ID and avatar, and the tokens Discord gives the hub so it can check your server role again. The tokens are encrypted in the database if whoever runs the hub has given it a key. Discord's permission for this covers your member info in any server you're in, because Discord doesn't offer anything narrower. The hub only ever asks about the org's own server, and it can't list your servers or read messages.
- **Ops** planned in the fleet and your sign-ups, with your slot, the ship you'll bring, Going, Maybe, or Can't, and your note. It also keeps your answers to an op's prep list, including the reason when you can't do something, along with requests to join an op and their notes, invites, and who checked off each objective.
- **After-action reports** of ops you took part in. They have your name, your slot, how long you were in the game during the op, the ships you flew, your kills, ships lost, and downs, and the aUEC you earned if you share aUEC. They're kept until an admin or someone who plans ops deletes them, and deleting your account takes you out of every one.
- **Your linked PCs**, with their names, when they were last seen, and a hash of each PC's key.
- **The browsers signed in as you**, with a rough device name ("Safari on iPhone"), how and when they signed in, and when they were last active.
- **Fleet events**, like seat changes, quantum jumps, contracts, and kills, for 30 days by default.
- **Problem reports** you chose to send to the admins, for 30 days by default. You can delete yours under **Your account**.
- **Your live state**, which is what you're sharing right now. It's only in memory while you're online.

If the org's admins set up **FleetYards** under Admin → Settings, the hub reads the org's public fleet from FleetYards every few hours. That includes its ships, their owners' FleetYards usernames, and FleetYards' ship catalog. Its requests only name the fleet, and nothing about members is sent. Otherwise, the hub only contacts Discord, and only if the org set up Discord sign-in. The hub never loads ship models itself, and admins can switch them off for the fleet page under Admin → Settings → Ship models.

Org members can see the fleet page. The org's admins can also manage members and invites, and they can make API keys for bots, which can read the same fleet information. They can download the hub's whole database under Admin → Settings → Download everything, as a backup or to move the org to another hub. The download leaves out Discord tokens.

**Your account**, on the hub's fleet page, lets you unlink PCs, sign out devices, and delete your account. Deleting your account removes your history from the hub.

## Questions

Open an issue at https://github.com/bradqui/starglance/issues. If it's about your org's data, ask whoever runs your hub.
