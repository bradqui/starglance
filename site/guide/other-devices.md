---
description: "How to show your Star Citizen cockpit on a second monitor, a tablet, or a phone with Starglance, and how to pair devices on your home network."
---

# Second screens, tablets, and phones

You don't have to keep the cockpit view in Starglance's own window. You can put it on whatever screen works for you.

## A second monitor

Drag Starglance's window over to your second monitor. **Always on top** keeps it above the game, and **Hide the title bar** gives it the whole window. Both are in the tray menu and under **Settings → Agent → Window**. You can also open `http://127.0.0.1:8740` in a browser on that screen, once you've opened it there with **Open in browser** in the tray menu.

You can have your cockpit on one monitor and your fleet or your [Tools](/guide/tools/) on the other. Open the **View** list in the top bar, click the arrow at the end of the **Fleet** or **Tools** row, and drag the new window where you want it. Starglance remembers the place, and if you leave that window open when you quit, it opens again next time.

For a thin window beside the game or a small side screen, just make Starglance's window narrow. The panels go into a single column by themselves, and you scroll to see the rest. If you only want a few things there, pick **Grid** or [make a layout of your own](/guide/layouts) with just those.

<img src="/shots/cockpit-thin.jpg" alt="Starglance in a thin window, with the panels in one column" style="max-width: 360px">

## A touch screen beside the game

If your second monitor is a touch screen, you can fly with your hands on the stick and tap your [Actions](/guide/actions) on the screen. Switch on **Keep the game in front** under **Settings → Agent → Window** (it's in the tray menu too). Normally Windows brings whatever you touch to the front and the game loses the keyboard, so your Actions have nowhere to go. With this on, the game stays in front while you click or tap in Starglance.

Starglance does need the keyboard when you type something, like the name of a layout. It takes it when you tap a text box and gives it back to the game when you leave the box.

It works best with Starglance on its own monitor. If the window is partly behind another one, tapping it won't bring it forward, so use the taskbar or the tray icon for that.

The buttons get bigger the first time you touch the screen. If you'd rather have them one way all the time, pick **Touch** or **Mouse** under **Settings → Display → Buttons for**.

## A tablet or another PC at home

Starglance can show the cockpit view and your fleet on other devices on your home network. Those devices can watch, and they can **mark a moment** for a [problem report](/guide/problem-reports), but they can't use your [Actions](#actions-on-a-phone-or-tablet), sign up for an op, or change any of the PC's settings unless you let them.

1. Go to **Settings → Agent → Other devices** and switch on **Show on other devices**.
2. Choose **Pair a device**.
3. Scan the QR code with the tablet or phone. If you're using a laptop or anything else without a camera, open the address shown under **On the device, open** and type the six-digit code. **Copy address** copies it, so you can send it to yourself.

Windows will ask once whether Starglance can use your network, and you should allow it on **private networks**.

This is off until you switch it on, and only devices you've paired can get in. You can **Rename** a device so you know which one it is, or remove it whenever you like.

**A secure address.** The first time you pair a device, the project's name service gives your PC a name of its own on your home network, like `https://k3x9q2m7a1bc.home.starglance.net:8742`, with a real certificate. It takes a few seconds, and after that the QR code opens that address. Because it's HTTPS, the page can install as an app on Android and keep the screen awake, and nobody on your network can read or change what it shows.

If that doesn't work, devices pair over a plain `http://` address instead, which is fine at home but not on public Wi-Fi. **Secure connection**, under Other devices, tells you how it went. You can also switch it off there or use your own name service. [Privacy](/privacy) covers what it sends. A device you paired over the plain address stays on it until you pair it again.

::: details "Your router won't look up this PC's name"
Some routers and DNS filters refuse names that point to addresses on your own network, which is called DNS rebinding protection. They drop the answer or replace it with their own address. Starglance notices and tells you under **Secure connection**, and devices pair over the plain address.

To fix it, allow `home.starglance.net` and the names under it to point to your network. Where you do that depends on what answers DNS for you. If you have two things doing it, like a filter in front of your router, change it in both:

- **pfSense** (DNS Resolver): Go to **Services → DNS Resolver → Custom options** and add
  ```
  server:
  private-domain: "home.starglance.net"
  ```
- **OPNsense** (Unbound): Go to **Services → Unbound DNS → Advanced → Private Domains** and add `home.starglance.net`.
- **OpenWrt**: Go to **Network → DHCP and DNS → Filter → Domain whitelist** and add `home.starglance.net`.
- **FRITZ!Box**: Go to **Home Network → Network → Network Settings → DNS Rebind Protection** and add `home.starglance.net` to the host name exceptions.
- **DNS filters**: Add `home.starglance.net` to the filter's allowlist or rebind exceptions (for adam:ONE, see [DNS rebinding prevention](https://support.adamnet.works/t/dns-rebinding-attack-prevention-on-adam-one/580)).

To check it, run `nslookup <your PC's name>` on the PC, using the name **Secure connection** shows. It should answer with the PC's own address. Then choose **Pair a device** again, and the QR code will open the secure address.

If you'd rather not touch the router, you can turn on private DNS on the phone instead, unless your network blocks it. On Android, it's called **Private DNS** in the network settings.
:::

::: details Using your org's own name service
If your org runs its own name service, set **Secure connection** to **My own name service…** and type the address they give you, which starts with `https://`. Starglance asks the old service to forget your PC, deletes the old name, key, and certificate, and gets a new name the next time you pair a device. Devices that used the old secure address need to be paired again. If your router needs an exception, use your org's zone instead of `home.starglance.net`.

You can also set **Secure connection** to **Off**. Starglance asks the service to forget your PC, and devices that used the secure address need to be paired again. They'll pair over plain `http://` after that, so they can only watch. If you'd like to run a name service yourself, see [Running your own name service](/hub/name-service), and for how it's secured, see [Security](/security#phones-and-tablets-at-home).
:::

**Adding it to the Home Screen.** On an iPad or iPhone, use **Share → Add to Home Screen**, and it opens full screen. On Android, Chrome installs it as an app from the secure address. From a plain `http://` address, **Add to Home screen** only makes a shortcut that opens in Chrome.

An Android device stays paired when you do this. An iPhone or iPad keeps the Home Screen app's data apart from Safari's, so you'll need to pair the app once too. Choose **Pair a device** on the PC, and then tap **Scan the QR code** in the app or type the code. Browsers don't allow the camera on a plain `http://` page, so you'll have to type it there.

**Pairing again.** A device stays paired until you remove it, but you'll need to pair it again if you clear its browser's data, if your PC gets a new address, or if you move to the secure address. When that happens, Other devices asks **Is this a device you paired before?** Choose **Same device** and it takes over its old place in the list. If you're on the secure address, it also keeps the Actions and Full control switches you gave it. Choose **Keep both** if they really are two devices.

::::: details Installing the plain address as an app on Android anyway (Chrome)
Chrome on Android has a setting that treats one plain `http://` address as if it were secure, which lets you install the page:

1. In Chrome, open `chrome://flags/#unsafely-treat-insecure-origin-as-secure` (**Insecure origins treated as secure**).
2. Type your PC's address exactly the way Starglance shows it, like `http://192.168.1.20:8741`, set the flag to **Enabled**, and tap **Relaunch**.
3. Open that address, pair the device if you haven't, and choose **⋮ → Add to Home screen → Install**.

::: warning
This weakens a protection Chrome gives you. Pages from an address on this list get abilities meant only for secure pages, even though their traffic still isn't encrypted. **Only add your own PC's address**, and remove it if you stop using *Show on other devices*. Your router may give your PC a new address at some point, and then you'd need to update the entry. Reserving the address for your PC in your router's settings avoids that.
:::
:::::

### On a phone

On a phone, the cockpit has a bar along the bottom, or down the left side when you turn the phone sideways. **Ship** has your panels, **Actions** has your buttons, **Tools** has your [tools](/guide/tools/), **Fleet** shows up when you're in a fleet, and **More** has the settings, the Hangar, and the flag for marking a moment. In **Fleet**, the button at the top says what you're looking at: tap it, or tap **Fleet** again, to pick the roster, everyone's cards, or the fleet's ops. Your fleet's own page works the same way under **Roster**, and keeps **Ops** in its bar. A tablet gets the same layouts as the PC. If you'd rather have something different on it, you can [make a layout](/guide/layouts) just for your phone or tablet.

### Actions on a phone or tablet

A device you paired over the secure address can use your [Actions](/guide/actions). It shows the same pages of buttons as the PC, and the keys are pressed in the game on the PC.

1. Pair the device with the QR code, so it uses the HTTPS address.
2. Under **Settings → Agent → Other devices**, switch on **Actions** for that device. It's off for every device until you do.
3. If you also want eject, emergency exit, respawn, and the door locks, switch on **Guarded actions**. They have their own switch because you can't undo them.

The buttons work the same way they do on the PC. Star Citizen has to be the window in front, you edit your pages on the PC, and nothing can use self-destruct, guns, or steering. When a device uses an action, the PC shows which one for a few seconds.

**Pause other devices**, under Other devices and in the tray menu, stops all of them at once, though they can still watch. Switching off a device's Actions or removing it also works right away.

A device you paired over plain `http://` can only watch, so pair it again with the QR code if you want to use Actions.

### Full control

If you switch on **Full control** for a device, it can do almost everything you can do on the PC. That includes every Action, guarded ones too, so switching it on also switches on **Actions** and **Guarded actions** for that device, and they stay on until you switch Full control off. It also includes choosing what you share, pausing or leaving a fleet, the game's telemetry switch, wings and op sign-ups, Fleet settings, problem reports, checking for updates, and editing your Actions pages, your layouts, and your themes, or [sharing](/guide/sharing) them. Backing everything up is only on the PC.

There are some things it can't do. It can't change **Other devices**, so it can't give itself or another device more access. It also can't install an update, control the app's window, join a fleet, link the PC to one, or change a fleet's **Actions from its page** switches. You have to do those on the PC.

The PC shows a notice for each change a device makes, like "Kitchen tablet changed what you share," and **Pause other devices** stops them all. Full control only works over the secure address. Only give it to a device that's yours, because anyone holding it unlocked can do what you can.

## Your phone, anywhere

If you want your fleet on your phone when you're away from home, use your fleet's hub. On the hub's page, open **Your account → Sign in on another device** to get a short code. Then open the hub's address on the phone, choose **I have a code**, and type it. The code works once and lasts 10 minutes. There's more in [The fleet page](/fleet/fleet-page#on-a-phone).

::: tip Keep the screen awake
**Settings → Display → Keep the screen awake** stops a phone or tablet from going to sleep while the page is open. It needs an https page, which means the secure address or your hub's. On an iPhone or iPad, it also needs iOS 18.4 or later and the page has to be on the Home Screen.
:::
