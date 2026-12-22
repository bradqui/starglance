# Changelog

What changed in each release of Starglance: the app (`starglance.exe`) and the hub. They share one version number; update the hub along with the app.

Each release's notes on GitHub, and its announcement, come from its section here (see [docs/RELEASING.md](docs/RELEASING.md)).

## 1.6.0 (2026-12-22)

Starglance now reads Star Citizen 5.0's own telemetry, with no switch to turn on. This release has security fixes too, so update soon if you haven't, and update your hub along with the app.

A few things work differently in this version:

- **Fleet members can no longer use Actions on each other's ships.** You can still use Actions on your own ship from the cockpit, your phone, and your fleet's page.
- **The top bar has two lists:** **View** (Cockpit, Compact or Fleet) and **Style** (the layout, and in the Context deck which deck is up). They replace the Cockpit | Fleet switch, the Compact button and the deck buttons down the side, which gives the panels more room.
- **A fleet's page can't use push to talk or VoIP on your PC** unless you also switched **Guarded actions from its page** on for that fleet.

### Star Citizen 5.0

- Starglance shows your hull, shields, master mode, quantum travel and location straight from the game, with no switch to turn on. Actions use the game's own way for apps where it offers one, once you switch on **Game Telemetry Actions** in the game's Options. Until then they use your keys.
- The shield ring around your ship shows its real shields: four sides, a front and a back half, or one ring for a bubble. Each is a bar that shortens and turns amber, then red, as it weakens, with its number beside it. The 3D and the flat view now look the same, and the 3D bars are brighter.
- The quantum drive shows as it spools up and calibrates, and during a jump the speed dial counts down the time left while the route shows the distance.
- Fleet cards count down a quantum jump, with where it ends and the distance left, and show the drive as it spools up and calibrates. The roster and Wingmates show the time left too.
- A quantum route shows the place you're flying to by name instead of "Point of interest", and the planet no longer shows as the star.
- The contract you track is the one shown first and stays on screen, with who gave it and how many of its objectives are done. A contract with a time limit counts down.
- Your CrimeStat shows with your location and on your fleet card.
- Stealth mode shows as STL, and the buttons for your seat's modes (flight, guns, quantum, scanning and the rest) light up for the one you're in.
- The buttons for headlights, doors, ESP, night vision and weapon groups show whether they're on, the Weapons panel shows the group you're using, and your Actions buttons are greyed while a menu is open in the game.
- The buttons for VTOL, changing your ship's configuration, the speed limiter, gravity and wind compensation, stability, command behavior, IFCS core, and staggered fire show whether they're on. Boost turns red when it's about to cut out.
- A new Performance panel for the Grid layout shows your FPS, ping, the server's FPS, and more, if you turn on Game Telemetry Debug Info in the game's options. It stays on your PC and never goes to a fleet.
- Where you are comes from the game's telemetry first, so it keeps working if the game's log changes.
- Fleet members flying the same model of ship no longer show as one crew, and losing your own ship counts again.

### Ops

- While you're on a live op, the cockpit's Wingmates panel becomes the **Op** panel: what the op needs from you right now, your team's current objective, and for leads and commanders their team's or the op's problems. Mark yourself ready, answer a ready check, give the Go or tick off an objective right from it.
- An op's page opens on **Your team**: your own to-do list, your team and its objectives, and a line for every other team. Commanders see **Teams**, with a picker.
- On an op's **Your team** tab, choose **Cards** to see your team as the fleet's cards, with each person's slot, checks, prep and ready under their card. Each device remembers your choice.

### Cockpit

- **Starglance follows the game to PTU and back.** With more than one install of Star Citizen, such as LIVE and PTU, Starglance read only one of them, so starting the game from the other left it waiting. It now reads whichever one the game is running from and moves over by itself within a minute or so of you starting the other.
- **The top bar fits where you are.** The place you're at is never cut off and shows its star system beside it. The jurisdiction is a plain name, and on a narrow window the system and then the jurisdiction make room rather than everything getting cut off.
- **The server is under Live.** Click **Live** in the top bar to see your game's connection and which server you're on.
- **Ship holograms can stay still.** Under **Settings → Display**, **Disable cockpit 3D ship rotation** stops the Ship panel's hologram at the angle you drag it to, and **Disable all 3D ship rotation** does the same for your wingmates' and the fleet's ships. Double-click or double-tap the hologram to put it back.
- The amber weapons light no longer sets off a caution in the top bar, on fleet cards, or in the roster. It only means your guns have less than full power, and on many ships it's on for the whole flight. You can still see it with your ship's other warning lights, and a red one still warns you.
- A deck you keep in the Context deck now holds until you close the window, so it doesn't carry over to your next session.
- Settings now says plainly that Starglance is independent and neither endorsed nor supported by Roberts Space Industries or Cloud Imperium Games.

### Fleet page

- Fleet cards no longer show a red "Shields down" while someone is in NAV, where the game switches shields off by itself.
- When you fly a ship parked in a carrier's hangar and come back to the carrier, you show as aboard the carrier again once you sit in one of its seats, instead of as aboard no ship.
- Sitting in a seat whose role the game is slow to name (the Prospector's) no longer shows you as crew for the first few seconds. Your seat shows once the game says what it is.

### Updates

- **See what's new after you update.** The first time Starglance opens on a new version, it shows what changed in that version. Open it again from **Settings** any time, and find every release on GitHub from there.
- **Betas show what's new too.** After updating to a beta, Starglance shows what changed since the beta before, the same notes as its release page and its announcement.
- **Update** asks GitHub before it installs a version that only your fleet's hub has told Starglance about.
- On Beta, **Update automatically** now says that it installs new versions as soon as they're out.

### Phones and tablets

- The fleet's page a paired device opens with Full control now stays signed in for a day, not 30, and it can't link a PC, show a sign-in code, connect Discord, or make an API key. Do those on your PC. A page a device opened before this update stays signed in until you sign it out under **Your account → Signed-in devices**.
- A device with Full control can switch **Check for new versions** on but not off.

### Security and privacy

- A release is now built from the exact commit that was checked and approved. Before, a branch given the same name as a release tag could have been built in its place. No release was affected.
- A fleet whose **Actions from its page** switch is off no longer gets your list of actions and the keys you bound. It gets them when you switch it on.
- An action that waited behind others isn't sent if you've switched away from the game by its turn.
- **Choose folder** doesn't accept a network path (`\\server\share`). A mapped drive letter works.
- A problem report's cleaner now takes your name out even where only Star Citizen 5.0's telemetry said it.
- Member pictures load from Discord only, and wing colors from a hub can only be the ones Starglance knows.
- The privacy page now says that the game's "Awarded … aUEC" lines stay in a problem report, and that a fleet member's picture is loaded from Discord.

### For hub admins

- **Updating a hub:** `sh deploy/update.sh` updates to the latest release's own image, named by its digest in the release. The guide's nightly example uses it too. `docker compose pull` still works and follows the tag.
- **If you run your own name service,** update it: one visitor could stop certificates for everyone for an hour at a time. `/health` says version 4.
- Integration keys no longer get the reason someone gave for a prep item they can't do (`reason` is always `null` in `/api/v1/ops`).
- When a member deletes their account, their name also leaves the text of past after-action reports.
- One member's PCs share one budget for events, however many are linked.
- The hub says so at start when `HUB_SECRET_KEY` is one character repeated.

## 1.5.0 (2026-12-17)

**Please update soon, because this release has security fixes. Update your hub too.** If you run your own, get the new `docker-compose.yml` with `git pull` first.

Three things work differently after you update:

- **Your fleet's page can't use Actions on your PC until you allow it.** If you use your Actions from your fleet's page, like on a phone away from home, switch on **Actions from its page** for that fleet under **Settings → Agent**.
- **A browser can't open your cockpit by its address the first time.** Choose **Open in browser** in the tray menu once, and that browser stays connected after that.
- **A phone or tablet may lose Full control.** Full control now includes every Action. If a device already had Full control without Actions, Full control is switched off for it when you update, so that no device gets Actions you didn't choose. **Other devices** says which, and you can switch it on again there.

### Prep for ops

- **Planners can list what each person gets ready before an op.** It can be for everyone ("Armor on, helmet sealed"), for a team, or for one slot ("Military-grade quantum drive" for fighter pilots). You answer your own list with **Done**, **Not yet**, or **Can't**.
- If you can't, you say why, and only the commander, the deputy, and your team's lead see the reason. One of them acknowledges it, so you know someone's on it.
- Countermeasures and fuel can check themselves off while the game shows them.
- The op's tab counts who's ready and lists what's left. **Go** asks first if prep isn't finished.
- **The op's tab starts with what needs you.** That, your prep, and the op's activity are now in a column on the left of the teams.

Prep needs both the hub and the app to be updated.

### Stable and Beta

- **You can get new versions early.** Choose a channel under **Settings → Agent → Updates**. Stable is what you have now. Beta gets new versions sooner, so some things may not work yet. You can go back to Stable any time, from the same place or from the tray icon's menu, and your settings stay.
- **An update that doesn't start undoes itself.** Starglance goes back to the version you had and tells you.
- **Automatic updates wait a day.** With **Update automatically** on, Stable installs a release 24 hours after GitHub lists it, and checks with GitHub again right before installing. The **Update** button still installs right away.

### Phones and tablets

- **A paired phone stays paired.** On Android, opening Starglance from its Home Screen icon or a link could bring back the pairing page. Now it goes straight to your ship, and you don't need to pair again for this.
- **Scan the QR code from the app.** The pairing page has a **Scan the QR code** button, so an app on your Home Screen can pair with the camera. You need the secure address for it. On a plain `http://` address, type the code like before.
- **No more second copies of the same phone.** If a device has to pair again, Starglance asks if it's one you paired before. Choose **Same device**, and it keeps the Actions and Full control switches you gave it.
- **You can tell your devices apart.** The list shows the phone's model if its browser says what it is, like Chrome on Pixel 9, and **Rename** gives a device your own name.
- **Full control now includes every Action**, guarded ones too. Switching it on for a device switches **Actions** and **Guarded actions** on with it, and they stay on until you switch Full control off.
- **Copy address** helps you pair a laptop or anything else without a camera.
- **Pause other devices** is in the tray whenever there's something to pause.
- The folded roster doesn't cover the op on a tablet anymore, and a team's people fit on their card.
- A fleet card's pin doesn't cover the player's status (On foot, Seated, Aboard) anymore.

### Actions

- **A held action is let go as soon as the game isn't the window in front.** Before, it stayed down for up to 30 seconds, into whatever window you switched to.
- **If you link a PC to a fleet again as a different member, Actions from its page is switched off for that fleet** until you switch it on again.

### Cockpit

- The radar on the waiting screen doesn't sweep backwards anymore.

### Fleet page

- **Hide not in game** is next to **Hide offline** on the fleet's cards, so you can see only the players who are in the game.
- Labels on small cards don't run into their numbers anymore. If there isn't room for "Oxygen," the card says "O2."
- **A new member whose name is already taken gets a number after it,** and nobody can change their name to someone else's. Names that already match stay as they are.

### Security and privacy

- **Fixed a security problem in how Starglance serves its own page.** It affects 1.4.5 and earlier.
- **Fixed a security problem in the name service**, which gives PCs their secure name for *Show on other devices*. The project's own service is updated for you. If you run your own name service, please update it. Nothing changes in the app.
- **You decide if a fleet's page can use Actions on your PC.** Joining a fleet used to allow it. Now there's a switch for each fleet, with a second one for guarded actions like eject. Both are off until you switch them on at your PC. Your cockpit, paired phones and tablets, your own ship in the Fleet view, and crew work like before.
- **Your cockpit only answers you.** Another Windows account on the same PC can't open it. If you've scripted anything against its address, it needs a key now, and the [security page](https://www.starglance.app/security) explains how.
- **You join fleets at your PC.** A phone or tablet with Full control can't join one or answer a **Link this PC** request anymore.
- **You choose what your PC is called on a hub.** The join dialog shows the name before anything is sent. The hub forgets it when the PC leaves.
- **Report a problem shows all of a long log before you send it.** **Show more** brings the next part. The recording that goes with a report now has every name in it replaced too, and so are your PC's own names. A hub no longer keeps a PC's name on a report after that PC has left the fleet.
- **The join dialog leads with the hub's address,** because that's the part nobody can fake.
- The sign-in and invite pages explain what the hub does with your Discord details.

### For hub admins

- **Restart your hub** under **Admin → Settings** if something on it is stuck.
- **Encrypt your members' Discord tokens** by setting `HUB_SECRET_KEY` to 32 or more random characters. Nobody has to sign in again. Keep a copy of the key somewhere other than your database backups. Hubs we host get one automatically.
- **Run betas** by setting `HUB_VERSION=beta`. Back up your hub first, because it can't go back to an older version without that backup. If someone hosts your hub, you can ask them for Beta under **Admin → Settings**.
- **Admin → Members** shows which version of Starglance each member has.
- A hub doesn't start on a database that a newer version has used, and it tells you what to do instead.
- Updating a hub is about 10 seconds faster.
- **A member who loses the Discord member role is cut off right away,** including a fleet page they had open with no PC connected.
- **A member keeps up to 16 linked PCs.** Linking one more unlinks the one that hasn't been seen for the longest.
- **Each release now says exactly which hub image is its own.** The image is published only once the release is approved, and the release has a file, `hub-image.txt`, with the image's digest. A tag like `latest` can be moved; a digest can't. To pin it, put the line from that file where your compose file names the image.
- **The hub's container has a memory limit** in `docker-compose.yml`, 1 GB unless you set `HUB_MEMORY`. If you copied the compose file, take the new lines; raise the limit for a very large org.
- **The name service limits new certificates.** If you run your own: it now gives out 60 new certificates an hour in all and 3 a day to one address (`NAMES_CERTS_PER_HOUR`, `NAMES_CERTS_PER_ADDRESS_PER_DAY`), so one visitor can't use up what your certificate authority allows for the zone. Renewals aren't affected.

### The website

- The site, the README, and the privacy policy are rewritten in plain language, with new screenshots. The text in the app is easier to read too.
- [Hosted hubs](https://www.starglance.app/hub/hosting) explains where the hubs we host run, what's stored, and who can see it.

## 1.4.5 (2026-12-13)

### Fixes

- **Downed once means once.** Being downed showed twice in the activity list and in an op's report, two minutes apart, and counted twice in the session's Downed total. The game tells you you're incapacitated and then reminds you two minutes later, even if you've already respawned; Starglance counted the reminder as a second downing. Now it counts one. Reports already written keep the extra line.
- **Updating no longer fails to start.** Right after an update, the new version could start before the old one had fully let go, and stop with "Starglance couldn't start: error while attempting to bind on address ('127.0.0.1', 8740)". It now waits until the old one has gone. If you saw this, just start Starglance again.
- **See which action a phone used.** The note on your PC when a phone or tablet uses an action ran the words together ("Chrome on Android usedEngines"), all in the same bold. The action now stands out: its icon, as on your Actions buttons, and its name in the accent color.
- **Contact ATC, not Request landing.** The tower button asks for whatever you need there, takeoff and docking included, so it's now called **Contact ATC**, on your Actions pages too unless you renamed it yourself. Searching for takeoff, dock or tower finds it.

## 1.4.4 (2026-12-11)

A choice of what closing the window does, op reports that list each ship once with its time, and fixes for the fleet page and alerts. **Update your hub with this release:** the fleet page comes with the hub, so its fixes reach your org only when the hub is updated.

### App and hub

- **Choose what closing the window does.** Settings → Agent → Window → **Show Starglance in** (or the tray menu): **Taskbar and tray** as before, where closing the window keeps Starglance running in the tray; **Tray only**, with no taskbar button, where minimizing hides it to the tray too; or **Taskbar only**, with no tray icon, where closing the window quits Starglance. With Taskbar only, Start with Windows starts it minimized (issue #200).
- **Each ship once in an op's report.** The report listed a ship every time someone climbed into it or walked about it, often under two names ("Liberator" and "Anvil Liberator"), so an escort who landed in a carrier and took off again a few times got a long chain of the same two ships. Now each ship shows once, by its full name, in the order it was first flown, with how long the person was in or aboard it, and the first ships are no longer lost from a long list. A quick walk through someone else's ship is left out. Reports already written show each ship once too, without the times.
- **FleetYards.net, front and center.** The real ship models and your org's hangar come from FleetYards.net, the community's ship database, and Starglance now says so: its logo and a link in the Hangar tab, when you're asked about ship models, and in Admin → Settings, where there's also a link to set up your fleet there. The guide has a FleetYards page with everything it adds and how to set it up.
- **Compact's layouts are now Narrow and Narrow minimal.** They were called VR overlay and VR minimal, but Starglance has no tested way to use it in VR yet, so the docs no longer suggest one ([issue #211](https://github.com/bradqui/starglance/issues/211) is about doing it properly). Your saved layouts are unchanged.

### Fixes

- **Overview and Cards open again after Ops or Hangar.** When someone in the fleet had two events of the same kind at the same moment, switching to Overview or Cards changed the tab but left the page showing Ops or Hangar until you went to the cockpit and back. Fixed on the fleet page, in the app's Fleet view and on other devices (issue #204).
- **No more false low-fuel alerts when you shut down.** Shutting your ship down after landing could tell the fleet your fuel had dropped below 25% and below 10% at once. Fuel is now reported empty only when the tank really is.
- **One alert for one big drop.** A hit that takes your hull from 80% to 20% now gives one "below 25%" alert instead of three, and a route plotted once shows once in the activity list.

## 1.4.3 (2026-12-09)

Starglance is getting ready for Star Citizen 5.0, and it no longer goes dark when the game sends no telemetry: it carries on with what the game's log gives, and tells you why. **Update your hub with this release:** the fleet page comes with the hub, so its changes reach you only when the hub is updated.

### App and hub

- **Ready for Star Citizen 5.0's telemetry.** 5.0 switches telemetry on with a different setting and asks every app for a passphrase. Starglance now writes the right setting for your version of the game and finds the passphrase by itself; if it ever can't, it asks you to paste it under **Settings → Agent → Game telemetry**. When your game updates from 4.x, switch telemetry on again there and restart the game. CIG has had telemetry switched off in every 5.0 test build we've tried since late November, so this is built from what those builds define and has not yet met a 5.0 game that serves it. We'll follow up as soon as one does.
- **Starglance keeps working when the game sends no telemetry.** Until now that meant "Waiting for the game" and nothing else. Once you're in the universe, Starglance now shows what the game's log alone gives, marked **Log only**: where you are, your quantum route, contracts, kills and losses, injuries and the session's counts. Your fleet still sees you in game, with **LOG ONLY** on your card. Actions work as usual. The ship's instruments, weapons and vitals need the telemetry and come back with it.
- **It says why it's waiting.** When the game is running with telemetry switched off, Starglance says so and where to switch it on. When telemetry is switched on but the game isn't serving it, it says that too, and that there's nothing to fix on your PC.
- **5.0's new readings and actions are built, and switched off for now.** 5.0 will send hull and shield levels, the master mode, quantum travel and your location directly, and let apps use about 190 actions with no key bound. Starglance has that ready behind one switch (**Star Citizen 5.0's new readings and actions**, under Settings → Agent → Game telemetry, shown when your game is 5.0). It stays off until we've checked it against a real 5.0 game; a later release switches it on for everyone. Until then Starglance reads 5.0 exactly as it reads 4.x.
- **Much less work while it waits for the game.** Starglance used to try the game's telemetry every few seconds for as long as it ran, and read the game's whole log again each time. It now learns from the log as the game writes it, connects the moment the game announces its telemetry, and notices right away when the game closes or crashes. To do that it finds the game's own process once when the game starts; PRIVACY.md says exactly what it looks at.
- **Actions don't rest on a check the game's anti-cheat could block.** Starglance only uses an action while Star Citizen is the window in front. It now has a second way to tell, which asks Windows about windows and program names and opens nothing of the game's. If the first way is ever blocked by a game update, Actions keep working, and nothing is ever sent unless the game is confirmed in front.
- **Your name and the passphrase stay on your PC.** 5.0 puts your in-game name in every piece of telemetry. Starglance removes it from the last 30 minutes it keeps and from problem reports, as it does your aUEC. The telemetry passphrase goes to the game on your own PC and nowhere else: not to a hub, another device, a log or a report.

### Your hub

- **The name service has a version of its own.** If you run the name service for *Show on other devices*, it no longer looks out of date after every release: it has its own version number, which its `/health` address and its start line say, and it needs updating only when that number goes up.

### Fixes

- **Your handle on 5.0.** The 5.0 test builds write a different login line to the game's log, so Starglance didn't learn your in-game name there. Without it a problem report couldn't replace your own name, and your kills weren't told from others'. It now reads both.

## 1.4.2 (2026-12-08)

Plan and run ops from the app, a phone or a tablet, with controls made for a finger on touch screens; a PC with a mouse stays as compact as before. Starglance is also far lighter beside the game: about a third of the graphics card that 1.4.1 took, next to nothing when closed to the tray, and no more freezes from ship models. You can choose your Star Citizen folder if it wasn't found, and there are 20 fixes. **Update your hub with this release:** the fleet page comes with the hub, so its changes reach you only when the hub is updated.

### App and hub

- **Plan and change ops from Starglance.** **+ Plan an op** now opens the planner right in Starglance, as on the fleet page, instead of a second window or tab. That works in the app's window and on a phone or tablet with Full control. From an op's page you can post, change, take command, cancel or delete it there too, by the same rules as on the fleet page. An op's commander can change the plan mid-op (teams, slots and objectives, including ones that tick themselves) without leaving the game. Update the hub with the app for this.
- **Star Citizen in any folder.** If Starglance didn't find your game, choose **Choose folder…** under Settings → Agent → Game telemetry and pick your StarCitizen folder: it reads the game from there right away and remembers it, with no terminal and no restart. It also finds the folder by itself the first time the game is running in front.
- **Ship holograms are much lighter on your PC and its graphics card.** A real ship's model has from a few hundred thousand to three million triangles, far more than a view a few hundred pixels wide can show. Each model is now trimmed to what its view can show: the look is the same, and a ship takes a fraction of the memory and of the drawing, most of all a large one such as a Perseus or an Ironclad. A ship is also made ready in the background, so the page no longer pauses the first time one appears. The Ship panel's ship is drawn 30 times a second instead of 60 (every frame while you drag it), and the ring under it in 5 pieces instead of 81.
- **The page takes far less of your graphics card and processor beside the game.** Each thing that moves (a needle, a level, a glow, the heart trace) is now drawn by itself, where the browser used to draw it again together with everything around it, and everything that moves by itself moves together, 30 times a second: needles, pulsing lamps and chips, turning ships. It looks the same, checked pixel by pixel in every design; needles and pulses are shown 30 times a second where they were shown 60. With four members flying, the fleet page's Cards takes a third of the graphics card it took in 1.4.1 (1.6% of an RTX 4070 Ti that the game is keeping busy, from 4.8%) and a cockpit in a fleet a third (2.6%, from 7.8%), and each takes a third to a half less of the processor.
- **Glass blurs only what there is to blur.** With the Glass design, a panel's frosted blur was worked out again many times a second even with nothing behind the panel but the plain background, where it changes nothing you can see. It is now made only for dialogs over the page (and where a theme draws a pattern behind everything). Panels look the same and Glass costs about a third less of the graphics card.
- **Closed to the tray, the app now costs next to nothing.** With its window closed, the app went on drawing everything as if you were looking, every needle and ship, beside your game. The window now stops drawing when you close it to the tray and stops taking in readings a few seconds later, then catches up the moment you open it again, graphs included. The same goes for the fleet page in a browser tab you aren't looking at, and for a phone or tablet whose screen is off.
- **Loading ship models takes much less memory.** While real ships were being made ready the page briefly took up to 2.5 GB, and held most of it for ten seconds after it was done. Ships are now made ready one at a time and the helpers are closed straight away: a peak of 1.5 GB for half as long, and the ships appear as soon as before.
- **Ops on a phone or tablet.** Running an op from a phone or tablet is easier: on the op's own tab, **Needs you** now comes first (its first few, with **Show more**), above the teams, and the op's activity comes last. Everything you tap in an op is finger-sized: tick an objective by tapping anywhere on its line, and **Send to** sits beside each person's name. On a phone, an op's page shows each slot on a line of its own instead of squeezed columns, the planner gives a slot's role a line of its own, and text fields and lists are as big as the buttons. An op link opened on a phone while the fleet page is already open now shows the op, not the roster.
- **Made for a finger on tablets and phones.** On a tablet, Starglance's buttons, choices, tabs, fields and lists are now a finger's size, as they already were on a phone, and so are the switches beside them (an op's Overview | Readiness, the roster's grouping, 3D | Top), the top bar's buttons and editing the Grid layout. Checkboxes are gone there: an op's objectives tick with a big tick box, Settings → Alerts are lights you tap (red for a warning, amber for a caution), and Hide offline and the Hangar's filters are switches. Cards can be put in your own order on a touch screen with the new **Arrange** (each card gets Earlier and Later). Short tags such as NO PC, ARM or SRV explain themselves when you tap them. On a PC with a mouse everything stays as compact as before.
- **The ready check's answers are easier to read.** In a live op, each person's answer is a **READY** or **WAITING** tag at the bottom right of their box, instead of a little box beside **Send to…** that looked like something to tick.

### Fixes

- **Starglance asks its own questions.** Before removing a member, a device, a report or a key, leaving a fleet or a wing, ending or deleting an op and the like, Starglance used the browser's own pop-up, which in the app's window said "127.0.0.1 says". It now asks right beside the button you used, in the page's own look, and closing a form with changes you haven't saved asks inside the form.
- **Tabs, switches and buttons look alike everywhere.** Overview, Cards, Ops and an op's own tab, Roster | Cards, an op's Overview | Readiness, the roster's and the hangar's *Group by* and the Ship panel's 3D | Top are now drawn one way in every design, as a joined row in the theme's lettering; on a phone the tabs take the width of the screen and are a finger's height. The Command view's buttons, the after-action report's and the ship models question now look like every other button. An op's buttons stay on one line on a phone: what doesn't fit (Ready check, End, Cancel, Delete...) is under **⋯**.
- **Fleet cards fit the screen on 1440p and 4K screens.** With the page's size on Auto (as it comes) on a screen larger than 1080p, Cards made every card too tall: the last rows fell off the bottom and the page scrolled. The cards now share the screen there as they do at 1080p.
- **Cards no longer bog down when there are more players than fit.** Whenever the cards scrolled (a big fleet, a small window, or the fault above), the page spent over a third of a processor core just keeping them laid out, and stuttered. That now takes a quarter of it, the same as when every card fits. With 20 players flying on a 1440p screen, Cards takes a third of the graphics card and of the processor it took in 1.4.1.
- **A phone's Roster does half the work.** On a phone, the fleet's cards were built and kept up to date behind the roster, where they can't be seen.
- **The cockpit takes far less memory in a big fleet.** The Wingmates panel loaded a ship model for everyone in game, also the rows scrolled out of view: about 2 GB while they loaded with 20 flying. It now loads the ships of the rows you can see.
- **No more long freezes when you switch views.** With real ship models on, opening the Fleet view, going back to Cards, closing a player's view or returning to the cockpit could freeze the page for several seconds, every time. Each ship's model is now made ready once and shared by every card and panel that shows it, so a switch takes a fraction of a second.
- **The page no longer grows until it goes blank.** Over a long session the app's window, a browser tab or a tablet's page kept taking more memory, fastest with a player's view open (with the generic ship too), until it slowed down, went white and reloaded. A view now gives back everything it used when it closes, the ring under a ship is drawn once and no longer rebuilt ten times a second, and models nobody is showing are let go when the page holds a lot.
- **The loading bar shows only when a ship is really loading.** It used to come up with *Finding*, *Loading* and *Mounting weapons* every time a view opened, even for a ship already loaded. Now it appears only when loading takes more than a moment, says *Preparing* once the download is done, and counts weapons without "0.0 of 0.0 MB".
- **A gun changing state no longer reloads the ship.** In the Ship panel, a gun powering down or coming ready just changes colour on the hologram.
- **Your own view on the fleet page stopped asking the hub for your Actions over and over.** With your own member open while playing, the page asked dozens of times a second and stayed busy for as long as it was open.
- **The Fuel panel no longer stops after refuelling.** If the hydrogen level jumped up within a second of the last reading, the range estimate hit an error and the panel could stop updating.
- **The app uses less of the PC at some landing areas**, where finding the place's name was repeated for every update from the game.
- **The app gives way to the game, as it was always meant to.** Starglance asks Windows to run it at below-normal priority, so Star Citizen comes first when the processor is busy. Windows had been refusing that request without saying so; it now takes effect.
- **The heart monitor on a fleet card works like a real one.** It used to slide a fixed pattern and start it over with each new heart rate, so it flickered. Now a bright point sweeps across, writing each beat as it comes and wiping the old trace just ahead of it, as on a bedside monitor. A new rate only spaces out the beats still to come, so nothing already drawn moves, and each stretch keeps its colour: amber from 110, red from 140. The trace also keeps its width when the number beside it changes.
- **An op's report says who killed what.** A kill in the report's timeline read just "Rook: Blade". It now reads "Rook destroyed a hostile Blade" or "Rook killed Wingmate", like the lines for a ship lost or someone downed.
- **A contract shared in a group counts once.** When a team shared a contract and each of them completed it, the fleet's Contracts total and an op's report counted it once for every member. They now count it once, and the report's timeline names everyone who completed it on one line. Each player's own count on their card is unchanged. Update both the app and the hub for this.
- **Sign up for an op on your phone.** In the app's view on a phone (Show on other devices), the bottom of a long page, such as an op's **Sign up** button, stayed under the bar along the bottom of the screen. The page now scrolls far enough, and the roster ends above the bar instead of under it.
- **Fleet cards on your phone, one tap away.** On a phone, the fleet's section now has **Roster | Cards** at its top, on the fleet page and in the app's view (Show on other devices), where the cards couldn't be reached at all before. On the fleet page they used to be under More.
- **Back no longer sends a paired phone to the pairing screen.** On a phone or tablet paired with Show on other devices, Back from the cockpit could bring up the pairing code screen. Pairing again added the same device twice, with the first one left behind. The pairing screen now leaves the history once you're paired, and a paired device that reaches it anyway goes straight to the cockpit.

## 1.4.1 (2026-12-04)

Fleet cards lead with small versions of the cockpit's gauges, Starglance has a Discord for help, and paired phones and tablets get Ops back.

### Your hub

- **Update your hub with this release** for the new fleet cards' outside air and injuries by body part. An older hub still shows the new cards, without those two.

### App and hub

- **Help on Discord.** Starglance has a Discord now, for questions, problems and ideas: other players, org admins and the developers are there. Find it under **Settings → Agent → Help**, in **Get help on Discord** in the tray menu, beside the GitHub issue when you report a problem, in **More** on a phone, and on the fleet page's sign-in and setup pages and Fleet settings. Or join at [discord.gg/FYBs8hhnZG](https://discord.gg/FYBs8hhnZG).
- **Fleet cards put the numbers first.** Each card now leads with small versions of the cockpit's own gauges, drawn in the player's design: in a ship, the speed dial beside altitude, climb rate, heading and G, then fuel, shields and hull; with room to spare, the climb and G dials too. On foot, health is the dial (oxygen on an EVA), with a heart monitor beating at their real heart rate, body temperature, the air outside (temperature, breathable or not, radiation) and each injury by body part. The ship's hologram moves to the top corner of a big card and is always the real model, theirs or the one they're aboard; without one, that corner shows their session: kills, deaths, contracts and aUEC earned. **Update the hub** for the air outside and injuries by body part.

### Fixes

- **Ops on your other devices again.** A phone or tablet paired with *Show on other devices* lost Ops in 1.4.0 unless it had Full control: the Ops tab was gone from the Fleet view, and on a phone the Ops section showed the Overview. Every paired device shows Ops again, with upcoming and past ops, each op's page and the live op's tab. Signing up and running an op still need the PC, or a device with Full control.

## 1.4.0 (2026-12-04)

Phones get a layout of their own, a phone or tablet you trust can do nearly everything the PC can, and fleet cards show much more of each player. One top bar for the cockpit and the fleet, and a real starfighter for the generic ship.

### Your hub

- **Update your hub with this release.** The fleet page's phone layout, fuller cards and new top bar come with the hub, and so do the ops fixes below; crew Actions from the app's Fleet view go through it too. Agents from 1.3.0 keep working with it, and this release's agent works with an older hub, just without those.

### Phones

- **A layout made for phones.** On a phone, the cockpit and your fleet's page have a bar of sections along the bottom (down the side with the phone turned): Ship, Actions, Fleet, Ops and More in the cockpit; Roster, Overview, Ops, Hangar and More on the fleet page. Ops and the Hangar can now be reached from a phone, the page never scrolls sideways, dialogs fill the screen, buttons are big enough for a thumb, small text is bigger, and settings put a field under its label instead of squeezing it. Tablets keep the layouts you know.
- **Actions fill a phone held upright**, four buttons across, with the page tabs in reach of your thumb.

### Phones and tablets at home

- **Full control for a device you trust.** Under **Settings → Agent → Other devices**, a phone or tablet paired over the secure address can be given **Full control**: it can then do what the PC's own page does, from joining and switching fleets and choosing what you share to op sign-ups, wings, crew, problem reports and editing your Actions. It can't change the list of devices, install updates or touch the window, and the PC shows a notice for every change it makes. Off for every device until you switch it on.
- **The Hangar on every paired device**, and **Pause other devices** (was *Pause Actions from other devices*) now stops changes from devices as well as their Actions.

### Fleet cards

- **Cards show more when there's room.** The cards share the screen, so with a few players online each is big, and a card shows as much as fits, most important first: flight numbers, warnings, the route, shields, hull and guns, who's aboard, the contract, the ship, countermeasures, systems, and their recent activity. A big fleet keeps small cards and scrolls.
- **Pin and Focus.** Pin up to six players to keep them first; **Focus** shows only them, with more room each.

### A better generic ship

- **The generic ship is a real starfighter now.** When you've said no to FleetYards' models, or FleetYards has no model of a ship, the hologram shows the SF-1 White Ghost (by ARTEL_3D_STUDIO, CC BY 4.0) instead of our old jet-like shape, with its landing gear down when yours is. The Ship panel's drawing (Outline) is that ship seen from above, with its engines, gear and red and green navigation lights in their places.

### The top bar

- **Cockpit | Fleet, in the same place.** Once you're in a fleet, a switch next to the logo takes you between your cockpit and the fleet, and it's in the same spot, looking the same, on both. It replaces the small *Fleet* chip on the right of the cockpit and *Cockpit* on the left of the fleet.
- **Nothing jumps around.** Your flight mode sits by your ship's name, always the same width; a warning takes the place of where you are while it's on, instead of pushing it aside; *Live*, *Replay* and *Connecting* take the same room. Tip, Live and the Settings sliders are in the same places in both views, and every button in the bar is the same height and shape.
- **Settings on the fleet view** are the same sliders button as the cockpit's (was *Theme and layout* in your name's menu).
- **Update shows without a fleet.** The **Update** button now appears when Starglance's own check finds a new release (at start, then every 6 hours), not only when a fleet's hub says so, and it keeps its width as it counts up.
- **Compact keeps your ship in sight**: the switch and buttons shrink to icons, and where you are (or the warning) gets a line of its own.

### Docks

- **The roster and the docked Actions fold the same way.** Each has a **Hide** button at the end of its title bar, and folded it becomes a bar down its edge with its name on it: click anywhere on the bar to open it. The folded roster shows how many are online and a dot if someone has a warning; the folded Actions show a dot while crew have a grant.
- **Actions' tools say what they do.** **Edit** and **Crew** (with how many have a grant) have names; Whole screen, Open in its own window, where to dock and how big, and going back to the ready-made pages are under **⋯ More**.

### Fixes

- **Crew Actions work in the app's Fleet view.** Opening a pilot's Actions as crew from the app's Fleet view said the PC wasn't connected; they go through your fleet's hub now, as they do on the fleet page.
- **Your own Actions come back after looking at someone else's ship.** In the app's Fleet view, and on a phone or tablet, switching to another member and back to yourself left your Actions saying "Only on the PC itself". On a phone or tablet, another pilot's Actions as crew are on your fleet's page, and the phone now says so.
- **The fleet view fits a phone.** A member opened on a narrow screen could fill only part of the width, depending on whether the roster was folded; it fills the screen now. The top bar and a member's header no longer push the page sideways either: long names shorten, and the counts give way first.
- **The window moves again.** Without the title bar, the top bar could stop dragging the window once it filled up with chips; anywhere on the bar that isn't a button or a field drags it now.
- **Long names in Wingmates no longer cover the flight mode.** A name too long for its space takes two lines, then shortens with "…"; hover it for the whole name.
- **The fleet page's roster fits a tablet.** On a narrower screen its rows and grouping buttons could spill past its edge; the grouping buttons now take two lines instead.
- **The Actions editor fits the window.** Opened from the docked Actions in Center stage, the editor could spill outside the app with no way to close it; it now covers the whole window in every layout.
- **Exit seat works from Actions.** The game only lets you out once the key has been held a moment, and Actions tapped it too briefly; it's held for a second now.
- **Objectives that tick themselves keep their rule when you untick your own tick.** Ticking one by hand and unticking it again switched its rule off, so the game never ticked it afterwards. Now only unticking a tick the game made switches the rule off.
- **Plan an op with a kind of ship from the app.** Planning from the app (or the hub's Fleet settings) left out FleetYards, so a slot couldn't ask for a kind of ship, and nothing showed who owns one or which of your ships fit. It works there as it does on the fleet page now.
- **Quantum destinations read as places.** Some showed the game's internal file name, like "hurdyn cluster 003 sand red {15005FA9-…}.socpak". They now read "Hurston Dynamics cluster 3", "HUR-L1 Green Glade Station", "Orison", "Stanton-Pyro Jump Point" and so on, named from the game's own text where it has a name; anything with no readable name says "Point of interest".
- **Ship holograms put their gear down in flight.** The real ship model showed its landing gear only once the ship was on the ground; it shows it as soon as you lower the gear.

## 1.3.0 (2026-12-03)

Actions arrive: Stream Deck-style buttons for the game, on your PC, your phone or tablet, your fleet's page, and for your crew. Phones and tablets at home get a secure HTTPS address, and every settings screen has a calmer new look.

### App

- **Actions: buttons for game actions.** Landing gear, power, engines, doors, lights, push to talk, decoys, shield faces and more, on pages you arrange yourself like a Stream Deck. Starglance sends the key you've bound to each action in the game, so it works with today's game and your own bindings, with nothing to set up. Open them from the **Actions** rail and dock them to any edge of the dashboard (a few columns of buttons at the side, or a strip of rows along the top or bottom), add them as a panel in Grid, show them on the whole screen, or pop them out into a small window that stays on top of the game. Four ready-made pages to start from (General, Flight, Ship combat, On foot); change them, make your own, or bring the ready-made ones back. Buttons show what's on where the game says (power lit, gear down), and each is a button, a toggle switch, a rocker or a guarded switch, drawn in your design's style and lit in your theme's color (or your ship maker's). Buttons that would be costly to hit by mistake ask for a hold: power and engines fill from the bottom while you hold them, and eject and respawn sit under a clear cover you tap to lift, then hold to use. Keys only ever go to Star Citizen while it's the window in front, and Starglance never uses self-destruct, never fires and never steers. See the guide's *Actions* page.
- **Actions on your phone or tablet.** A phone or tablet paired over the secure address can use your Actions too: switch them on for it under **Settings → Agent → Other devices**, with a second switch for guarded actions like eject. Every device starts with them off, the PC shows which action a device just used, and **Pause Actions from other devices** (there and in the tray) stops them all at once. Devices paired over plain HTTP keep watching only; pair them again from the QR code to use Actions.
- **Actions from your fleet's page.** Signed in on your fleet's page, your own dashboard has an **Actions** button while you're in the game: your pages of buttons, used on your PC through the hub, from anywhere. Only you can use them on your ship, and **Pause Actions from other devices** stops them too.
- **Crew.** From the pilot seat, the **Crew** button in your Actions lets fleet members help: give each a role (Co-pilot, Engineer or Captain) and they can use those ship systems on your ship from their fleet page, even without being in the game. Players aboard your ship come first. Crew never get anything personal like eject or exit seat. Grants end when you revoke them or close the game, and leaving your seat asks whether to keep them.
- **A secure address for Show on other devices.** The first time you pair a phone or tablet, Starglance gets your PC a name of its own on your home network, with a real certificate, so the device opens an HTTPS page: it installs as an app on Android and can keep the screen awake, and nobody else on your network can read or change it. Nothing to set up; if your router blocks such names, devices pair over plain HTTP as before. **Settings → Agent → Other devices → Secure connection** shows how it went, and can use your own name service or switch it off. What it sends is in the privacy policy.
- **Settings are easier to read and to find your way around.** The settings drawer has tabs now (Look, Layout, Display, Alerts and Agent) instead of one long scroll, and every setting sits on its own row in a card, its name and a short line about it on the left and its switch or choice on the right. On/off settings are switches. A choice explains only the option you've picked, not all of them at once. Fleet settings on the hub (your account, admin settings) look the same, and Admin → Settings tells you when you have changes to save.
- **Report a problem and joining a fleet look like the new settings pages.** One column of cards: when, how much and what happened, then what's in the report and where it goes, with any problem shown next to the button it's about. Joining a fleet from **Link this PC** shows the fleet, its address, your name and this PC as rows, with a switch for the game's telemetry.
- **Adding an objective during an op** has an **Add** button now, not only Enter, and the objective can tick itself (everyone in a ship, fuel at a level, a contract done, kills and the rest), as in the planner. Before, one added during the op could only be ticked by hand.
- **Activity's history is always there.** On a smaller screen the list of what happened could shrink to nothing under the latest event. Now the newest few always show, and **History** opens everything Activity has, with the time of each and the filters.
- **Fleet cards show the real ship.** With real ship models on, a member's card now shows their ship's real model, in a row of its own instead of behind the gauges, and no ship at all if FleetYards has no model of it (cards no longer show the generic ship). Wingmates finds the real models too.
- **Drag the window by its top bar again.** With Windows' title bar hidden, the top bar stopped moving the window after you'd resized it from an edge; it works again.
- Weapons no longer says the game doesn't report ammo or firing.
- In the Holo design, dialogs on the fleet page are no longer see-through.

### Hub

- **Update your hub with this release** for Actions from the fleet page and crew: the hub passes them to members' PCs, which check each one themselves. Older agents keep working; they just don't offer Actions there.
- **Planning an op is calmer.** The planner is laid out like the new settings pages: the op, command, who sees it and notes as rows, then a card per team with its slots and objectives, and Save and Post always at the bottom. Anything missing is marked right under it (and the planner scrolls to it), and closing it with changes asks first instead of losing them.
- Fixed: planning an op with a slot for **a kind of ship** (combat, a size, cargo) always failed with "Say what kind of ship", however it was filled in: the page didn't send the kind to the hub.
- **Signing up for an op, signing in and joining look like the new settings pages**, with any problem shown right where it is: under the code you typed, beside the sign-up you sent, or on the live op you asked to join, instead of at the bottom of the page.
- **Wings and the admin screens look like the new settings pages**: each member, rank, invite, report and key on a row of its own, choices as switches and buttons instead of tiny checkboxes, and **New members start at** one clear choice under Ranks. A problem shows where it happened, beside the row or button it's about, instead of at the top, and Save for ranks and settings stays at the bottom.
- **The hub image can run a name service** (optional, for people who host hubs). It gives each player's PC a name and a real certificate for its home network, so *Show on other devices* can serve HTTPS with nothing for players to set up. How to run your own: *Your own name service* in the docs.
- **New in the docs:** a **Security** page that goes through every link between the parts (the game, your PC, phones at home, the name service, your hub, downloads) and what protects each, and a **Self-hosting** guide for running a hub and a name service of your own.

## 1.2.4 (2026-12-02)

### App

- **Starglance is code-signed.** From this version, `starglance.exe` and every program file inside it carry a signature, which is what Windows 11's Smart App Control asks for before it lets a program run, so it should no longer block Starglance or its updates on PCs that have it on. Updating to it works as usual. Windows SmartScreen may still warn the first time you run a newly downloaded release, until enough people have run it: choose *More info → Run anyway*. How it's signed and how to check a download: [docs/CODE_SIGNING.md](docs/CODE_SIGNING.md).
- **Starglance installs itself.** The first time you open the download, it copies itself to your Windows user's Programs folder, adds itself to the Start menu and to Windows' installed apps, and offers to delete the copy you downloaded. No more running from Downloads; updates happen in the installed copy. Uninstall it under Settings → Apps (your settings and fleet links are kept). If you already use Starglance, this happens by itself the next time it starts after updating.
- **A better fit in a mid-size window.** In a window around 1280 by 800, Center stage's side columns now keep enough width that Power and Vitals show at full size instead of shrunken, and the fuel tanks lie on their side as long gauges instead of shrinking to small beads.
- **Weapons lists every gun again.** Each gun has its own row with its state, even two of the same gun (one can be off while the other is ready). The ring of dots is gone, and decoys and noise are now bars like Hull's, drawn in your design's style.
- **A clearer Ship panel.** Power, Engines, Flying and Gear are now one row of lamps under the warning lights, so nothing covers the hologram. They all work the same way: lit when that thing is on (gear lights up when it's down, like a cockpit's), dark when it's off, amber while the gear moves. The caption saying which model it is ("Generic ship", "FleetYards model") is gone; it still says when a real model couldn't be shown.
- **Softer Instrument gauges.** The gaps between the lit segments of tanks, bars and rings are thinner and no longer black.
- **If Windows blocks an update, you keep the version you had.** With Windows 11's Smart App Control on, Windows can refuse to start a new version of Starglance (releases before this one weren't code-signed). Starglance now puts your current version back and the top bar's **Update failed** says why, instead of leaving the blocked one to start next time. If an earlier version left you unable to start Starglance after a failed update, see the docs site's *Updating* page (rename `starglance.old.exe` back to `starglance.exe`).
- Updating no longer fails with "The download's signature is broken" when Starglance had been started from a PowerShell 7 window.

## 1.2.3 (2026-12-01)

### App and hub

- **Your fleet's dashboards in your layout.** Opening someone on the fleet page (in the app or on the hub) now shows their dashboard in the layout you picked, Center stage by default, filling the space beside the roster like your own. On the Context deck it switches with what *they're* doing.
- **Fold the roster.** A handle on the roster's edge folds it to a narrow rail for more room; click the rail to bring it back.
- On the hub, Settings now has the Layout choice too.

## 1.2.2 (2026-12-01)

### App

- **The dashboard fits your window, whatever its size.** In every layout (Grid too) the panels fill the window and nothing scrolls: no more scrollbars in Power, Fuel or Activity on a smaller screen. Lists show the newest that fit, the fuel tanks and dials use the height there is, and a panel short of room draws its contents a little smaller. Only on a phone do the panels stack and the page scroll.
- The replay bar (on the live demo and when replaying a recording) no longer covers the bottom row.
- In the Instrument design, power systems that are on light up in their line's colour, as in the other designs.
- The logo keeps its own cyan and amber in every theme (under Starlight it had turned gold).
- The top bar's red or amber alarm border shows in every design again, not only Precision.

### Hub

- The fleet page is drawn in your design throughout: the roster, overview, ops and dialogs now have Holo's brackets, Glass's frosting, Instrument's plates or Bold's blocks, like the dashboard.
- Joining, signing in, linking a PC and the first steps are in the new Starlight look instead of the old blue.

## 1.2.1 (2026-12-01)

### App

- **Ship holograms.** Your ship turns in the Ship panel as a hologram of its real model, with its shields around it and its fitted guns on the hull, lit when they're ready; on the ground it shows the landing pose. Your wingmates' ships show small on the Wingmates panel and the fleet page's cards. The models stream from FleetYards, a community site, only once you say yes (the Ship panel asks); until then, a generic ship of our own. Change it under Settings → Display → Ship models.
- **Three layouts** under Settings → Layout. **Center stage**, the new default, puts big flight instruments in the middle and your ship's systems either side, and fills the screen. **Grid** is the layout you know, arranged your way; if you'd arranged your own, it's still there when you pick Grid. **Context deck** keeps Flight and Ship on top and switches the panels below by itself: Combat when you're hit, Ops when you're on a live op, On foot, or Flight (click one to pin it).

### Hub

- Admins can switch ship models off for the fleet page (Admin → Settings → Ship models): everyone then sees a generic ship.

## 1.2.0 (2026-12-01)

### Designs

- **Five designs for the dashboard**, each in dark and light: **Precision** (crisp and clean, the closest to before), **Holo** (a projected display with glowing segmented dials and a faint tunnel behind it), **Glass** (frosted panels and dials under glass), **Instrument** (a real cockpit panel with fighter-style needles and backlit warning lights) and **Bold** (big numbers and solid colour). Pick one under Settings → Look.
- **Follow the ship** (was Match the ship) now brings each maker's own design as well as its colours: Drake flies in Instrument, Origin in Glass, Esperia in Holo, Mirai in Bold. When you're not in a ship, your own design and theme apply.
- **Starlight**, a new Starglance theme (warm midnight with amber), is the new default. If you were on Deep Space, you'll find yourself on Starlight once; Deep Space is still there under Settings → Look.
- Consolidated Outland's theme is amber now, and Esperia's a reddish orange after its own screens.
- On the fleet page, with Follow the ship on, each member's card and dashboard are drawn in their ship maker's design.
- The speed, climb and G dials are redrawn in every design. HUD effects are now **Effects** under Settings → Display: the glows, Holo's backdrop and Glass's blur (switch them off on an older PC or in a VR overlay).

### Hub

- **Tidier ops.** Requests to join are seen only by those who answer them; asking again doesn't ping the commander again; after **Not now**, the same op can't invite you again for an hour; an op started without a commander makes whoever started it the commander; objectives stay as they were once an op is over. Changes of command are announced to Discord bots.
- **Linking another PC asks you to type its code.** After `starglance link`, the hub's Link a PC page asks for the code your PC shows, instead of opening with it filled in, and says when and from which PC the request came.
- **Sign-in codes are longer** (8 characters, like ABCD-1234), and if lots of wrong codes arrive at once from anywhere, codes pause for a few minutes.
- Self-hosting behind Cloudflare: see `HUB_CLIENT_IP` in `deploy/.env.example` for how the hub tells visitors apart.
- **Sturdier against bad data.** The hub checks and trims what each PC sends, so one member's broken or oversized data can't freeze the fleet page or fill the server: events are kept small and on the hub's clock, broken problem reports count against the day's limit, the fleet's ship list can't be wiped by one PC, and a member can have up to 12 fleet pages open at once.
- **Suspending and removing members sticks.** A suspended member can't sign back in with Discord, and anyone suspended or removed is cut off at once, open pages included. Unlinking a PC or deleting an API key closes what they had open, too.
- When your org's membership follows a Discord role, members can't disconnect Discord to step around it, and a Discord account that stops answering the hub's checks for a day counts as having lost the role.
- Sign-in links only ever lead to pages on your own hub.

### App

- Settings now end with Cloud Imperium's **Made by the Community** badge and its fan-site notice: Starglance is an unofficial fan project. The fleet page's settings show it too.
- Joining a fleet by a plain `http://` address works only for a hub on your own PC or network; anywhere else needs `https://`.
- Problem reports also hide your Windows user name, IPv6 addresses and your hub's name.
- Fleet pages only show web links and pictures from your hub when they're secure (https).
- **Safer links from a hub.** Starglance only opens addresses on your fleet's own hub, never anything else a hub might send, and it no longer follows a hub's redirects.
- **Sharing switches cover everything.** Events now follow your sharing choices exactly: with Ship off, ship events (taking off, landing, warnings, fuel) stay on your PC too, and with Vitals off, so do downed and dead.
- Starglance's local settings can only be changed from its own window or page.

## 1.1.0 (2026-11-30)

Starglance 1.1: the live op. Run one op well from forming up to the report, give every team its objectives, and see all the fleet's running ops at a glance.

### Hub

- **Your op gets its own tab**, named after it ("Cargo night"), from when you sign up: your next op, the live one once it starts, and its report for two hours after it ends. It replaces the Command tab. **Overview** shows each team with who's in it and only what's wrong (not in game, wrong server, wrong ship, no PC linked); **Readiness** shows every check, as the Command view did.
- **Forming, running, done.** Starting an op opens it **forming** while people gather and answer ready checks; **Go** sets it **running**, and **Back to forming** regroups after a wipe. Each change shows in the op's activity and on its report.
- **Team objectives.** Each team can have a list of objectives ("Load 96 SCU at Seraphim", "Jump to Area18"), written into the plan or added during the op by the commander or the team's lead. The team ticks them off as they go, with a short note if they like. The op's tab shows how many are done, and the report counts them.
- **Objectives that tick themselves** when the game says they're done: everyone in game or in a ship, everyone's fuel above a level, everyone out of the armistice zone, a contract completed, or a number of kills. Only things the game reports directly count; arriving somewhere will follow when the game reports locations itself. Untick a wrong one and it stays unticked.
- **Needs you.** The commander gets a list of what's wrong in the op, worst first, with a fix next to each: swap in someone from the reserve for a player who isn't in game or is in the wrong ship, send a reserve to an open slot, or take someone off the op. Team leads see their own team's list.
- **Move people by dragging** them between teams or to the reserve (or with **Send to…** on a phone), and add a team while the op runs with **+ Team**.
- **Reserve.** Signing up without a slot puts you in the op's reserve, and the commander sends reserves where they're needed. Planners can switch the reserve off, so everyone picks a slot.
- **Deputies and taking command.** An op can have a deputy, chosen when it's planned or named later, who can do everything the commander can. Once an op is live, only its commander and deputy run it; admins, and officers who plan ops, can **Take command** at any time, for when the commander has dropped. The commander can also hand command to someone else.
- **Teams, and bringing a wing.** An op's groups are now called **teams** (Cargo, Escort...), to tell them apart from your org's wings. **+ Bring a wing** makes a team from any of your wings, standing or pick-up, with its name, tag, colour and lead; its places are kept for the wing's members until a time you choose, and when the op is posted every member of the wing is invited.
- **Wings get credit.** After-action reports say which wings were brought and how many of their members flew, and each wing shows how many ops it flew in the last 30 days.
- **Live now.** Running ops are listed at the top of the Ops tab with their teams, objectives, problems and the places they still need. **Ask to join** one (a team or anywhere) and its commander or team lead can accept you, or **Open** it to watch.
- **Invite people** who are online but not on the op: commanders and team leads get a list beside the teams. Invited players see **Join** and **Not now**.
- **One live op at a time.** You can sign up for several, but you're on one live op at a time: if two of yours start, the page asks which. Your minutes count only there, and the top bar's alarms are only about that op's people.
- **The fleet page shows ops.** While an op runs, the top bar counts who's **On ops**, the roster groups by op (pick another grouping any time), each wing says how many of its people are on which op, and fleet activity has a filter for each live op.
- Discord bots hear more: phase changes, objectives done (by people or by the game), requests to join, and invites.

### App

- **All of it in the fleet view.** Your op's tab, Go and back to forming, ticking objectives, Needs you's fixes, moving people, + Team, Live now, asking to join, answering requests and inviting all work from Starglance while you play. Taking command stays on the hub's page. Your fleet's hub needs to be on 1.1 too.

## 1.0.0 (2026-11-29)

Starglance 1.0: run the op on the night, get a report when it's over, and give your org its own ranks.

### Hub

- **The Command view.** While an op is live, or starting within the hour, a **Command** tab shows everyone in it, wing by wing, with five checks each: in game, on the op's server, in the right ship, at the meeting point, and fuel. A check someone doesn't share shows dashed, never as a failure. A line at the top says who isn't on the op's server yet and why, and alarms and the op's activity sit beside it.
- **Ready checks.** The commander, a wing's lead or a planner calls one; everyone answers **I'm ready** and the count goes up. Discord bots hear about it too.
- **After-action reports.** When an op ends, the hub writes its report: how many flew, contracts done, aUEC earned (only from those who share it), quantum trips, kills, ships lost, and a row for each person with their ships and minutes flown, plus a timeline. **Copy for Discord** gives it ready to paste. Reports are kept until an admin, or whoever plans ops, deletes them; older ops and their reports are under **Older ops** on the Ops tab.
- **Org ranks.** Admins set your org's own ranks under **Admin → Ranks** (or start from a sample): a name, a short form like LT, and the level it gives (member, officer or admin). Give someone a rank on the Members tab and their level follows, so a promotion is one choice. New members can start at a rank. Ranks show beside names, and the roster can be grouped by rank.
- Bots get the ranks, ready checks and report totals through the integration API.

### App

- **Run the op from the game.** The Command view is in the fleet view too. As commander you can call a ready check, start and end the op, and move people, without opening a browser. Everyone can answer **I'm ready** from it.
- A small **Tip** link in the header, if you'd like to support Starglance on Ko-fi. It's only a link: nothing is loaded from Ko-fi.

## 0.12.1 (2026-11-29)

More ways to look at the fleet's hangar.

- The **Hangar** tab (with FleetYards on) groups the fleet's ships by **type**, **owner**, **maker** or **size**, or as one A–Z list. By owner you see each person's ships; FleetYards users who aren't linked to a member come last, so you can spot who still needs to enter their FleetYards username.
- Sort by name, most owned, size or cargo, and narrow it to a type, a size, fleet members only, or what's being flown right now. The page remembers your choices.

## 0.12.0 (2026-11-29)

Ops: plan your org's nights, sign up with the ship you'll bring, and run them.

### Hub

- **Ops**, on a new **Ops** tab. An op has a time (everyone sees it in their own), a meeting point, notes, a commander, and wings with **slots**: a role, the ship it asks for, how many. Crew slots hang under a ship, like turret gunners on a hauler.
- **Sign up** for a slot with the ship you'll bring (search every ship in the game), **Going**, **Maybe** or **Can't**, and a note. A full slot puts you on its waitlist, and you move up by yourself when a place opens.
- **Planning** is for admins, and officers unless an admin switches that off. Show an op to the whole fleet, or to some standing wings first. Save a draft, or copy an earlier op.
- **On the night** the commander starts and ends the op; if nobody ends it, it ends by itself 2 hours after its planned length. The commander can move people between slots, and a wing's lead within their wing.
- **FleetYards**, if your org keeps its fleet there (public): an admin enters its name under Admin → Settings. You get a **Hangar** tab with who owns what, slots that ask for a kind of ship ("small combat", "96 SCU or more") with how many members own one, and your own ships to pick from when signing up. Enter your FleetYards username under Your account if it isn't the same as your name.
- **Discord bots** can follow ops: the hub announces when one is posted, 30 minutes before it starts (with any places still open), and when it starts, ends or is called off.

### App

- **Sign up for ops in the fleet view**: the Ops tab works there too. Planning an op opens Fleet settings.
- Starglance tells your fleet's hub the game's list of ships (from your game's own files), so ops can offer every ship.

## 0.11.1 (2026-11-29)

Wings and fleet settings from inside Starglance.

### App

- **Join, leave and fly with wings without leaving the app.** In the fleet view, **your name → Wings**. Asking to join a standing wing still waits for its lead; a pick-up wing lets you straight in.
- **Fleet settings** in the fleet view's menu opens your fleet's settings in a window of their own, already signed in: your account and the wings, and for admins, everything under **Admin** (members, invites, reports, integrations, settings). Admins get an **Admin** entry in the menu too.
- A wing's **Voice channel** button opens in your browser, where Discord is.

### Hub

- A plain **Fleet settings** page, the one Starglance opens: your account, the wings and the admin screens, without the fleet board.
- Update the hub along with the app: wings from the app and Fleet settings need the hub on 0.11.1.

## 0.11.0 (2026-11-29)

Wings: your org's squadrons on the fleet page, and officers to help run them.

### Hub

- **Wings** are your org's squadrons: a name, a short tag in its own colour, a lead, a line about it and a link to its Discord voice channel. Find them under **your name → Wings**. Ask to join one and its lead lets you in; in more than one, pick which you fly with.
- **Pick-up wings** are for one night: start one, anyone can join without asking, and it closes when everyone leaves or has been offline 2 hours. Admins choose who can start them (everyone, unless they change it).
- **Your wing first.** The roster groups by wing, with offline wingmates dimmed under their wing. Everyone else's wing shows as a coloured tag by their name. Your wing's alarms come first in the top bar, **Cards** can show just one wing, and the Overview lists the wings with how many are online.
- **Officers**, a role between member and admin. Make someone an officer under Admin → Members, or send an officer invite. Admins choose what officers can do (start and close wings; add and remove people in any wing); officers never manage members, invites, keys or settings.
- Bots see the wings, and which wing each member flies with.

### App

- The **Wingmates** panel puts your wing first, with everyone's wing tag.
- *Show on other devices* on Android: the guide explains why it adds a shortcut rather than an app, and how to install it anyway with a Chrome setting.

## 0.10.9 (2026-11-28)

The fleet page and *Show on other devices* on a phone's Home Screen, like an app.

- **Add it to your Home Screen** and it opens full screen with the Starglance icon: on iPhone and iPad, **Share → Add to Home Screen**; on Android, **Install app** in Chrome's menu. Android installs only https pages, so on *Show on other devices* (a plain `http://` address) it adds a shortcut instead, which opens in Chrome.
- On a phone, the page keeps clear of the notch and the home bar, its status bar follows your colour theme, text fields no longer zoom in on iPhone, and small buttons are easier to tap.

## 0.10.8 (2026-11-27)

Joining a fleet now starts in your browser, with nothing to copy or paste.

### Hub

- **Sign in, then set up Starglance from the page.** Open your org's link (an invite, or the hub's address if your org lets its Discord members join), join with Discord or a name, and the page walks you through it: **Download**, **Open it**, **Link this PC**. It tells you when your PC is linked. **Skip for now** if you only want to watch.
- With **Holders of the member role can join without an invite** on, the sign-in page leads with **Sign in with Discord**: post the hub's address in your Discord and that's all anyone needs.
- Another PC later: open the hub's `/setup` page on it.

### App

- **Link this PC** on your fleet's page opens Starglance, which asks you to confirm (the fleet, its address, your name) and can switch on the game's telemetry in the same click. Starglance registers itself for these links when it starts.
- Settings → Agent → Fleet explains this instead of asking for a link; you can still enter the hub's address (or an invite) there.
- Settings → Agent no longer gets stuck on "Loading…" when two installs share a channel (Star Citizen on two drives).

## 0.10.7 (2026-11-26)

- **A new logo**: the Starglance wings, a star in a diamond between two sets of wings. You'll see it in the system tray, on `starglance.exe`, in the cockpit and fleet pages, and on the hub. It follows your colour theme in the app.

## 0.10.6 (2026-11-26)

### Hub

- **Admins set up Discord sign-in themselves**, under Admin → Settings → Discord: your org's own Discord application, server and member role, with the redirect to add and a short guide. Nobody needs to edit the hub's settings file any more, so this works for hubs someone else runs for you. The client secret is checked with Discord when you save, and never shown again. `DISCORD_*` settings in `.env` still work, as defaults.
- **Download everything** leaves out Discord credentials: the org's client secret and members' Discord sign-in tokens.

## 0.10.5 (2026-11-26)

### Hub

- **Download everything** (Admin → Settings): the hub's whole database as one file, as a backup or to move your org to another hub.
- **Hubs run for an org by someone else**: the sign-in and join pages say who hosts the hub, and the org's admins can ask the host to close the org.

## 0.10.4 (2026-11-25)

### Hub

- Busy fleets: the hub works out each roster change once for every open fleet page, instead of once per page.
- `tools/loadtest.py` estimates whether your server can handle your org.

## 0.10.3 (2026-11-25)

- A **Wallet** tile.
- The G gauge no longer loops round on big jumps.

## 0.10.2 (2026-11-25)

- Contracts keep every objective, each with its own state, instead of only the last one.
- **aUEC earned** counts from your balance, so hauling payouts are no longer missed.

## 0.10.1 (2026-11-25)

- The dashboard and fleet pages fill 1440p and 4K screens, and are tidier when narrow.

## 0.10.0 (2026-11-25)

- New instruments and the **Deep Space** house theme, with instrument styles per ship maker and a full-height altitude tape.
- Flight shows climb rate and G at the speed dial's scale.
- Flight and Ship side by side, with their history under the gauges.
- Fleet cards get gauges, and you can follow a member's flight.

## 0.9.0 (2026-11-25)

- **Where you are**: the landing area and the planet or moon you're at, named from the game's own files.

## 0.8.0 (2026-11-25)

- Mark a moment from a tablet or phone.
- Fleet cards show each member's last arrival.
- A new Hull & shields ring.
- Releases are unsigned for now, and each `starglance.exe` comes with a build attestation you can check.

## 0.7.0 (2026-11-24)

- **Problem reports**: mark a moment while you play, then send it to your fleet's admins or as a GitHub issue.

## 0.6.4 (2026-11-24)

- **Check now** for updates.

## 0.6.3 (2026-11-24)

- A quantum trip counts as one jump, however many legs it has.

## 0.6.2 (2026-11-24)

- A fleet feed, keep-awake, a regular update check, and resizing without a title bar.

## 0.6.1 (2026-11-24)

- "Connection lost" no longer flickers for fleet members who aren't in game.

## 0.6.0 (2026-11-24)

- **Self-update**: one click on Update (or automatically) replaces the app in place.

## 0.5.0 (2026-11-24)

- **Header alerts**: choose which warning lights show in your top bar and the fleet header.
- **Show on other devices**: the cockpit view on your home network, view only.
- Hub: runs as its own user in Docker, with per-visitor rate limits.

## 0.4.0 (2026-11-24)

- **Several fleets at once.**
- Fleet cards stay put: A to Z, or your own order.
- No title bar by default.

## 0.3.0 (2026-11-24)

- `starglance.exe` is a Windows app: its own window, and an icon in the system tray.
- Optional: no title bar, always on top, and Start with Windows (in Settings).

## 0.2.0 (2026-11-24)

- The first release: the cockpit view of your own ship from the game's telemetry, and fleets, where your org sees each other through its own hub.
