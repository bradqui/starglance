---
description: "Run your own Starglance name service, which gives players' PCs a name and a real certificate for HTTPS on their home network, with BIND and Docker."
---

# Running your own name service

*Show on other devices* can give phones and tablets an HTTPS page on a player's home network, with nothing for the player to set up. For that, each PC gets a name of its own, `<pc id>.<zone>`, pointing at its home-network address, and a real certificate for it. The PC makes its own key; the **name service** gets the certificate from a certificate authority and hands it back. ([How it's secured](/security#the-name-service).)

The project runs one, and Starglance uses it by default. It's optional: players can switch it off, or point Starglance at yours. This page is how to run your own, for your org or just for yourself. It's the same code the project runs, from the hub's image.

::: tip Not required for a hub
A hub doesn't need a name service, and a name service doesn't need a hub. Run one only if you'd rather your members' PCs didn't use the project's.
:::

## What you need

- **A server with Docker**, reachable from the internet on **port 53** (UDP and TCP, for DNS) and **443** (the service, behind HTTPS). Your hub's server will do.
- **A domain for the names**, with a zone you can hand to your own DNS server, like `home.example.net`. Use a domain of its own, not the one your hub is on: a page served by a player's PC is then never on your hub's domain, so it can't set cookies for it. (It also keeps Let's Encrypt's weekly limit, counted per domain, to the names.)
- **A DNS server that takes signed dynamic updates** (RFC 2136 with TSIG): BIND, Knot or PowerDNS. The steps below use BIND 9.
- **An HTTPS address for the service** that players will type into Starglance, like `https://names.example.org`.
- **Optional, a Google Cloud project**, for certificates from Google Trust Services. Without one, use Let's Encrypt alone.

In the examples, the server is `203.0.113.10`, its DNS name `ns1.example.net`, the zone `home.example.net`, and the service `names.example.org`. Use your own.

## 1. The DNS server (BIND)

Install BIND and make the key the service will sign its updates with:

```bash
sudo apt install bind9 bind9-dnsutils
sudo tsig-keygen -a hmac-sha256 starglance-names | sudo tee /etc/bind/starglance-names.key >/dev/null
sudo chown root:bind /etc/bind/starglance-names.key
sudo chmod 640 /etc/bind/starglance-names.key
```

Add the zone to `/etc/bind/named.conf.local`. The `update-policy` line lets that key change **only** address (A) and text (TXT) records inside this zone, which is all the service needs:

```
include "/etc/bind/starglance-names.key";
zone "home.example.net" {
    type master;
    file "/var/lib/bind/home.example.net.zone";
    update-policy { grant starglance-names zonesub A TXT; };
    allow-transfer { none; };
};
```

In `/etc/bind/named.conf.options`, add `recursion no;` inside `options { ... }`: this server only answers for its own zone.

Create the zone file, `/var/lib/bind/home.example.net.zone`, with just the zone's own records; BIND adds the rest as updates arrive:

```
$TTL 300
@   IN SOA ns1.example.net. hostmaster.example.net. (
        1        ; serial (BIND raises it with each update)
        3600     ; refresh
        600      ; retry
        1209600  ; expire
        60 )     ; how long "no such name" is remembered
    IN NS ns1.example.net.
```

Then check and start it, and open port 53:

```bash
sudo chown bind:bind /var/lib/bind/home.example.net.zone
sudo named-checkconf
sudo named-checkzone home.example.net /var/lib/bind/home.example.net.zone
sudo systemctl restart named
sudo ufw allow 53     # or your firewall's equivalent: UDP and TCP
```

## 2. Hand the zone to your DNS server

At the DNS provider for `example.net`, add two records:

| Name | Type | Value |
|---|---|---|
| `ns1.example.net` | A | `203.0.113.10` (your server) |
| `home.example.net` | NS | `ns1.example.net` |

::: warning The name server's record must be "DNS only"
If your DNS provider can proxy records (Cloudflare's orange cloud), the A record for `ns1.example.net` must be **DNS only** (gray cloud). A proxied record answers with the provider's own addresses, which don't serve your zone, and the hand-over fails without an error anywhere: names simply never resolve, and certificates fail their DNS check.
:::

Check it from anywhere (it can take a few minutes):

```bash
dig +short ns1.example.net           # 203.0.113.10: your server, not your provider's
dig +short NS home.example.net       # ns1.example.net.
dig +trace SOA home.example.net      # the last answer comes from ns1.example.net
```

## 3. Try a signed update

On the server, with the key, add a test name, look it up, and remove it:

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

The key should be refused anything else. This answers `update failed: REFUSED`:

```bash
sudo nsupdate -k /etc/bind/starglance-names.key <<'EOF'
server 127.0.0.1
zone home.example.net
update add test.home.example.net 60 CNAME example.org.
send
EOF
```

And clean up:

```bash
sudo nsupdate -k /etc/bind/starglance-names.key <<'EOF'
server 127.0.0.1
zone home.example.net
update delete test.home.example.net A
send
EOF
```

## 4. Google's account key (optional)

Google Trust Services' terms allow certificates obtained on behalf of others, and its limit is generous (about 100 new certificates an hour per Google Cloud project), so the service tries it first. It needs a one-time key to register an account. Make it when you're ready to start the service: it can be used once, and expires after 7 days if it isn't used.

In [Google Cloud Shell](https://shell.cloud.google.com) (or with `gcloud` on your own machine), in the project you want to use:

```bash
gcloud services enable publicca.googleapis.com
gcloud publicca external-account-keys create
```

It prints a `keyId` and a `b64MacKey`: they go in `NAMES_GOOGLE_EAB_KID` and `NAMES_GOOGLE_EAB_HMAC` (step 5). The service registers its account the first time it asks Google for a certificate, and keeps that account (in its data folder) from then on, so the two settings can be removed afterwards. If you lose the data folder, make a new key.

Skip this step to use Let's Encrypt alone (`NAMES_CAS=letsencrypt`).

## 5. Run the service

The service is in the hub's image: run it as a container of its own, with `python -m starglance_hub.names`. Make a folder for it, with a copy of the key the container's user (uid 10001) can read:

```bash
mkdir -p ~/starglance-names && cd ~/starglance-names
sudo install -m 0400 -o 10001 -g 10001 /etc/bind/starglance-names.key names.key
```

`names.env` (start with Let's Encrypt's staging CA, to test without using up real certificates):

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
    healthcheck:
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
docker compose pull
docker compose up -d
docker compose logs names
curl -s http://127.0.0.1:8200/health     # {"ok": true, "version": 1}
```

The log starts with `Name service for home.example.net (DNS 127.0.0.1, CAs letsencrypt-staging) on 127.0.0.1:8200`. A setting that's missing or wrong stops it at once, with a line saying which.

::: details BIND on another server, or no host networking
Leave out `network_mode: host`, and add `NAMES_BIND=0.0.0.0` to `names.env` and `ports: ["127.0.0.1:8200:8200"]` to the service. `NAMES_DNS_SERVER` is then the DNS server's IP address as the container reaches it (for BIND on the Docker host, the host's address on the Docker network, and BIND and your firewall must accept TCP port 53 from there). It must be an IP address, not a host name.
:::

### Every setting

| Setting | Default | What it is |
|---|---|---|
| `NAMES_ZONE` | (required) | The zone PCs get names in, like `home.example.net` |
| `NAMES_DNS_SERVER` | (required) | The DNS server that takes the updates: an IP address or a host name the container can look up, with `:port` if it isn't 53. Updates go over TCP |
| `NAMES_TSIG_KEY_FILE` | | The key file `tsig-keygen` wrote. Or, instead: |
| `NAMES_TSIG_NAME`, `NAMES_TSIG_SECRET` | | The key's name and secret (base64) |
| `NAMES_TSIG_ALGORITHM` | `hmac-sha256` | With `NAMES_TSIG_NAME` (a key file names its own) |
| `NAMES_CAS` | `google,letsencrypt` | Certificate authorities, in the order to try: `google`, `google-staging`, `letsencrypt`, `letsencrypt-staging`, or an ACME directory's `https://` address |
| `NAMES_GOOGLE_EAB_KID`, `NAMES_GOOGLE_EAB_HMAC` | | Google's account key (step 4), only until the account is registered. Used for `google-staging` too |
| `NAMES_EMAIL` | | A contact address for the certificate authorities. **Required** when `NAMES_CAS` includes Google |
| `NAMES_DATA_DIR` | `data` | Where it keeps its database and ACME accounts. In Docker set it to `/data` (the volume): the default is a folder inside the container, lost when it's replaced |
| `NAMES_BIND` | `127.0.0.1` | The address it listens on |
| `NAMES_PORT` | `8200` | The port it listens on |
| `NAMES_CLIENT_IP` | `forwarded` | How it tells visitors apart for its limits, as the hub's `HUB_CLIENT_IP`: `forwarded` (the address your proxy adds), `cloudflare` (only if nothing but Cloudflare can reach it), or `peer` (no proxy) |
| `NAMES_REGISTER_PER_HOUR` | `10` | New PCs an hour from one address |
| `NAMES_REGISTER_TOTAL_PER_HOUR` | `300` | New PCs an hour in all |

Address records live for 60 seconds, so a PC's new address takes effect quickly.

## 6. HTTPS in front

Proxy your service's address to `127.0.0.1:8200`, as for a hub. A certificate takes a few seconds to a minute, so allow the proxy to wait up to a few minutes for an answer.

::: code-group

```txt [Caddy]
names.example.org {
    reverse_proxy 127.0.0.1:8200
}
```

```nginx [nginx]
server {
    server_name names.example.org;
    listen 443 ssl;   # plus your certificate lines (certbot adds them)
    location / {
        proxy_pass http://127.0.0.1:8200;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_read_timeout 180s;
    }
}
```

:::

`https://names.example.org/health` should answer `{"ok": true, "version": 1}`. That only says the service is up, and its version: the test below checks DNS and the certificate authorities.

## 7. Test it with a PC, then go live

1. On a PC with Starglance: **Settings → Agent → Other devices**, switch on **Show on other devices**, then set **Secure connection** to **My own name service…** and type `https://names.example.org`.
2. Choose **Pair a device**. **Secure connection** says *Getting this PC's secure name…*, then *On: https://…home.example.net:8742*. The service's log says `Names: issued a certificate for … (letsencrypt-staging)`.
3. A staging certificate isn't trusted by browsers, so a phone warns about it: that's expected. What matters is that it was issued.
4. Switch to real certificates: in `names.env`, set `NAMES_CAS=google,letsencrypt` with Google's key and `NAMES_EMAIL` (or `NAMES_CAS=letsencrypt`), then `docker compose up -d`.
5. On the test PC, set **Secure connection** to **Off**, then back to **My own name service…**, and pair a device again. It gets a fresh name with a trusted certificate, and the log says which authority issued it. Remove the Google key settings once Google has issued one.

Then tell your members the address (below).

## Limits

- **Google Trust Services:** about 100 new certificates an hour per Google Cloud project.
- **Let's Encrypt:** 50 new certificates a week per registered domain (all of `example.net`, not just the zone), until your zone is on the [Public Suffix List](https://publicsuffix.org/), when each PC's name counts on its own.
- **The service:** a PC gets a new certificate at most once a day unless the authority wants it replaced, and asking again with the same key returns the same certificate. Each certificate is renewed about two thirds of the way through its life, or sooner if the authority's renewal information says so (checked daily).

If Google fails or is over its limit, the service tries the next authority in `NAMES_CAS`.

## What it keeps

Each PC's random id, a hash of its secret, its home-network address (which is in public DNS anyway), its current certificate, and when it was last heard from, in `names.sqlite3` in the data folder; its ACME account keys are in `acme/` beside it. The address a request comes from is used only for the limit on new PCs, in memory. A PC that never gets a certificate is forgotten after 7 days, and one not heard from in 180 days is forgotten along with its name. Tell your members this, as [PRIVACY.md](https://github.com/bradqui/starglance/blob/main/PRIVACY.md) does for the project's.

## Backups and updates

Back up the `names-data` volume: it has the ACME accounts (losing Google's means making a new account key) and the PCs. If the PCs are lost, they register again by themselves the next time they check in, with new names, and their devices pair again.

To update: `docker compose pull && docker compose up -d`, as for a hub. The name service comes in every hub image but changes far less often, so it has a version of its own: the `version` that `/health` gives, raised only when the service itself changes. A release with the same version as yours brings it nothing but newer libraries, and you can leave it where it is.

## How players use it

Members choose your service in Starglance: **Settings → Agent → Other devices** (with **Show on other devices** on), **Secure connection → My own name service…**, and type its `https://` address. Only `https://` addresses are accepted.

- Starglance gets the PC's name from your service the next time they pair a device.
- Switching services asks the old one to forget the PC at once, and deletes the PC's old name, key and certificate. Devices paired over the old secure address pair again, since their saved address was the old name.
- If a player's router refuses names that point at home addresses (DNS rebinding protection), they allow **your** zone, `home.example.net`, where the guide says `home.starglance.net`: [Second screens, tablets and phones](/guide/other-devices#a-tablet-or-another-pc-at-home).

## Troubleshooting

`docker compose logs names` says what went wrong with each request.

- **"Name service: Set …" and it stops.** A required setting is missing: the line says which. `Set NAMES_EMAIL` means Google is in `NAMES_CAS` without a contact address.
- **"The DNS server didn't take the update".** The container can't reach the DNS server: check `NAMES_DNS_SERVER`, that BIND listens there, and that TCP port 53 is open from the container.
- **"The DNS server refused the update".** The key or the policy: the key's name and secret must match BIND's, and the zone's `update-policy` must grant it `zonesub A TXT`. Try step 3 with the same key.
- **"google couldn't issue" … "needs an external account binding".** Google's account key isn't set, or was used already by an account that's since been lost: make a new one (step 4).
- **Certificates fail their DNS check.** The zone isn't reachable from the internet: run the `dig` checks in step 2 from outside your server. The usual cause is the name server's A record being proxied (Cloudflare's orange cloud), or port 53 closed.
- **Players see "Can't reach the name service."** Check the address they typed, and that `https://names.example.org/health` answers from outside.
- **Players' Secure connection says their router won't look up the name.** Their router's DNS rebinding protection: see [How players use it](#how-players-use-it).
