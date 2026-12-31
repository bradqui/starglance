# Security

Please report security problems privately, through a [GitHub security advisory](https://github.com/bradqui/starglance/security/advisories/new), not in a public issue. You'll get an answer within a few days.

Useful to include: what's affected (agent, hub, or page), the version, and how to reproduce it.

What's in scope:

- **The agent:** its local page must only answer this PC, and on it only the Windows account it runs as. The opt-in *Show on other devices* server answers paired devices only: the view, Mark this moment, and starting or ending a tool session; Actions only from devices paired over HTTPS that you've switched Actions on for; and for a device you gave Full control, most of what the PC's own page does (settings and a fleet's one-time sign-in link included, which signs that device in for a day and can't link a PC or make keys), but never the list of devices, updates, the app's window, joining or linking a fleet, or a fleet's Actions switches. It must never send to anything but the game, the hubs you linked, a hub whose **Link this PC** link you opened (the app asks it whose link it is before you answer), the name service while Secure connection is on, UEX's public price lists while you have them switched on (never what was searched for or where the player is), and this project's GitHub for updates (only official releases, checked before they're installed). Actions must reach the game only by the rules in [the security page](https://www.starglance.app/security): from this PC, your own paired devices, or you on your fleet's page, and never anything on the never list.
- **The hub:** sign-in, sessions, invites, linked PCs' keys, the API keys and the members' data it holds, and passing Actions only from a PC's own member.
- **The name service** (`hub/starglance_hub/names/`): names, certificates, and the DNS updates it makes.
- **Release builds:** an exe that wasn't built from this repository, or a signing problem. See [docs/CODE_SIGNING.md](docs/CODE_SIGNING.md); what happens if a release has to be pulled is in [docs/RELEASING.md](docs/RELEASING.md#if-a-release-must-be-pulled).

Not a vulnerability: reading the UEX token out of `starglance.exe`. Every app with one of its own can be read like that; it tells UEX which app is asking and opens nothing of a player's or a fleet's ([docs/RELEASING.md](docs/RELEASING.md#the-uex-token)). Do tell us if you see it used by something else.

Only the latest Stable release and the latest beta are supported. Hubs and agents should be updated together.
