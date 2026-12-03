# Running a hub

The hub is one Docker container: the fleet page, sign-in, and the place your members' agents send their telemetry. You need a server with Docker, a domain name, and a reverse proxy that does https.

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

The log shows a **setup link** the first time:

```
WARNING starglance_hub.app: No admin yet. Open this link to create the admin account:
WARNING starglance_hub.app:     https://fleet.example.org/join/AbC...
```

Open it once your proxy is up (step 2), or paste it into your agent: `starglance link <setup link>` creates your admin account and links your PC in one go. The link works once. If you lose it, restart the container while there's still no admin, and a new one is logged.

The hub listens on `127.0.0.1:8100` only. `curl -s http://127.0.0.1:8100/api/health` should answer.

## 2. https in front

Point a DNS name at the server, then proxy it to `127.0.0.1:8100` with WebSockets allowed. Pick one:

**Caddy** (gets certificates by itself):

```
fleet.example.org {
    reverse_proxy 127.0.0.1:8100
}
```

**nginx**:

```nginx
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

**Apache** 2.4.47+ (`a2enmod proxy proxy_http headers`), in the https site:

```apache
ProxyPreserveHost On
RequestHeader set X-Forwarded-Proto "https"
ProxyPass        /  http://127.0.0.1:8100/ upgrade=websocket
ProxyPassReverse /  http://127.0.0.1:8100/
```

Redirect plain http to https. **Cloudflare's proxy** (orange cloud) works: set SSL/TLS to **Full (strict)**, keep WebSockets on, and turn **Bot Fight Mode off** (it blocks agents). If only Cloudflare can reach your server (a firewall allowing just [Cloudflare's addresses](https://www.cloudflare.com/ips/), or Authenticated Origin Pulls), set `HUB_CLIENT_IP=cloudflare` so rate limits see each visitor; otherwise leave it, and they see the address your proxy forwards. Get the certificate first with the record DNS-only (gray) if your server issues its own.

## 3. Bring your org in

On the fleet page, **your name → Admin → Invites**: pick how many uses and how long it lasts, create, and send the link.

- **Players** open the link in a browser on their gaming PC and join (with Discord, or a name). The page then walks them through downloading Starglance and **Link this PC**, which opens the app to confirm. (`starglance link <invite link>` still works too.) `starglance open`, or **Fleet** in the cockpit view, opens the fleet page signed in.
- **Watchers without the game** join the same way and skip the setup.
- **Another device**: **Your account → Sign in on another device** shows a short code to type on it.
- **Another PC**: open `https://fleet.example.org/setup` on it, sign in, and follow the steps (or `starglance link https://fleet.example.org`, then confirm the code on the page).

Admins can suspend or remove members (removing deletes their PCs and history), make other admins, and change the org name (**Admin → Members / Settings**).

### Optional: Discord

Set it up under **Admin → Settings → Discord**: it shows the redirect to add to your Discord application and where to find each id. (The `DISCORD_*` settings in `.env` still work, as defaults.) Then:

- invite pages offer **Join with Discord**, and members can connect Discord under **Your account**, then sign in with it anywhere;
- members who connected Discord are suspended if they lose the member role, and restored if they get it back;
- **Admin → Settings** can let holders of the role join without an invite: then just post the hub's address in your Discord. Members sign in with Discord and the page takes them through setting up Starglance.

Nothing requires Discord: without it, everything above works with invites and codes.

### Optional: a bot or other integration

**Admin → Integrations** makes API keys for bots and scripts: read the fleet, follow events live, create invites. See [docs/HUB_API.md](../docs/HUB_API.md).

## Updating

```bash
cd starglance && git pull && cd deploy && docker compose pull && docker compose up -d
```

The database upgrades itself on start. Agents reconnect by themselves. Hub and agents are released together (same version): after updating the hub, agents that are behind show an **Update** button in their cockpit view, and agents older than the hub supports are told to update. To stay on a version, set `HUB_VERSION=0.2.0` in `.env`. To run your own changes, `docker compose up -d --build` builds from the checkout.

## Your data

One SQLite file in the `hub-data` volume (`hub.sqlite3`): members, sign-in sessions, linked PCs, invites, API keys and the event log (30 days by default). Every token, code and key is stored as a hash. Live telemetry is held in memory only. Whoever runs the hub can see everything members share, so run it for people who trust you.

Back up while running: **Admin → Settings → Download everything** saves a consistent copy (a zip with `hub.sqlite3`). For a scheduled backup on the server:

```bash
docker compose exec -u hub hub python -c "import sqlite3; s=sqlite3.connect('/data/hub.sqlite3'); s.backup(sqlite3.connect('/data/backup.sqlite3'))"
docker compose cp hub:/data/backup.sqlite3 ./hub-backup.sqlite3
```

## Optional: the name service

*Show on other devices* can serve HTTPS on players' home networks, with nothing for them to set up (spec decision 62). For that, each PC gets a name of its own, `<pc id>.<zone>`, pointing at its home-network address, and a real certificate for it. The PC makes its own key, and the name service gets the certificate from a CA. The project runs one; this is how to run your own. You need:

- **A zone you can delegate** (`home.example.net`) to a DNS server that takes signed dynamic updates (RFC 2136 with TSIG): BIND, Knot, PowerDNS. Use a domain of its own if you can, not the one your hub is on, so a page served by a player's PC can never set cookies for your hub.
- **An ACME CA that allows certificates on behalf of others, in quantity.** By default the service tries **Google Trust Services** first: about 100 new certificates an hour per Google Cloud project, against Let's Encrypt's 50 a week for a whole domain. If Google fails, it tries **Let's Encrypt**.

**The zone (BIND).** Make a key with `tsig-keygen -a hmac-sha256 starglance-names > /etc/bind/starglance-names.key` (readable by `bind` only). Then add the zone to `named.conf.local`, and delegate it from its parent with an NS record:

```
include "/etc/bind/starglance-names.key";
zone "home.example.net" {
    type master;
    file "/var/lib/bind/home.example.net.zone";   # SOA + NS only; BIND keeps the rest
    update-policy { grant starglance-names zonesub A TXT; };
    allow-transfer { none; };
};
```

**Google's account binding.** Do this once, when you're ready, since the key expires after 7 days if unused. In a Google Cloud project (Cloud Shell will do), run `gcloud services enable publicca.googleapis.com`, then `gcloud publicca external-account-keys create`. Its `keyId` and `b64MacKey` go in `NAMES_GOOGLE_EAB_KID` and `NAMES_GOOGLE_EAB_HMAC`. After the first certificate the account is registered, and the two can be removed.

**Run it** from the hub image, as a second container. It listens on port 8200, behind your https proxy like the hub:

```yaml
  names:
    image: ghcr.io/bradqui/starglance-hub:latest
    command: ["python", "-m", "starglance_hub.names"]
    restart: unless-stopped
    environment:
      NAMES_ZONE: home.example.net
      NAMES_DNS_SERVER: 172.17.0.1          # where the zone's DNS server takes updates
      NAMES_TSIG_KEY_FILE: /run/secrets/names.key
      NAMES_BIND: 0.0.0.0
      NAMES_DATA_DIR: /data
      NAMES_GOOGLE_EAB_KID: ...
      NAMES_GOOGLE_EAB_HMAC: ...
      NAMES_EMAIL: you@example.org          # for the CAs' notices (Google requires one)
      # NAMES_CAS: google,letsencrypt       # the order to try; also google-staging,
      #                                     # letsencrypt-staging, or a directory URL
      # NAMES_CLIENT_IP: forwarded          # as HUB_CLIENT_IP
    volumes:
      - names-data:/data
      - /etc/bind/starglance-names.key:/run/secrets/names.key:ro
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8200/health', timeout=4)"]
```

**What it keeps:** each PC's random id, a hash of its secret, its home-network address (which is in the public DNS anyway), its current certificate and when it was last seen. A PC that never gets a certificate is forgotten after 7 days; one not heard from in 180 days is forgotten along with its name. The address a request comes from is used only to rate-limit new PCs (`NAMES_REGISTER_PER_HOUR`, default 10 per address), and isn't stored.

## Troubleshooting

**`sqlite3.OperationalError: unable to open database file`, restarting over and over.** The hub runs as its own user (uid 10001), which couldn't write to `/data`. That happens with a host folder mounted there (`./data:/data`, owned by root) or a volume an older setup made as root. Since 0.5.0 the image hands `/data` to that user on start; update with `docker compose pull && docker compose up -d`. On an older image, or if `/data` is mounted read-only: `sudo chown -R 10001:10001 <your data folder>`.

**Everyone gets "too many attempts" at once.** Hubs before 0.5.0 only trusted the proxy's forwarded address from 127.0.0.1, but in Docker the proxy's connections come from the Docker bridge, so every visitor shared one limit. Update the hub.

## Trying it on your PC

```bash
HUB_DEV_LOGIN=1 uv run python -m starglance_hub
```

Open `http://127.0.0.1:8100`, sign in with any name (the first one becomes admin), and create an invite under **Admin → Invites**. Then, in another terminal (`STARGLANCE_HOME` keeps this test apart from your real agent settings):

```bash
export STARGLANCE_HOME=/tmp/fleet-test
uv run python -m starglance link <invite link> --name "Test Pilot"
uv run python -m starglance run --replay --uplink     # recordings, sent to your test hub
```

Test sign-in is refused on an https hub.
