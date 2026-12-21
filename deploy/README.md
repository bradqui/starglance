# Self-hosting: a hub, and a name service

You can run everything Starglance needs yourself:

- **The hub** is one Docker container per org. It serves the fleet page, handles sign-in, and receives the telemetry from your members' PCs. There's no central hub. [Running a hub](#running-a-hub) covers how to set one up.
- **The name service** is optional. It gives each player's PC an HTTPS name on its home network, so phones and tablets get a secure page. We run one that Starglance uses by default, but you can [run your own](#optional-the-name-service), and players can switch it off.

Every other service Starglance can use is optional and has an off switch, including GitHub for updates, Discord, and FleetYards. They're all listed under [Project services and their off switches](#project-services-and-their-off-switches).

The docs site has this guide too, in [Setting up a hub](https://www.starglance.app/hub/running), [Running your own name service](https://www.starglance.app/hub/name-service), and [Self-hosting](https://www.starglance.app/hub/self-hosting). [Security](https://www.starglance.app/security) explains how each connection is protected.

## Running a hub

It takes about ten minutes, and you'll need a server with Docker and ports 80 and 443 open, a domain name, and a reverse proxy that handles https.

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

The first time you start it, the log shows a **setup link**:

```
WARNING starglance_hub.app: No admin yet. Open this link to create the admin account:
WARNING starglance_hub.app:     https://fleet.example.org/join/AbC...
```

Open it once your proxy is working (step 2). You can also run `starglance link <setup link>` on your own PC, which makes your admin account and links your PC at the same time. The link only works once. If you lose it and there's no admin yet, restart the container, and the log will have a new one.

The hub only listens on `127.0.0.1:8100`. To check that it's up, run `curl -s http://127.0.0.1:8100/api/health`, and it should answer.

### 2. https in front

Point a DNS name to the server, and then proxy it to `127.0.0.1:8100` with WebSockets allowed. Pick one of these:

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

Redirect plain http to https, because Starglance only links to an https hub unless it's on the same PC or home network. The hub also marks its sign-in cookies Secure once `HUB_URL` starts with `https://`.

**Cloudflare's proxy** (the orange cloud) works too. Set SSL/TLS to **Full (strict)**, keep WebSockets on, and turn **Bot Fight Mode off**, because it blocks your members' PCs. If your server gets its own certificate, do that first while the record is DNS-only (the gray cloud). If only Cloudflare can reach your server, because of a firewall that only allows [Cloudflare's addresses](https://www.cloudflare.com/ips/) or Authenticated Origin Pulls, set `HUB_CLIENT_IP=cloudflare` so the rate limits can tell visitors apart. Otherwise, leave it alone, and the limits use the address your proxy forwards.

### 3. Bring your org in

On the fleet page, go to **your name → Admin → Invites**. Choose how many people can use the invite and how long it lasts, create it, and send the link.

- **Players** open the link in a browser on their gaming PC and join with Discord or a name. The page then walks them through downloading Starglance and choosing **Link this PC**, which opens the app to confirm. They can also run `starglance link <invite link>`. After that, `starglance open`, or **Fleet** in the cockpit view, opens the fleet page signed in.
- **People who only want to watch** join the same way and skip the setup.
- **To sign in on another device**, use **Your account → Sign in on another device** to get a short code, and type it there.
- **To add another PC**, open `https://fleet.example.org/setup` on it, sign in, and follow the steps. You can also run `starglance link https://fleet.example.org` on it and confirm the code on the page.

Under **Admin → Members**, admins can make other admins and officers, and suspend or remove members. Removing someone deletes their PCs and history. They can change the org's name under **Admin → Settings**.

### Settings

These go in `.env`, and the comments in [`.env.example`](.env.example) explain each one:

| Setting | Default | What it is |
|---|---|---|
| `HUB_URL` | (required) | The hub's public address, like `https://fleet.example.org`. Invite and sign-in links use it, and browsers' changes must come from it |
| `HUB_ORG_NAME` | `Fleet` | Your org's name on the page (admins can change it later under Admin → Settings) |
| `HUB_EVENT_RETENTION_DAYS` | `30` | How long fleet events are kept |
| `HUB_REPORT_RETENTION_DAYS` | `30` | How long problem reports members send to the admins are kept |
| `DISCORD_CLIENT_ID`, `DISCORD_CLIENT_SECRET`, `DISCORD_GUILD_ID`, `DISCORD_MEMBER_ROLE_ID` | | Optional defaults for Discord sign-in. It's easier to set up on the page (below) |
| `HUB_SECRET_KEY` | | If you use Discord sign-in, this key encrypts members' Discord tokens in the database (below). It needs 32 characters or more |
| `HUB_CLIENT_IP` | `forwarded` | How the hub tells visitors apart for its rate limits. `forwarded` uses the address your proxy adds to X-Forwarded-For. `cloudflare` uses Cloudflare's CF-Connecting-IP, and is only safe if nothing but Cloudflare can reach your server. Use `peer` if there's no proxy in front |
| `HUB_HOST_NAME`, `HUB_HOST_URL` | | Only for a hub you run for another org. The page says "Hosted by" you, with a link to your privacy and terms page, and their admins can ask you to close it (spec decision 28) |
| `HUB_LOG_LEVEL` | `INFO` | Use `DEBUG` for more detail |
| `HUB_RESTARTS` | | `1` says something starts the hub again when it ends, like Docker's `restart: unless-stopped`. Admins then get **Restart the hub** under Admin → Settings. `docker-compose.yml` sets it |
| `HUB_VERSION` | `latest` | Which released image to run, like `1.2.4`, or `beta` for new versions early (`docker-compose.yml` reads this) |
| `HUB_MEMORY` | `1g` | The most memory the hub's container may use (`docker-compose.yml` reads this). Past it, Docker restarts the hub; raise it for a very large org |

The image sets `HUB_BIND=0.0.0.0` and `HUB_DATA_DIR=/data` itself. `docker-compose.yml` only publishes the port on `127.0.0.1`, so nothing can reach the hub except through your proxy. `HUB_DEV_LOGIN=1` lets people sign in with just a name. It's only for trying the hub on your own PC, and an https hub ignores it.

### Optional: Discord

You don't need Discord, because everything above works with invites and codes. If you'd like to use it, set it up under **Admin → Settings → Discord**, which shows you the redirect to add to your Discord application and where to find each ID. The `DISCORD_*` settings in `.env` still work as defaults. Once it's connected:

- Invite pages offer **Join with Discord**. Members can also connect Discord under **Your account** and then sign in with it anywhere.
- Members who connected Discord are suspended if they lose the member role, and restored if they get it back. The hub checks about once an hour.
- You can let anyone with the role join without an invite, under **Admin → Settings**. Then you can just post the hub's address in your Discord. Members sign in with Discord, and the page walks them through setting up Starglance.

**Encrypt members' Discord tokens.** The hub keeps each member's Discord tokens so it can check their role again. Discord's permission for that isn't limited to your server, so anyone who gets hold of a member's token could ask for their nickname and roles in any server whose ID they know. If you use Discord, give the hub a key:

```
openssl rand -base64 32        # then, in .env:  HUB_SECRET_KEY=<what it printed>
docker compose up -d
```

- When the hub starts with the key, it encrypts the tokens it already has, and then every new one. Nobody has to sign in again. **Admin → Settings → Discord** tells you whether they're encrypted.
- **Keep the key apart from your database backups.** If a backup has the key next to it, the encryption doesn't protect anything. Keep a copy of the key wherever you keep your other secrets. Backups from before you set the key still have the tokens as they were, so delete them or be as careful with them as you would be with a password file.
- **Don't change it.** If you lose or change the key, the hub can't read the tokens. Each member's role check fails for a day, and then they're signed out and have to sign in with Discord again, which stores new tokens under the new key. Nothing else is affected, and nobody sees an error.
- The hub still works without a key, but it stores the tokens as they are, and it says so in its log and on the admin page. The org's own Discord client secret isn't encrypted either way. If that depended on the key, losing it would lock out everyone who signs in with Discord, including admins.

### Optional: a bot or other integration

You can make API keys for bots and scripts under **Admin → Integrations**. A key can read the fleet, follow events live, and create invites, and [docs/HUB_API.md](../docs/HUB_API.md) explains how.

### Updating

```bash
cd starglance && git pull && sh deploy/update.sh
```

`update.sh` asks the latest release which image is its own (the file `hub-image.txt` on the release's page names it by its digest), pulls exactly that one and starts it. A tag in a registry, like `latest`, can be moved to another image later; a digest can't, and a published release can't be changed. `docker compose pull && docker compose up -d` also works, and follows the tag.

The database upgrades itself when the hub starts, and your members' PCs reconnect by themselves. The hub and Starglance are released together with the same version number. After you update the hub, members who are behind see an **Update** button, and anyone on a version the hub no longer supports is told to update. If you want to stay on one version, set `HUB_VERSION=1.2.4` in `.env`. If you've made your own changes, `docker compose up -d --build` builds from your checkout.

**To update by itself,** put this in the server's crontab (`crontab -e`), with your own path. It looks for a new version every morning at 5:30 and only restarts the hub if there is one:

```
30 5 * * * sh ~/starglance/deploy/update.sh
```

Make a nightly backup too if you do this, and have it run first ([Your data](#your-data)).

**To run betas,** set `HUB_VERSION=beta` in `.env` and update with `docker compose pull && docker compose up -d` (`update.sh` is for Stable releases). You get new versions early, so some things may not work yet. `:beta` is always the newest release, so your hub moves to the Stable one when it comes out. Your members don't need to do anything, because each of them picks their own app's channel.

**To stay on one release's exact image,** take the line from the file `hub-image.txt` on that release's page (from 1.5.0 on) and put it in `docker-compose.yml` in place of the `image:` line's value. That line names one image by its digest, the one that release was approved with.

Back up the hub's data before you switch. A beta can change the database, and an older hub won't open it after that. To go back, remove the line and wait until a Stable release is newer than your beta, or put the backup back and lose what changed since.

### Your data

Everything is in one SQLite file, `hub.sqlite3`, in the `hub-data` volume. It has your members, sign-in sessions, linked PCs, invites, API keys, ops, the event log (30 days by default), and problem reports. Tokens, codes, and keys are only stored as hashes, except for the two things the hub has to send on, which are the org's Discord client secret and members' Discord tokens. Live telemetry is only kept in memory. Whoever runs the hub can see everything members share, so run it for people who trust you.

You can back it up while it's running. **Admin → Settings → Download everything** saves a copy as a zip with `hub.sqlite3` in it, without the Discord secret and tokens. If you'd like a scheduled backup on the server:

```bash
docker compose exec -u hub hub python -c "import sqlite3; s=sqlite3.connect('/data/hub.sqlite3'); s.backup(sqlite3.connect('/data/backup.sqlite3'))"
docker compose cp hub:/data/backup.sqlite3 ./hub-backup.sqlite3
```

That copy has the Discord secret and tokens in it, so keep it private.

To restore one, stop the hub, put the file in place, and start it again. You can do the same with the `hub.sqlite3` from **Download everything** to move an org to this hub:

```bash
docker compose stop hub
docker compose run --rm -v "$PWD:/restore" --entrypoint sh hub -c \
  'cp /restore/hub-backup.sqlite3 /data/hub.sqlite3 && rm -f /data/hub.sqlite3-wal /data/hub.sqlite3-shm'
docker compose start hub
```

## Optional: the name service

*Show on other devices* can give players HTTPS on their home networks without them setting anything up (spec decision 62). To do that, each PC gets its own name, `<pc id>.<zone>`, which points to its home network address, and a real certificate for it. The PC makes its own key. The name service gets the certificate from a CA, using an ACME DNS-01 check in the zone, and hands it back. We run one, and this section shows you how to run your own. A hub doesn't need a name service, and a name service doesn't need a hub.

You'll need:

- **A server with Docker** that the internet can reach on port 53 (UDP and TCP) and port 443. Your hub's server is fine.
- **A zone you can delegate**, like `home.example.net`, to a DNS server that takes signed dynamic updates (RFC 2136 with TSIG), such as BIND, Knot, or PowerDNS. If you can, don't use the domain your hub is on. That way, a page served by a player's PC can never set cookies for your hub. It also keeps the names from sharing Let's Encrypt's weekly limit, which is counted per registered domain.
- **An HTTPS address for the service**, like `https://names.example.org`, which players type into Starglance.
- **An ACME CA that lets you get a lot of certificates for other people.** By default, the service tries **Google Trust Services** first, which allows about 100 new certificates an hour per Google Cloud project and needs a one-time account key. Then it tries **Let's Encrypt**, which allows 50 a week per registered domain until the zone is on the Public Suffix List.

In the examples, the server is `203.0.113.10`, its DNS name is `ns1.example.net`, the zone is `home.example.net`, and the service is `names.example.org`.

### 1. The zone (BIND)

```bash
sudo apt install bind9 bind9-dnsutils
sudo tsig-keygen -a hmac-sha256 starglance-names | sudo tee /etc/bind/starglance-names.key >/dev/null
sudo chown root:bind /etc/bind/starglance-names.key && sudo chmod 640 /etc/bind/starglance-names.key
```

Add this to `/etc/bind/named.conf.local`. The `update-policy` only lets the key change A and TXT records inside the zone, which is all the service needs:

```
include "/etc/bind/starglance-names.key";
zone "home.example.net" {
    type master;
    file "/var/lib/bind/home.example.net.zone";   # SOA + NS only; BIND keeps the rest
    update-policy { grant starglance-names zonesub A TXT; };
    allow-transfer { none; };
};
```

In `/etc/bind/named.conf.options`, add `recursion no;` to `options { ... }`. Then create the zone file, `/var/lib/bind/home.example.net.zone`, which `bind` has to own:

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

At the DNS provider for `example.net`, add an A record `ns1.example.net` → `203.0.113.10` and an NS record `home.example.net` → `ns1.example.net`.

**If your DNS provider proxies records, like Cloudflare does with the orange cloud, the NS target's A record has to be "DNS only" (gray).** A proxied record answers with the provider's addresses, and those don't serve your zone. Names will never resolve and every certificate will fail its DNS check, and you won't see any other error.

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

If you do the same with `update add test.home.example.net 60 CNAME example.org.`, it should fail with `REFUSED`, because the policy only allows A and TXT. Remove the test name with `update delete test.home.example.net A`.

### 4. Google's account key (optional)

Wait to do this until you're ready to start the service, because the key only works once and expires after 7 days. In a Google Cloud project, run this ([Cloud Shell](https://shell.cloud.google.com) is fine):

```bash
gcloud services enable publicca.googleapis.com
gcloud publicca external-account-keys create
```

The `keyId` and `b64MacKey` it prints go in `NAMES_GOOGLE_EAB_KID` and `NAMES_GOOGLE_EAB_HMAC`. The service uses them to register its account the first time it asks Google for a certificate. It keeps the account in its data folder, so you can remove both settings afterward. If you lose the data folder, you'll need a new key. If you don't want to use Google, set `NAMES_CAS=letsencrypt`.

### 5. Run it

The service is in the hub image, and you run it as its own container. Give it a copy of the key that its user (uid 10001) can read:

```bash
mkdir -p ~/starglance-names && cd ~/starglance-names
sudo install -m 0400 -o 10001 -g 10001 /etc/bind/starglance-names.key names.key
```

This is `names.env`. Start with Let's Encrypt's staging CA, so you can test it first:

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

And this is `docker-compose.yml`:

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
curl -s http://127.0.0.1:8200/health      # {"ok": true, "version": 4}
```

If a setting is missing or wrong, the service stops right away and the log tells you which one. If BIND is on another server, or you'd rather not use host networking, drop `network_mode`, add `NAMES_BIND=0.0.0.0` and `ports: ["127.0.0.1:8200:8200"]`, and set `NAMES_DNS_SERVER` to the DNS server's IP address as the container reaches it.

| Setting | Default | What it is |
|---|---|---|
| `NAMES_ZONE` | (required) | The zone PCs get names in (`home.example.net`) |
| `NAMES_DNS_SERVER` | (required) | The DNS server that takes the updates, as an IP address or a host name the container can look up, with `:port` if it isn't 53. Updates go over TCP |
| `NAMES_TSIG_KEY_FILE` | | A BIND key file, as `tsig-keygen` writes it. Or instead: |
| `NAMES_TSIG_NAME`, `NAMES_TSIG_SECRET` | | The key's name and secret (base64) |
| `NAMES_TSIG_ALGORITHM` | `hmac-sha256` | With `NAMES_TSIG_NAME` (a key file names its own) |
| `NAMES_CAS` | `google,letsencrypt` | The CAs to try, in order: `google`, `google-staging`, `letsencrypt`, `letsencrypt-staging`, or an ACME directory URL |
| `NAMES_GOOGLE_EAB_KID`, `NAMES_GOOGLE_EAB_HMAC` | | Google's account key, until the account is registered (also for `google-staging`) |
| `NAMES_EMAIL` | | Contact address for the CAs. **Required** when `NAMES_CAS` includes Google |
| `NAMES_DATA_DIR` | `data` | Where it keeps its database (`names.sqlite3`) and ACME accounts (`acme/`). In Docker, set it to `/data`, because the default is inside the container and is lost when the container is replaced |
| `NAMES_BIND` | `127.0.0.1` | The address it listens on |
| `NAMES_PORT` | `8200` | The port it listens on |
| `NAMES_CLIENT_IP` | `forwarded` | Works like `HUB_CLIENT_IP`, with `forwarded`, `cloudflare`, or `peer` |
| `NAMES_REGISTER_PER_HOUR` | `10` | New PCs an hour from one address |
| `NAMES_CERTS_PER_HOUR` | `60` | New certificates an hour for all PCs together. Keep it under what your first CA takes in an hour, with room for renewals (Google Trust Services: 100 requests an hour for a project). A renewal that's due never counts |
| `NAMES_CERTS_PER_ADDRESS_PER_DAY` | `3` | New certificates a day from one address (a household's PCs) |
| `NAMES_REGISTER_TOTAL_PER_HOUR` | `300` | New PCs an hour in all |

### 6. HTTPS in front, then test with a PC

Proxy `names.example.org` to `127.0.0.1:8200` the same way you did for the hub, but without WebSockets. A certificate can take up to a minute, so let the proxy wait a few minutes for an answer (in nginx, that's `proxy_read_timeout 180s;`). `https://names.example.org/health` should answer `{"ok": true, "version": 4}`, which only tells you the service is up and which version it is.

Then, on a PC with Starglance:

1. Go to **Settings → Agent → Other devices** and switch on **Show on other devices**. Then set **Secure connection** to **My own name service…** and type `https://names.example.org`.
2. Choose **Pair a device**. **Secure connection** should say *Getting this PC's secure name…* and then *On, at https://…home.example.net:8742*, and the service should log `Names: issued a certificate for … (letsencrypt-staging)`. Your phone will warn you, because browsers don't trust staging certificates, and that's expected.
3. Set `NAMES_CAS=google,letsencrypt` with Google's key and `NAMES_EMAIL` in `names.env`, and run `docker compose up -d`.
4. On the test PC, set **Secure connection** to **Off** and then back to your service, and pair a device again. It gets a new name with a trusted certificate. Once Google has issued one, you can remove its key settings.

### What players do

With **Show on other devices** on, each player goes to **Settings → Agent → Other devices → Secure connection → My own name service…** and types your service's address, which has to start with `https://`. The PC gets its name from your service the next time they pair a device. When they switch, Starglance asks the old service to forget the PC and deletes the old name, key, and certificate, so devices that used the old secure address have to be paired again. If a player's router blocks names that point to home addresses, which is called DNS rebinding protection, they need to allow your zone wherever [the guide](https://www.starglance.app/guide/other-devices) says `home.starglance.net`.

### What it keeps

The service keeps each PC's random ID, a hash of its secret, its home network address (which is in public DNS anyway), its current certificate, and when it last heard from the PC. It forgets a PC that never gets a certificate after 7 days, and one it hasn't heard from in 180 days, along with its name. It only uses the address a request comes from to limit new PCs and new certificates, in memory, and doesn't store it. For the budget of new certificates it keeps when each was issued, and nothing about who asked. Names can only point to private addresses (10/8, 172.16/12, 192.168/16, 100.64/10). A PC gets a new certificate once a day at most, unless the CA wants it replaced, and the service checks the CAs' renewal information daily. Anyone can register, and the CAs count certificates for the whole zone, so new certificates have a budget: a few a day from one address, and 60 an hour in all, which is what the first CA takes in an hour with room left for renewals. A PC that asks past it waits an hour. A PC may change its address 12 times an hour, and after a CA refuses, that PC waits 15 minutes (everyone waits an hour after ten refusals). None of this keeps a PC that has a certificate from renewing it.

Back up the `names-data` volume, which has the ACME accounts and the list of PCs. If you lose the PCs, they register again by themselves, but with new names.

To update it, run `docker compose pull && docker compose up -d`. The name service comes in every hub image but doesn't change nearly as often as the hub, so it has its own version, which is the `version` that `/health` gives you and the one in the first line of its log. If a release's `hub/starglance_hub/names/__init__.py` has the same `VERSION` as yours, all it has is newer libraries, and you can skip it. You can stay on one version with `HUB_VERSION`.

### Name service troubleshooting

- **"Name service: Set …", and it stops.** A required setting is missing. `Set NAMES_EMAIL` means you have Google in `NAMES_CAS` but no contact address.
- **"The DNS server didn't take the update".** The container can't reach `NAMES_DNS_SERVER` over TCP port 53. It could be the wrong address, BIND not listening there, or a firewall.
- **"The DNS server refused the update".** Either the key's name or secret doesn't match BIND's, or the zone's `update-policy` doesn't grant it `zonesub A TXT`. Try step 3 with the same key.
- **"google couldn't issue … needs an external account binding".** Set Google's account key. If it was already used by an account whose data folder is gone, make a new one.
- **Certificates fail the DNS check.** Run the `dig` checks in step 2 from outside the server. It's usually because the NS target's A record is proxied or port 53 is closed.
- **Players see "Can't reach the name service."** Check the address they typed, and make sure `/health` answers from outside.
- **Players' Secure connection says their router won't look up the name.** That's their router's DNS rebinding protection, which is covered above.

## Project services and their off switches

Your hub doesn't need anything we run. These are the services Starglance can contact besides the game and your hub, and how to switch each one off. [PRIVACY.md](../PRIVACY.md) has the details.

- **The project's name service** (`names.starglance.app`) is only used once a player pairs a device with *Show on other devices*. Each player can set **Settings → Agent → Other devices → Secure connection** to **Off** or to your own service. If it's off, devices pair over plain HTTP and can only watch.
- **GitHub** is asked for the latest version when the agent starts and every 6 hours, and for the list of releases if the player chose the Beta channel. Players can switch that off with **Settings → Agent → Updates → Check for new versions**. Updates are only downloaded when a player clicks **Update** or has switched on **Update automatically**, which is off by default. They only come from this project's releases, at an address fixed in the app.
- **The hub image** comes from `ghcr.io`, or you can build it from your checkout with `docker compose up -d --build`. You can build the exe from source too ([docs/RELEASING.md](../docs/RELEASING.md#building-the-exe-yourself)), but your own unsigned build still updates to the official release if someone clicks **Update**.
- **Discord** is only used if your admins set it up.
- **FleetYards** is only contacted by the hub once an admin enters the org's fleet. Ship models are only loaded in a browser where the person said yes, and admins can switch them off for the fleet page.

## Troubleshooting

**If it says `sqlite3.OperationalError: unable to open database file` and keeps restarting,** the hub's own user (uid 10001) can't write to `/data`. That happens if you mounted a host folder there that root owns (`./data:/data`), or if an older setup made the volume as root. The image has fixed this by itself since 0.5.0, so update with `docker compose pull && docker compose up -d`. On an older image, or if `/data` is mounted read-only, run `sudo chown -R 10001:10001 <your data folder>`.

**If it says the database was last used by a newer version of the hub,** you're starting an older version than the one that last ran, usually after going back from a beta. The hub stops so it can't damage your data. Run the newer version again, or restore a backup from before you updated.

**If everyone gets "too many attempts" at once,** update the hub. Versions before 0.5.0 only trusted the proxy's forwarded address from 127.0.0.1. In Docker, the proxy's connections come from the Docker bridge, so every visitor shared one limit.

**If PCs can't connect through Cloudflare,** turn Bot Fight Mode off and make sure WebSockets are on.

## Trying it on your PC

```bash
HUB_DEV_LOGIN=1 uv run python -m starglance_hub
```

Open `http://127.0.0.1:8100`, sign in with any name, and create an invite under **Admin → Invites**. The first person to sign in becomes the admin. Then run this in another terminal, where `STARGLANCE_HOME` keeps the test apart from your real settings:

```bash
export STARGLANCE_HOME=/tmp/fleet-test
uv run python -m starglance link <invite link> --name "Test Pilot"
uv run python -m starglance run --replay --uplink     # recordings, sent to your test hub
```

This kind of sign-in doesn't work on an https hub.
