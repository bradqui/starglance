---
description: "Show your Star Citizen cockpit on a second monitor, a tablet or a phone with Starglance: always on top, a compact column, and devices paired on your home network."
---

# Second screens, tablets and phones

The cockpit view isn't tied to Starglance's window. Put it wherever it helps.

## A second monitor

Drag Starglance's window there. **Always on top** (tray menu, or **Settings → Agent → Window**) keeps it over the game, and **Hide the title bar** gives it the whole window. Or open `http://127.0.0.1:8740` in a browser on that screen.

**Compact** (top bar, or `http://127.0.0.1:8740/?compact=1` in a browser you've opened from the tray's **Open in browser** once) is a narrow single column for a thin window beside the game or a small side screen, with its own layouts (**Narrow**, **Narrow minimal**) that you can change like any other ([Customizing](/guide/customize)).

<img src="/shots/cockpit-compact.jpg" alt="The compact layout" style="max-width: 360px">

## A tablet or another PC at home

Starglance can show the cockpit view, and your fleet, to devices on your home network. They see your fleet and its ops, but can't sign up for an op or change the PC's settings unless you give one [Full control](#full-control). They can **mark a moment** for a [problem report](/guide/problem-reports), with the flag in the top bar, or under **More** on a phone (you finish the report on the PC), and, once you switch them on for a device, use your [Actions](#actions-on-a-phone-or-tablet).

1. **Settings → Agent → Other devices**: switch on **Show on other devices**.
2. Choose **Pair a device**.
3. On the tablet, scan the QR code. On a device without a camera (a laptop, another PC), open the address shown under **On the device, open** and type the six-digit code: **Copy address** copies it, to paste into a message to yourself or type across. Bookmark it there afterwards.

**A secure address.** The first time you pair a device, Starglance gets your PC a name of its own on your home network, like `https://k3x9q2m7a1bc.home.starglance.net:8742`, with a real certificate, from the project's name service. The QR code then opens that HTTPS address: it installs as an app on Android, keeps the screen awake, and nobody on your network can read or change what it shows. It takes a few seconds; until then, and if it doesn't work, devices pair over plain `http://` as before. **Secure connection** under Other devices shows how it went, and can point at your own name service or switch it off (what it sends: [Privacy](/privacy)). Devices paired before keep their plain address until you pair them again.

::: details "Your router won't look up this PC's name"
Some routers and DNS filters refuse names that point at addresses on your own network (DNS rebinding protection): they drop the answer, or swap in their own address. Starglance notices, says so under **Secure connection**, and devices pair over the plain address.

To fix it, let `home.starglance.net` (and the names under it) point at your network. Where that is depends on what answers DNS for your network; if there are two (a filter in front of the router's own resolver), both need it:

- **pfSense** (DNS Resolver): **Services → DNS Resolver → Custom options**, add
  ```
  server:
  private-domain: "home.starglance.net"
  ```
- **OPNsense** (Unbound): **Services → Unbound DNS → Advanced → Private Domains**, add `home.starglance.net`.
- **OpenWrt**: **Network → DHCP and DNS → Filter → Domain whitelist**, add `home.starglance.net`.
- **FRITZ!Box**: **Home Network → Network → Network Settings → DNS Rebind Protection**, add `home.starglance.net` to the host name exceptions.
- **DNS filters**: add `home.starglance.net` to the filter's allowlist or rebind exceptions (adam:ONE: [DNS rebinding prevention](https://support.adamnet.works/t/dns-rebinding-attack-prevention-on-adam-one/580)).

To check, run `nslookup <your PC's name>` (the name **Secure connection** shows) on the PC: it should answer with the PC's own address. Then pair a device again (**Pair a device**): Starglance checks again and the QR code opens the secure address.

Or, without touching the router, turn on private DNS on the phone (Android: **Private DNS** in the network settings), unless your network blocks it.
:::

::: details Using your org's own name service
If your org runs its own name service, set **Secure connection** to **My own name service…** and type the address they give you (it starts with `https://`). Starglance asks the service it used before to forget your PC, deletes the old name, key and certificate, and gets a new name from your org's the next time you pair a device. Devices paired over the old secure address pair again. If your router needs an exception (above), use your org's zone in place of `home.starglance.net`.

Setting **Secure connection** to **Off** works the same way, without a new name: devices then pair over plain `http://` and can only watch. Running a name service: [Running your own name service](/hub/name-service). How it's secured: [Security](/security#phones-and-tablets-at-home).
:::

The page can go on the tablet's Home Screen too (**Share → Add to Home Screen** on iPad), to open full screen. On Android, Chrome installs it as an app from the secure address; from a plain `http://` address, **Add to Home screen** makes a shortcut that opens in Chrome instead. On Android it stays paired. On an iPhone or iPad the Home Screen app keeps its data apart from Safari's, so it asks to be paired once of its own: on the PC choose **Pair a device**, then tap **Scan the QR code** in the app, or type the code. (The scan button is there on the secure address; on a plain `http://` one browsers don't give pages the camera, so type the code.)

**Pairing again.** A device stays paired until you remove it, but clearing its browser's data, a new address for your PC or moving to the secure address means pairing it once more. Other devices then asks **Is this a device you paired before?** Choose **Same device** and it takes its old entry's place, with the Actions and Full control switches you gave it (only over the secure address), or **Keep both** if they're two devices.

::::: details Installing the plain address as an app on Android anyway (Chrome)
Chrome on Android has a setting that treats one plain `http://` address as if it were secure, which lets it install the page:

1. In Chrome, open `chrome://flags/#unsafely-treat-insecure-origin-as-secure` (**Insecure origins treated as secure**).
2. Type your PC's address exactly as Starglance shows it, like `http://192.168.1.20:8741`, set the flag to **Enabled**, and tap **Relaunch**.
3. Open that address, pair if you haven't, then **⋮ → Add to Home screen → Install**.

::: warning
This weakens a protection Chrome gives you: pages from an address on this list get abilities meant only for secure pages, though their traffic is still unencrypted. **Add only your own PC's address**, nothing else, and remove it if you stop using *Show on other devices*. If your PC's address changes (your router may hand out a new one), update the entry; reserving the address for your PC in your router's settings avoids that.
:::
:::::

Windows asks once whether Starglance may use your network: allow it on **private networks**.

- It's off until you switch it on, and only paired devices get in.
- You can remove a paired device at any time in the same place, or **Rename** it, so you know which is which.
- With a secure address it's HTTPS. Without one it's plain HTTP, so use it on your home network, not on public Wi-Fi.

### On a phone

On a phone the cockpit has a bar of sections along the bottom, or down the left edge with the phone on its side: **Ship** (your panels, one under another), **Actions** (your buttons, filling the screen), **Fleet** and **Ops** (when you're in a fleet) and **More** (settings, the Hangar, marking a moment). Dialogs and the Actions editor fill the screen. A tablet gets the same layouts as the PC.

### Actions on a phone or tablet

A device paired over the secure address can use your [Actions](/guide/actions): the same pages of buttons as the PC, pressed into the game on the PC.

1. Pair the device from the QR code, so it uses the HTTPS address.
2. Under **Settings → Agent → Other devices**, switch on **Actions** for that device. Every device starts with them off.
3. **Guarded actions** (eject, emergency exit, respawn, door locks: what can't be undone) have a second switch of their own.

The buttons work as they do on the PC: Star Citizen must be the window in front on the PC, the device uses your pages (edit them on the PC), and nothing on the never list (self-destruct, guns, steering) can be used from anywhere. When a device uses an action, the PC shows which one for a few seconds.

**Pause other devices**, under Other devices and in the tray menu, stops every device at once; they keep watching. Switching a device's Actions off, or removing it, cuts it off straight away.

A device paired over plain `http://` can only watch. Pair it again from the QR code to use Actions.

### Full control

Switch on **Full control** for a device (under **Other devices**, beside its Actions) and it can do what the PC's own page does: choose what you share with each fleet, switch a fleet off or leave it, the game's telemetry switch, wings and op sign-ups, give crew Actions and use Actions as crew, Fleet settings, problem reports, update checks and your pages of Actions. It still can't change **Other devices** (so it can't give itself or another device more), install an update, or change the app's window. Joining a fleet, linking this PC to one and a fleet's **Actions from its page** switches are done at the PC too.

The PC shows a notice for each change a device makes ("Kitchen tablet changed what you share"), and **Pause other devices** stops them all. Only for a device paired over the secure address, and only one that's yours: anyone holding it unlocked can do what you can at the PC.

## Your phone, anywhere

For a phone, use your fleet's hub instead: it's https and works from anywhere. On the hub's fleet page, open **Your account → Sign in on another device**. It shows a short code; on the phone, open the hub's address, choose **I have a code** and type it. The code works once, for 10 minutes. See [The fleet page](/fleet/fleet-page#on-a-phone).

::: tip Keep the screen awake
**Settings → Dashboard → Keep the screen awake** stops a phone or tablet beside the game from going to sleep while the page is open. It needs an https page (the secure address, or your hub's) and, on iPhone and iPad, iOS 18.4 or later with the page added to the Home Screen.
:::
