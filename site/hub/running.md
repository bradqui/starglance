---
description: "How to set up a Starglance hub for your Star Citizen org. It's one Docker container behind HTTPS and takes about ten minutes."
---

# Setting up a hub

A hub is one Docker container. It serves the fleet page, handles sign-in, and receives the telemetry from your members' PCs. Each org runs its own, because there's no central service. If you don't want to run a server, [we can host your hub for free](/hub/hosting). [Self-hosting](/hub/self-hosting) covers everything else Starglance can use.

It takes about ten minutes to set up, and you'll need:

- A server with Docker and ports 80 and 443 open. A small VPS is plenty.
- A domain name that points to it.
- A reverse proxy that handles https, like Caddy, nginx, or Apache, or Cloudflare in front.

::: tip If you'd rather not run a server
We host hubs for orgs for free, so just ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG). You can move to your own server whenever you like, and **Download everything** lets you take all of it with you ([Admin](/hub/admin#your-data)).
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

The first time you start it, the log shows a **setup link**:

```
WARNING starglance_hub.app: No admin yet. Open this link to create the admin account:
WARNING starglance_hub.app:     https://fleet.example.org/join/AbC...
```

Open it once https is working (step 2). You can also run `starglance link <setup link>` on your own PC, which makes your admin account and links your PC at the same time. The link only works once. If you lose it and there's no admin yet, restart the container, and the log will have a new one.

The hub only listens on `127.0.0.1:8100`. To check that it's up, run `curl -s http://127.0.0.1:8100/api/health`, and it should answer.

## 2. Put https in front

Point your DNS name to the server, and then proxy it to `127.0.0.1:8100` with WebSockets allowed.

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

Caddy gets its certificate by itself. Redirect plain http to https, because Starglance only links to an https hub unless it's on the same PC or home network. Sign-in cookies are also marked Secure once `HUB_URL` starts with `https://`.

**Cloudflare's proxy** (the orange cloud) works too. Set SSL/TLS to **Full (strict)**, keep WebSockets on, and turn **Bot Fight Mode off**, because it blocks your members' PCs. If your server gets its own certificate, do that first while the record is DNS-only (the gray cloud). If only Cloudflare can reach your server, because of a firewall that only allows [Cloudflare's addresses](https://www.cloudflare.com/ips/) or Authenticated Origin Pulls, set `HUB_CLIENT_IP=cloudflare` so the sign-in limits can tell visitors apart. Otherwise, leave it alone.

## 3. Bring your org in

On the fleet page, go to **your name → Admin → Invites**. Choose how many people can use the invite and how long it lasts, create it, and send the link. [Admin](/hub/admin) covers the rest.

## Settings

These are the settings in `.env` you're most likely to change:

| Setting | What it is |
|---|---|
| `HUB_URL` | The hub's public address, like `https://fleet.example.org` |
| `HUB_ORG_NAME` | Your org's name on the page (you can change it later under Admin → Settings) |
| `HUB_EVENT_RETENTION_DAYS` | How long fleet events are kept (30 days by default) |
| `HUB_REPORT_RETENTION_DAYS` | How long problem reports are kept (30 days by default) |
| `DISCORD_*` | Optional defaults for Discord sign-in. It's easier to set up on the page ([Admin](/hub/admin#discord)) |
| `HUB_SECRET_KEY` | If you use Discord sign-in, this key encrypts members' Discord tokens in the database. Make one with `openssl rand -base64 32` (it needs 32 characters or more), set it once, and don't change it. Keep a copy somewhere apart from your backups ([more about it](https://github.com/bradqui/starglance/blob/main/deploy/README.md#optional-discord)) |
| `HUB_CLIENT_IP` | How the hub tells visitors apart for its sign-in limits. `forwarded` is the default and uses the address your proxy adds. Use `cloudflare` only if nothing but Cloudflare can reach your server, and `peer` if there's no proxy in front |
| `HUB_RESTARTS` | `1` tells the hub that something starts it again when it ends, so admins get a **Restart** button. `docker-compose.yml` sets it |
| `HUB_VERSION` | Keeps the hub on one version, like `1.2.4`, or gets new versions early with `beta` ([Betas](#betas)) |
| `HUB_HOST_NAME`, `HUB_HOST_URL` | Only for a hub you run for another org. The page says "Hosted by" you, and their admins can ask you to close it ([Admin](/hub/admin#hosted-orgs)) |
| `HUB_LOG_LEVEL` | `INFO` by default, or `DEBUG` for more |

The comments in `.env.example` explain each one. The image sets the rest (`HUB_BIND`, `HUB_DATA_DIR`). The port is only published on `127.0.0.1`, so nothing can reach the hub except through your proxy.

## Updating

```bash
cd starglance && git pull && sh deploy/update.sh
```

`update.sh` asks the latest release which image is its own (the file `hub-image.txt` on the release's page names it by its digest), pulls exactly that one, and starts it. A tag in a registry, like `latest`, can be moved to another image later; a digest can't, and a published release can't be changed. `docker compose pull && docker compose up -d` also works, and follows the tag.

The database upgrades itself when the hub starts, and your members' PCs reconnect by themselves. The hub and Starglance are released together with the same version number. After you update the hub, members who are behind see an **Update** button, and anyone on a version the hub no longer supports is told to update.

**To update by itself,** put this in the server's crontab (`crontab -e`), with your own path. It looks for a new version every morning at 5:30 and only restarts the hub if there is one:

```
30 5 * * * sh ~/starglance/deploy/update.sh
```

Make a nightly backup too if you do this, and have it run first ([Your data](#your-data)).

If the hub is stuck, an admin can restart it under **Admin → Settings → Restart the hub**. The button is there if the hub runs from this project's `docker-compose.yml`, which tells it that Docker starts it again (`HUB_RESTARTS`).

### Betas {#betas}

Set `HUB_VERSION=beta` in `.env` and update with `docker compose pull && docker compose up -d` to get new versions early (`update.sh` is for Stable releases). Some things may not work yet. `:beta` is always the newest release, so your hub moves to the Stable one when it comes out. Your members don't need to do anything, because each of them [picks their own channel](/guide/updates#stable-and-beta).

**Back up your hub before you switch.** A beta can change the database, and an older hub won't open it after that. To go back, remove the line and wait until a Stable release is newer than your beta, or restore the backup and lose what changed since.

## Your data

Everything is in one SQLite file, `hub.sqlite3`, in the `hub-data` volume. It has your members, sign-in sessions, linked PCs, invites, API keys, event log, and problem reports. Sign-in codes and keys are only stored as hashes, and live telemetry is only kept in memory.

You can back it up while it's running. **Admin → Settings → Download everything** saves a copy as a zip with `hub.sqlite3` in it. If you'd like a scheduled backup on the server:

```bash
docker compose exec -u hub hub python -c "import sqlite3; s=sqlite3.connect('/data/hub.sqlite3'); s.backup(sqlite3.connect('/data/backup.sqlite3'))"
docker compose cp hub:/data/backup.sqlite3 ./hub-backup.sqlite3
```

Keep a backup you make this way private. It has the org's Discord client secret and your members' Discord tokens, which **Download everything** leaves out. If you set `HUB_SECRET_KEY`, the tokens are encrypted, but that only helps if the key isn't in the same backup.

To restore one, or the `hub.sqlite3` from **Download everything**, stop the hub, put the file in place, and start it again:

```bash
docker compose stop hub
docker compose run --rm -v "$PWD:/restore" --entrypoint sh hub -c \
  'cp /restore/hub-backup.sqlite3 /data/hub.sqlite3 && rm -f /data/hub.sqlite3-wal /data/hub.sqlite3-shm'
docker compose start hub
```

::: warning You can see what members share
Whoever runs the hub can see everything members share with the fleet, so run it for people who trust you and tell them who has access. [Security](/security#your-pc-and-your-fleet-s-hub) explains how the hub and the connections to it are protected.
:::

## Optional: a name service

A name service is what gives phones and tablets an HTTPS page from a player's PC. Starglance uses the project's unless a player switches it off. If you'd like to run one for your org, see [Running your own name service](/hub/name-service).

## Troubleshooting

**If it says `unable to open database file` and keeps restarting,** the hub's own user (uid 10001) can't write to `/data`. The image has fixed this by itself since 0.5.0, so update with `docker compose pull && docker compose up -d`. On an older image or a read-only mount, run `sudo chown -R 10001:10001 <your data folder>`.

**If it says the database was last used by a newer version of the hub,** you're starting an older version than the one that last ran, usually after going back from a beta. Run the newer version again, or restore a backup from before you updated.

**If everyone gets "too many attempts" at once,** update the hub. Versions before 0.5.0 couldn't see visitors' real addresses behind Docker's network, so everyone shared one limit.

**If PCs can't connect through Cloudflare,** turn Bot Fight Mode off and make sure WebSockets are on.

There's a longer guide in [deploy/README.md](https://github.com/bradqui/starglance/blob/main/deploy/README.md). If you're still stuck, ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG), where you'll find other admins and the developers.
