# Self-hosting: a hub, and a name service

Everything Starglance needs can be run by you:

- **The hub** ([below](#running-a-hub)): one Docker container per org, with the fleet page, sign-in, and the place your members' agents send their telemetry. There's no central hub.
- **The name service** ([below](#optional-the-name-service)), optional: it gives each player's PC an HTTPS name on its home network, so phones and tablets get a secure page. The project runs one that Starglance uses by default; you can run your own, and players can switch it off.

Every other service Starglance can use (GitHub for updates, Discord, FleetYards) is optional and has an off switch: see [Project services and their off switches](#project-services-and-their-off-switches). The same guide is on the docs site: [Setting up a hub](https://www.starglance.app/hub/running), [Running your own name service](https://www.starglance.app/hub/name-service) and [Self-hosting](https://www.starglance.app/hub/self-hosting). How each link is secured: [Security](https://www.starglance.app/security).

## Running a hub

You need a server with Docker (ports 80 and 443 open), a domain name, and a reverse proxy that does https. About ten minutes.

### 1. Start it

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

### 2. https in front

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

Redirect plain http to https. Starglance only links to an https hub (plain http only for one on the same PC or home network), and the hub marks its sign-in cookies Secure once `HUB_URL` starts with `https://`.

**Cloudflare's proxy** (orange cloud) works: set SSL/TLS to **Full (strict)**, keep WebSockets on, and turn **Bot Fight Mode off** (it blocks agents). If only Cloudflare can reach your server (a firewall allowing just [Cloudflare's addresses](https://www.cloudflare.com/ips/), or Authenticated Origin Pulls), set `HUB_CLIENT_IP=cloudflare` so rate limits see each visitor; otherwise leave it, and they see the address your proxy forwards. Get the certificate first with the record DNS-only (gray) if your server issues its own.

### 3. Bring your org in

On the fleet page, **your name → Admin → Invites**: pick how many uses and how long it lasts, create, and send the link.

- **Players** open the link in a browser on their gaming PC and join (with Discord, or a name). The page then walks them through downloading Starglance and **Link this PC**, which opens the app to confirm. (`starglance link <invite link>` still works too.) `starglance open`, or **Fleet** in the cockpit view, opens the fleet page signed in.
- **Watchers without the game** join the same way and skip the setup.
- **Another device**: **Your account → Sign in on another device** shows a short code to type on it.
- **Another PC**: open `https://fleet.example.org/setup` on it, sign in, and follow the steps (or `starglance link https://fleet.example.org`, then confirm the code on the page).

Admins can suspend or remove members (removing deletes their PCs and history), make other admins and officers, and change the org name (**Admin → Members / Settings**).

### Settings

In `.env` (the comments in [`.env.example`](.env.example) explain each one):

| Setting | Default | What it is |
|---|---|---|
| `HUB_URL` | (required) | The hub's public address, like `https://fleet.example.org`. Invite and sign-in links use it, and browsers' changes must come from it |
| `HUB_ORG_NAME` | `Fleet` | Your org's name on the page (admins can change it later under Admin → Settings) |
| `HUB_EVENT_RETENTION_DAYS` | `30` | How long fleet events are kept |
| `HUB_REPORT_RETENTION_DAYS` | `30` | How long problem reports members send to the admins are kept |
| `DISCORD_CLIENT_ID`, `DISCORD_CLIENT_SECRET`, `DISCORD_GUILD_ID`, `DISCORD_MEMBER_ROLE_ID` | | Optional defaults for Discord sign-in; easier to set on the page (below) |
| `HUB_SECRET_KEY` | | With Discord sign-in: a key that encrypts members' Discord tokens in the database (below). 32 characters or more |
| `HUB_CLIENT_IP` | `forwarded` | How the hub tells visitors apart for its rate limits: `forwarded` (the address your proxy adds to X-Forwarded-For), `cloudflare` (Cloudflare's CF-Connecting-IP, only if nothing but Cloudflare can reach your server), or `peer` (no proxy in front) |
| `HUB_HOST_NAME`, `HUB_HOST_URL` | | Only if you run this hub for another org: "Hosted by" on the page, with a link to your privacy and terms page, and their admins can ask you to close it (spec decision 28) |
| `HUB_LOG_LEVEL` | `INFO` | `DEBUG` for more |
| `HUB_VERSION` | `latest` | Which released image to run, e.g. `1.2.4` (read by `docker-compose.yml`) |

The image sets `HUB_BIND=0.0.0.0` and `HUB_DATA_DIR=/data` itself, and `docker-compose.yml` publishes the port on `127.0.0.1` only, so nothing reaches the hub except through your proxy. `HUB_DEV_LOGIN=1` (sign in by name) is for trying it on your PC only, and is refused on an https hub.

### Optional: Discord

Set it up under **Admin → Settings → Discord**: it shows the redirect to add to your Discord application and where to find each id. (The `DISCORD_*` settings in `.env` still work, as defaults.) Then:

- invite pages offer **Join with Discord**, and members can connect Discord under **Your account**, then sign in with it anywhere;
- members who connected Discord are suspended if they lose the member role, and restored if they get it back (checked about hourly);
- **Admin → Settings** can let holders of the role join without an invite: then just post the hub's address in your Discord. Members sign in with Discord and the page takes them through setting up Starglance.

Nothing requires Discord: without it, everything above works with invites and codes.

**Encrypt members' Discord tokens.** To re-check roles, the hub keeps each member's Discord tokens, and Discord's permission for that isn't limited to your server: whoever holds a member's token can ask for their nickname and roles in any server whose id they know. So with Discord on, give the hub a key:

```
openssl rand -base64 32        # then, in .env:  HUB_SECRET_KEY=<what it printed>
docker compose up -d
```

- The hub encrypts the tokens it already holds when it starts with the key, and every one it stores after. Nobody signs in again. **Admin → Settings → Discord** says whether they're encrypted.
- **Keep the key apart from your database backups.** A backup with the key beside it protects nothing; keep a copy of the key where you keep other secrets. Backups made before you set the key still hold tokens as they were: delete them, or keep them as carefully as a password file.
- **Don't change it.** If the key is lost or changed, the tokens can't be read: each member's role check fails for a day, then they're signed out and sign in with Discord again, which stores new tokens under the new key. Nothing else is affected, and nobody sees an error.
- Without a key the hub works as before, with the tokens stored as they are, and says so in its log and on the admin page. The org's own Discord client secret isn't encrypted either way: the hub needs it to let anyone sign in, admins included.

### Optional: a bot or other integration

**Admin → Integrations** makes API keys for bots and scripts: read the fleet, follow events live, create invites. See [docs/HUB_API.md](../docs/HUB_API.md).

### Updating

```bash
cd starglance && git pull && cd deploy && docker compose pull && docker compose up -d
```

The database upgrades itself on start. Agents reconnect by themselves. Hub and agents are released together (same version): after updating the hub, agents that are behind show an **Update** button in their cockpit view, and agents older than the hub supports are told to update. To stay on a version, set `HUB_VERSION=1.2.4` in `.env`. To run your own changes, `docker compose up -d --build` builds from the checkout.

### Your data

One SQLite file in the `hub-data` volume (`hub.sqlite3`): members, sign-in sessions, linked PCs, invites, API keys, ops, the event log (30 days by default) and problem reports. Every token, code and key is stored as a hash; the exceptions are what the hub must send on, the org's Discord client secret and members' Discord tokens. Live telemetry is held in memory only. Whoever runs the hub can see everything members share, so run it for people who trust you.

Back up while running: **Admin → Settings → Download everything** saves a consistent copy (a zip with `hub.sqlite3`, without the Discord secret and tokens). For a scheduled backup on the server:

```bash
docker compose exec -u hub hub python -c "import sqlite3; s=sqlite3.connect('/data/hub.sqlite3'); s.backup(sqlite3.connect('/data/backup.sqlite3'))"
docker compose cp hub:/data/backup.sqlite3 ./hub-backup.sqlite3
```

That copy has the Discord secret and tokens: keep it private.

To restore one (or a **Download everything** file's `hub.sqlite3`, to move an org to this hub), stop the hub, put it in place, and start it again:

```bash
docker compose stop hub
docker compose run --rm -v "$PWD:/restore" --entrypoint sh hub -c \
  'cp /restore/hub-backup.sqlite3 /data/hub.sqlite3 && rm -f /data/hub.sqlite3-wal /data/hub.sqlite3-shm'
docker compose start hub
```

## Optional: the name service

*Show on other devices* can serve HTTPS on players' home networks, with nothing for them to set up (spec decision 62). For that, each PC gets a name of its own, `<pc id>.<zone>`, pointing at its home-network address, and a real certificate for it. The PC makes its own key; the name service gets the certificate from a CA by an ACME DNS-01 check in the zone, and hands it back. The project runs one; this is how to run your own. A hub doesn't need one, and one doesn't need a hub.

You need:

- **A server with Docker**, reachable from the internet on port 53 (UDP and TCP) and 443. Your hub's server will do.
- **A zone you can delegate** (`home.example.net`) to a DNS server that takes signed dynamic updates (RFC 2136 with TSIG): BIND, Knot, PowerDNS. Use a domain of its own if you can, not the one your hub is on, so a page served by a player's PC can never set cookies for your hub (and Let's Encrypt's weekly limit, counted per registered domain, is the names' alone).
- **An HTTPS address for the service** (`https://names.example.org`), which players type into Starglance.
- **An ACME CA that allows certificates on behalf of others, in quantity.** By default the service tries **Google Trust Services** first (about 100 new certificates an hour per Google Cloud project; needs a one-time account key), then **Let's Encrypt** (50 a week per registered domain, until the zone is on the Public Suffix List).

In the examples, the server is `203.0.113.10`, its DNS name `ns1.example.net`, the zone `home.example.net`, and the service `names.example.org`.

### 1. The zone (BIND)

```bash
sudo apt install bind9 bind9-dnsutils
sudo tsig-keygen -a hmac-sha256 starglance-names | sudo tee /etc/bind/starglance-names.key >/dev/null
sudo chown root:bind /etc/bind/starglance-names.key && sudo chmod 640 /etc/bind/starglance-names.key
```

In `/etc/bind/named.conf.local`. The `update-policy` lets the key change only A and TXT records inside the zone, which is all the service needs:

```
include "/etc/bind/starglance-names.key";
zone "home.example.net" {
    type master;
    file "/var/lib/bind/home.example.net.zone";   # SOA + NS only; BIND keeps the rest
    update-policy { grant starglance-names zonesub A TXT; };
    allow-transfer { none; };
};
```

In `/etc/bind/named.conf.options`, add `recursion no;` to `options { ... }`. The zone file, `/var/lib/bind/home.example.net.zone` (owned by `bind`):

```
$TTL 300
@   IN SOA ns1.example.net. hostmaster.example.net. ( 1 3600 600 1209600 60 )
    IN NS  ns1.example.net.
```

```bash
sudo chown bind:bind /var/lib/bind/home.example.net.zone
sudo named-checkconf && sudo named-checkzone home.example.net /var/lib/bind/home.example.net.zone
sudo systemctl restart named
sudo ufw allow 53     # UDP and TCP, from anywhere
```

### 2. Delegate it

At the DNS provider for `example.net`: an A record `ns1.example.net` → `203.0.113.10`, and an NS record `home.example.net` → `ns1.example.net`.

**If your DNS provider proxies records (Cloudflare's orange cloud), the NS target's A record must be "DNS only" (gray).** A proxied record answers with the provider's addresses, which don't serve your zone: names never resolve and every certificate fails its DNS check, with no other error.

```bash
dig +short ns1.example.net           # 203.0.113.10: your server, not your provider's
dig +short NS home.example.net       # ns1.example.net.
dig +trace SOA home.example.net      # the last answer comes from ns1.example.net
```

### 3. Try a signed update

```bash
sudo nsupdate -k /etc/bind/starglance-names.key <<'EOF'
server 127.0.0.1
zone home.example.net
update add test.home.example.net 60 A 192.168.1.20
send
EOF
dig +short test.home.example.net @127.0.0.1    # 192.168.1.20
dig +short test.home.example.net @1.1.1.1      # the same, through public DNS
```

The same with `update add test.home.example.net 60 CNAME example.org.` must fail with `REFUSED` (the policy allows A and TXT only). Remove the test name with `update delete test.home.example.net A`.

### 4. Google's account key (optional)

Do this once, when you're ready to start the service: the key can be used once, and expires after 7 days if unused. In a Google Cloud project ([Cloud Shell](https://shell.cloud.google.com) will do):

```bash
gcloud services enable publicca.googleapis.com
gcloud publicca external-account-keys create
```

Its `keyId` and `b64MacKey` go in `NAMES_GOOGLE_EAB_KID` and `NAMES_GOOGLE_EAB_HMAC`. The service registers its account with them the first time it asks Google for a certificate and keeps the account in its data folder; after that, the two can be removed. Lose the data folder and you need a new key. Without Google, set `NAMES_CAS=letsencrypt`.

### 5. Run it

From the hub image, as a container of its own. Give it a copy of the key its user (uid 10001) can read:

```bash
mkdir -p ~/starglance-names && cd ~/starglance-names
sudo install -m 0400 -o 10001 -g 10001 /etc/bind/starglance-names.key names.key
```

`names.env`, testing first with Let's Encrypt's staging CA:

```bash
NAMES_ZONE=home.example.net
NAMES_DNS_SERVER=127.0.0.1
NAMES_TSIG_KEY_FILE=/run/secrets/names.key
NAMES_DATA_DIR=/data
NAMES_CAS=letsencrypt-staging
NAMES_EMAIL=you@example.org
# Once it works:
# NAMES_CAS=google,letsencrypt
# NAMES_GOOGLE_EAB_KID=...
# NAMES_GOOGLE_EAB_HMAC=...
```

`docker-compose.yml`:

```yaml
services:
  names:
    image: ghcr.io/bradqui/starglance-hub:${HUB_VERSION:-latest}
    container_name: starglance-names
    command: ["python", "-m", "starglance_hub.names"]
    restart: unless-stopped
    env_file: names.env
    # BIND is on this server: share its network, so 127.0.0.1 reaches both.
    # The service listens on 127.0.0.1:8200 only (NAMES_BIND).
    network_mode: host
    volumes:
      - names-data:/data
      - ./names.key:/run/secrets/names.key:ro
    healthcheck:   # the image's own checks the hub's port
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8200/health', timeout=4)"]
      interval: 30s
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

volumes:
  names-data:
```

```bash
docker compose pull && docker compose up -d
docker compose logs names     # Name service for home.example.net (DNS 127.0.0.1, CAs letsencrypt-staging) on 127.0.0.1:8200
curl -s http://127.0.0.1:8200/health      # {"ok": true, "version": 1}
```

A missing or wrong setting stops it at once with a line saying which. Without host networking (BIND elsewhere, or you'd rather not): drop `network_mode`, add `NAMES_BIND=0.0.0.0` and `ports: ["127.0.0.1:8200:8200"]`, and set `NAMES_DNS_SERVER` to the DNS server's IP address as the container reaches it.

| Setting | Default | What it is |
|---|---|---|
| `NAMES_ZONE` | (required) | The zone PCs get names in (`home.example.net`) |
| `NAMES_DNS_SERVER` | (required) | The DNS server that takes the updates: an IP address or a host name the container can look up, with `:port` if not 53. Updates go over TCP |
| `NAMES_TSIG_KEY_FILE` | | A BIND key file, as `tsig-keygen` writes it. Or instead: |
| `NAMES_TSIG_NAME`, `NAMES_TSIG_SECRET` | | The key's name and secret (base64) |
| `NAMES_TSIG_ALGORITHM` | `hmac-sha256` | With `NAMES_TSIG_NAME` (a key file names its own) |
| `NAMES_CAS` | `google,letsencrypt` | The CAs to try, in order: `google`, `google-staging`, `letsencrypt`, `letsencrypt-staging`, or an ACME directory URL |
| `NAMES_GOOGLE_EAB_KID`, `NAMES_GOOGLE_EAB_HMAC` | | Google's account key, until the account is registered (also for `google-staging`) |
| `NAMES_EMAIL` | | Contact address for the CAs. **Required** when `NAMES_CAS` includes Google |
| `NAMES_DATA_DIR` | `data` | Its database (`names.sqlite3`) and ACME accounts (`acme/`). In Docker, `/data`: the default is inside the container and lost when it's replaced |
| `NAMES_BIND` | `127.0.0.1` | The address it listens on |
| `NAMES_PORT` | `8200` | The port it listens on |
| `NAMES_CLIENT_IP` | `forwarded` | As `HUB_CLIENT_IP`: `forwarded`, `cloudflare` or `peer` |
| `NAMES_REGISTER_PER_HOUR` | `10` | New PCs an hour from one address |
| `NAMES_REGISTER_TOTAL_PER_HOUR` | `300` | New PCs an hour in all |

### 6. HTTPS in front, then test with a PC

Proxy `names.example.org` to `127.0.0.1:8200` as for the hub (no WebSockets needed). A certificate takes a few seconds to a minute, so let the proxy wait a few minutes for an answer (nginx: `proxy_read_timeout 180s;`). `https://names.example.org/health` should answer `{"ok": true, "version": 1}` (it says the service is up, and its version, nothing more).

Then, on a PC with Starglance:

1. **Settings → Agent → Other devices**: switch on **Show on other devices**; set **Secure connection** to **My own name service…** and type `https://names.example.org`.
2. **Pair a device.** **Secure connection** says *Getting this PC's secure name…*, then *On: https://…home.example.net:8742*, and the service logs `Names: issued a certificate for … (letsencrypt-staging)`. A staging certificate isn't trusted, so a phone warns: that's expected.
3. Set `NAMES_CAS=google,letsencrypt` with Google's key and `NAMES_EMAIL` in `names.env`, and `docker compose up -d`.
4. On the test PC, set **Secure connection** to **Off**, then back to your service, and pair a device again: a fresh name with a trusted certificate. Remove Google's key settings once it has issued one.

### What players do

Each player chooses your service in Starglance: **Settings → Agent → Other devices** (with **Show on other devices** on) → **Secure connection → My own name service…**, and types its `https://` address (nothing else is accepted). The PC gets its name from your service the next time they pair a device. Switching asks the old service to forget the PC and deletes the old name, key and certificate; devices paired over the old secure address pair again. A player whose router blocks names that point at home addresses (DNS rebinding protection) allows your zone where the guide says `home.starglance.net` ([Tablets, phones and VR](https://www.starglance.app/guide/other-devices)).

### What it keeps

Each PC's random id, a hash of its secret, its home-network address (which is in the public DNS anyway), its current certificate and when it was last seen. A PC that never gets a certificate is forgotten after 7 days; one not heard from in 180 days is forgotten along with its name. The address a request comes from is used only to rate-limit new PCs, in memory, and isn't stored. Names only ever point at private addresses (10/8, 172.16/12, 192.168/16, 100.64/10). A PC gets a new certificate at most once a day unless the CA wants it replaced, and the CAs' renewal information is checked daily.

Back up the `names-data` volume (the ACME accounts, and the PCs; lost PCs register again by themselves, with new names). Update with `docker compose pull && docker compose up -d`. The name service comes in every hub image, but it changes far less often than the hub: it has a version of its own (the `version` that `/health` gives, and the start line in its log), raised only when the service changes. A Starglance release whose `hub/starglance_hub/names/__init__.py` has the same `VERSION` as yours brings it nothing but newer libraries, so you can leave it on the version it's on (pin one with `HUB_VERSION`).

### Name service troubleshooting

- **"Name service: Set …", and it stops.** A required setting is missing; `Set NAMES_EMAIL` means Google is in `NAMES_CAS` without a contact address.
- **"The DNS server didn't take the update".** The container can't reach `NAMES_DNS_SERVER` over TCP port 53 (wrong address, BIND not listening there, a firewall).
- **"The DNS server refused the update".** The key's name or secret doesn't match BIND's, or the zone's `update-policy` doesn't grant it `zonesub A TXT`: try step 3 with the same key.
- **"google couldn't issue … needs an external account binding".** Set Google's account key; if it was used by an account whose data folder is gone, make a new one.
- **Certificates fail the DNS check.** Run step 2's `dig` checks from outside the server: usually the NS target's A record is proxied, or port 53 is closed.
- **Players see "Can't reach the name service."** Check the address they typed, and that `/health` answers from outside.
- **Players' Secure connection says their router won't look up the name.** Their router's DNS rebinding protection (above).

## Project services and their off switches

The project runs nothing your hub needs. What Starglance can contact besides the game and your hub, and how to switch each off ([PRIVACY.md](../PRIVACY.md) has the details):

- **The project's name service** (`names.starglance.app`), only once a player pairs a device with *Show on other devices*: each player can set **Settings → Agent → Other devices → Secure connection** to **Off** (devices then pair over plain HTTP and can only watch) or to your own (above).
- **GitHub, to ask for the latest version**, when the agent starts and every 6 hours: **Settings → Agent → Updates → Check for new versions**. Downloads happen only when a player clicks **Update** or switched on **Update automatically** (off by default), and only from this project's releases, at an address fixed in the app.
- **The hub image** from `ghcr.io`: or build it from your checkout, `docker compose up -d --build`. The exe can be built from source too ([docs/RELEASING.md](../docs/RELEASING.md#building-the-exe-yourself)); an unsigned build of your own still updates to the official release if someone clicks **Update**.
- **Discord** only if your admins set it up; **FleetYards** for the hub only once an admin enters the org's fleet, and for ship models only in a browser whose viewer said yes (admins can switch models off for the fleet page).

## Troubleshooting

**`sqlite3.OperationalError: unable to open database file`, restarting over and over.** The hub runs as its own user (uid 10001), which couldn't write to `/data`. That happens with a host folder mounted there (`./data:/data`, owned by root) or a volume an older setup made as root. Since 0.5.0 the image hands `/data` to that user on start; update with `docker compose pull && docker compose up -d`. On an older image, or if `/data` is mounted read-only: `sudo chown -R 10001:10001 <your data folder>`.

**Everyone gets "too many attempts" at once.** Hubs before 0.5.0 only trusted the proxy's forwarded address from 127.0.0.1, but in Docker the proxy's connections come from the Docker bridge, so every visitor shared one limit. Update the hub.

**Agents can't connect through Cloudflare.** Turn Bot Fight Mode off, and check that WebSockets are on.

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
