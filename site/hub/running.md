---
description: "Set up a Starglance hub for your Star Citizen org: one Docker container behind HTTPS, in about ten minutes, with the fleet page, sign-in and your members' live ships."
---

# Setting up a hub

The hub is one Docker container: the fleet page, sign-in, and the place your members' agents send their telemetry. Each org runs its own; there's no central service. (Everything else Starglance can use, and how to run or switch off each: [Self-hosting](/hub/self-hosting).)

You need:

- a server with Docker (a small VPS is plenty), with ports 80 and 443 open;
- a domain name pointing at it;
- a reverse proxy that does https (Caddy, nginx, Apache, or Cloudflare in front).

About ten minutes, start to finish.

::: tip Rather not run a server?
The Starglance project hosts hubs for orgs, free of charge. Ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG). Your org can move to a server of its own whenever it likes: **Download everything** takes all of it with you ([Admin](/hub/admin#your-data)).
:::

## 1. Start it

```bash
git clone https://github.com/bradqui/starglance.git
cd starglance/deploy
cp .env.example .env
nano .env                       # HUB_URL and HUB_ORG_NAME at least
docker compose pull             # the released hub image (ghcr.io/bradqui/starglance-hub)
docker compose up -d
docker compose logs hub
```

The first time, the log shows a **setup link**:

```
WARNING starglance_hub.app: No admin yet. Open this link to create the admin account:
WARNING starglance_hub.app:     https://fleet.example.org/join/AbC...
```

Open it once https is up (step 2), or paste it into your own Starglance: `starglance link <setup link>` makes your admin account and links your PC in one go. It works once; if you lose it, restart the container while there's still no admin and a new one is logged.

The hub listens on `127.0.0.1:8100` only. `curl -s http://127.0.0.1:8100/api/health` should answer.

## 2. Put https in front

Point your DNS name at the server, then proxy it to `127.0.0.1:8100` with WebSockets allowed.

::: code-group

```txt [Caddy]
fleet.example.org {
    reverse_proxy 127.0.0.1:8100
}
```

```nginx [nginx]
server {
    server_name fleet.example.org;
    listen 443 ssl;   # plus your certificate lines (certbot adds them)
    location / {
        proxy_pass http://127.0.0.1:8100;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_read_timeout 120s;
    }
}
```

```apache [Apache 2.4.47+]
# a2enmod proxy proxy_http headers; in the https site:
ProxyPreserveHost On
RequestHeader set X-Forwarded-Proto "https"
ProxyPass        /  http://127.0.0.1:8100/ upgrade=websocket
ProxyPassReverse /  http://127.0.0.1:8100/
```

:::

Caddy gets its certificate by itself. Redirect plain http to https: Starglance only links to an https hub (plain http only for one on the same PC or home network), and sign-in cookies are marked Secure once `HUB_URL` starts with `https://`.

**Cloudflare's proxy** (orange cloud) works: set SSL/TLS to **Full (strict)**, keep WebSockets on, and turn **Bot Fight Mode off** (it blocks agents). Get the certificate first with the record DNS-only (gray) if your server issues its own. If only Cloudflare can reach your server (a firewall allowing just [Cloudflare's addresses](https://www.cloudflare.com/ips/), or Authenticated Origin Pulls), set `HUB_CLIENT_IP=cloudflare` so the sign-in limits see each visitor; otherwise leave it.

## 3. Bring your org in

On the fleet page, **your name → Admin → Invites**: pick how many uses and how long it lasts, create it, and send the link. See [Admin](/hub/admin).

## Settings

The ones in `.env` you'll most likely touch:

| Setting | What it is |
|---|---|
| `HUB_URL` | The hub's public address, like `https://fleet.example.org` |
| `HUB_ORG_NAME` | Your org's name on the page (you can change it later under Admin → Settings) |
| `HUB_EVENT_RETENTION_DAYS` | How long fleet events are kept (30 days by default) |
| `HUB_REPORT_RETENTION_DAYS` | How long problem reports are kept (30 days by default) |
| `DISCORD_*` | Optional defaults for Discord sign-in; easier to set up on the page ([Admin](/hub/admin#discord)) |
| `HUB_SECRET_KEY` | With Discord sign-in: a key (32 characters or more, `openssl rand -base64 32`) that encrypts members' Discord tokens in the database. Set it once, keep a copy apart from your backups, and don't change it: [more](https://github.com/bradqui/starglance/blob/main/deploy/README.md#optional-discord) |
| `HUB_CLIENT_IP` | How the hub tells visitors apart for its sign-in limits: `forwarded` (default: the address your proxy adds), `cloudflare` (only if nothing but Cloudflare can reach your server), or `peer` (no proxy in front) |
| `HUB_VERSION` | Stay on one version, e.g. `1.2.4` |
| `HUB_HOST_NAME`, `HUB_HOST_URL` | Only if you run this hub for another org: "Hosted by" on the page, and their admins can ask you to close it ([Admin](/hub/admin#hosted-orgs)) |
| `HUB_LOG_LEVEL` | `INFO` by default; `DEBUG` for more |

The comments in `.env.example` explain each one. The image sets the rest (`HUB_BIND`, `HUB_DATA_DIR`); the port is published on `127.0.0.1` only, so nothing reaches the hub except through your proxy.

## Updating

```bash
cd starglance && git pull && cd deploy && docker compose pull && docker compose up -d
```

The database upgrades itself on start, and agents reconnect by themselves. Hub and agents are released together with the same version: after you update the hub, members whose Starglance is behind see an **Update** button, and ones older than the hub supports are told to update.

## Your data

One SQLite file in the `hub-data` volume (`hub.sqlite3`): members, sign-in sessions, linked PCs, invites, API keys, the event log and problem reports. Every token, code and key is stored as a hash. Live telemetry is held in memory only.

Back up while running: **Admin → Settings → Download everything** saves a consistent copy (a zip with `hub.sqlite3`). For a scheduled backup on the server:

```bash
docker compose exec -u hub hub python -c "import sqlite3; s=sqlite3.connect('/data/hub.sqlite3'); s.backup(sqlite3.connect('/data/backup.sqlite3'))"
docker compose cp hub:/data/backup.sqlite3 ./hub-backup.sqlite3
```

Keep a backup made this way private: besides the hashes, it has the org's Discord client secret and members' Discord tokens, which **Download everything** leaves out. With `HUB_SECRET_KEY` set the tokens in it are encrypted, as long as the key isn't in the same backup.

To restore one (or a **Download everything** file's `hub.sqlite3`), stop the hub, put it in place, and start it again:

```bash
docker compose stop hub
docker compose run --rm -v "$PWD:/restore" --entrypoint sh hub -c \
  'cp /restore/hub-backup.sqlite3 /data/hub.sqlite3 && rm -f /data/hub.sqlite3-wal /data/hub.sqlite3-shm'
docker compose start hub
```

::: warning You can see what members share
Whoever runs the hub can see everything members share with the fleet. Run it for people who trust you, and tell them who has access. How the hub and the links to it are protected: [Security](/security#your-pc-and-your-fleet-s-hub).
:::

## Optional: a name service

Phones and tablets get an HTTPS page from a player's PC through a name service. Starglance uses the project's unless a player switches it off; to run your own for your org, see [Running your own name service](/hub/name-service).

## Troubleshooting

**`unable to open database file`, restarting over and over.** The hub runs as its own user (uid 10001), which couldn't write to `/data`. Since 0.5.0 the image fixes this on start; update with `docker compose pull && docker compose up -d`. On an older image, or a read-only mount: `sudo chown -R 10001:10001 <your data folder>`.

**Everyone gets "too many attempts" at once.** Hubs before 0.5.0 couldn't see visitors' real addresses behind Docker's network, so everyone shared one limit. Update the hub.

**Agents can't connect through Cloudflare.** Turn Bot Fight Mode off, and check that WebSockets are on.

More: the full guide in [deploy/README.md](https://github.com/bradqui/starglance/blob/main/deploy/README.md). Still stuck? Ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG): other admins and the developers are there.
