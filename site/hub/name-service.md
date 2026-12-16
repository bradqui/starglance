---
description: "How to run your own Starglance name service with BIND and Docker, so players' PCs get a name and a real certificate for HTTPS on their home network."
---

# Running your own name service

*Show on other devices* can give phones and tablets an HTTPS page on a player's home network without the player setting anything up. To do that, each PC gets its own name, `<pc id>.<zone>`, which points to its home network address, and a real certificate for it. The PC makes its own key, and the **name service** gets the certificate from a certificate authority and hands it back. [Security](/security#the-name-service) explains how it's protected.

We run one, and Starglance uses it by default, but players can switch it off or use yours instead. This page shows you how to run your own, whether it's for your org or just for you. It's the same code we run, and it comes in the hub's image.

::: tip You don't need this for a hub
A hub doesn't need a name service, and a name service doesn't need a hub. You only need to run one if you'd rather your members' PCs didn't use the project's.
:::

## What you need

- **A server with Docker** that the internet can reach on **port 53** (UDP and TCP, for DNS) and **port 443** (for the service, behind HTTPS). Your hub's server is fine.
- **A domain for the names**, with a zone you can hand to your own DNS server, like `home.example.net`. Don't use the domain your hub is on. That way, a page served by a player's PC can never set cookies for your hub's domain. It also keeps the names from sharing Let's Encrypt's weekly limit, which is counted per domain.
- **A DNS server that takes signed dynamic updates** (RFC 2136 with TSIG), like BIND, Knot, or PowerDNS. The steps below use BIND 9.
- **An HTTPS address for the service** that players will type into Starglance, like `https://names.example.org`.
- **A Google Cloud project**, if you want certificates from Google Trust Services. This is optional, and you can use Let's Encrypt without it.

In the examples, the server is `203.0.113.10`, its DNS name is `ns1.example.net`, the zone is `home.example.net`, and the service is `names.example.org`. Replace them with your own.

## 1. The DNS server (BIND)

Install BIND, and make the key that the service will use to sign its updates:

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

In `/etc/bind/named.conf.options`, add `recursion no;` inside `options { ... }`, because this server should only answer for its own zone.

Create the zone file, `/var/lib/bind/home.example.net.zone`, with just the zone's own records. BIND adds the rest as updates arrive:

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

Then check it, start it, and open port 53:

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
If your DNS provider can proxy records, like Cloudflare does with the orange cloud, the A record for `ns1.example.net` has to be **DNS only** (the gray cloud). A proxied record answers with the provider's own addresses, and those don't serve your zone. You won't see an error anywhere, but names will never resolve and certificates will fail their DNS check.
:::

You can check it from anywhere, though it can take a few minutes:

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

The server should refuse to let the key do anything else, so this should answer `update failed: REFUSED`:

```bash
sudo nsupdate -k /etc/bind/starglance-names.key <<'EOF'
server 127.0.0.1
zone home.example.net
update add test.home.example.net 60 CNAME example.org.
send
EOF
```

Then clean up:

```bash
sudo nsupdate -k /etc/bind/starglance-names.key <<'EOF'
server 127.0.0.1
zone home.example.net
update delete test.home.example.net A
send
EOF
```

## 4. Google's account key (optional)

The service tries Google Trust Services first, because its terms allow getting certificates for other people and its limit is generous, at about 100 new certificates an hour per Google Cloud project. It needs a one-time key to register an account. Wait to make it until you're ready to start the service, because it only works once and expires after 7 days.

In [Google Cloud Shell](https://shell.cloud.google.com) (or with `gcloud` on your own machine), in the project you want to use:

```bash
gcloud services enable publicca.googleapis.com
gcloud publicca external-account-keys create
```

It prints a `keyId` and a `b64MacKey`, which go in `NAMES_GOOGLE_EAB_KID` and `NAMES_GOOGLE_EAB_HMAC` in step 5. The service registers its account the first time it asks Google for a certificate and keeps that account in its data folder, so you can remove both settings afterward. If you lose the data folder, make a new key.

If you only want to use Let's Encrypt, skip this step and set `NAMES_CAS=letsencrypt`.

## 5. Run the service

The service is in the hub's image, and you run it as its own container with `python -m starglance_hub.names`. Make a folder for it, with a copy of the key that the container's user (uid 10001) can read:

```bash
mkdir -p ~/starglance-names && cd ~/starglance-names
sudo install -m 0400 -o 10001 -g 10001 /etc/bind/starglance-names.key names.key
```

This is `names.env`. Start with Let's Encrypt's staging CA, so you can test without using up real certificates:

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

The log starts with `Name service for home.example.net (DNS 127.0.0.1, CAs letsencrypt-staging) on 127.0.0.1:8200`. If a setting is missing or wrong, the service stops right away and the log tells you which one.

::: details BIND on another server, or no host networking
Leave out `network_mode: host`, add `NAMES_BIND=0.0.0.0` to `names.env`, and add `ports: ["127.0.0.1:8200:8200"]` to the service. Then set `NAMES_DNS_SERVER` to the DNS server's address as the container reaches it, which can be an IP address or a host name the container can look up. If BIND is on the Docker host, that's the host's address on the Docker network, and BIND and your firewall have to accept TCP port 53 from there.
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

Address records only last 60 seconds, so when a PC's address changes, it takes effect quickly.

## 6. HTTPS in front

Proxy your service's address to `127.0.0.1:8200`, the same way you would for a hub. A certificate can take up to a minute, so let the proxy wait a few minutes for an answer.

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

`https://names.example.org/health` should answer `{"ok": true, "version": 1}`. That only tells you the service is up and which version it is. The next step tests DNS and the certificate authorities.

## 7. Test it with a PC, then go live

1. On a PC with Starglance, go to **Settings → Agent → Other devices** and switch on **Show on other devices**. Then set **Secure connection** to **My own name service…** and type `https://names.example.org`.
2. Choose **Pair a device**. **Secure connection** should say *Getting this PC's secure name…* and then *On, at https://…home.example.net:8742*. The service's log should say `Names: issued a certificate for … (letsencrypt-staging)`.
3. Browsers don't trust staging certificates, so your phone will warn you about it. That's expected, because you only need to know that one was issued.
4. Switch to real certificates. In `names.env`, set `NAMES_CAS=google,letsencrypt` with Google's key and `NAMES_EMAIL` (or `NAMES_CAS=letsencrypt`), and then run `docker compose up -d`.
5. On the test PC, set **Secure connection** to **Off** and then back to **My own name service…**, and pair a device again. It gets a new name with a trusted certificate, and the log says which authority issued it. Once Google has issued one, you can remove the Google key settings.

Then give your members the address, which is covered [below](#how-players-use-it).

## Limits

- **Google Trust Services** allows about 100 new certificates an hour per Google Cloud project.
- **Let's Encrypt** allows 50 new certificates a week per registered domain, and that counts all of `example.net` and not just the zone. If your zone gets on the [Public Suffix List](https://publicsuffix.org/), each PC's name counts by itself.
- **The service** gives a PC a new certificate once a day at most, unless the authority wants it replaced. If a PC asks again with the same key, it gets the same certificate back. Each one is renewed about two thirds of the way through its life, or sooner if the authority's renewal information says so, which the service checks daily.

If Google fails or is over its limit, the service tries the next authority in `NAMES_CAS`.

## What it keeps

The service keeps each PC's random ID, a hash of its secret, its home network address (which is in public DNS anyway), its current certificate, and when it last heard from the PC. That's all in `names.sqlite3` in the data folder, with the service's ACME account keys next to it in `acme/`. It only uses the address a request comes from for the limit on new PCs, and only in memory. It forgets a PC that never gets a certificate after 7 days, and one it hasn't heard from in 180 days, along with its name. You should tell your members this, the way [PRIVACY.md](https://github.com/bradqui/starglance/blob/main/PRIVACY.md) does for ours.

## Backups and updates

Back up the `names-data` volume, which has the ACME accounts and the list of PCs. If you lose Google's account, you'll have to make a new key. If you lose the PCs, they'll register again by themselves the next time they check in, but they'll get new names and their devices will have to be paired again.

To update it, run `docker compose pull && docker compose up -d`, the same as for a hub. The name service comes in every hub image but doesn't change nearly as often, so it has its own version, which is the `version` that `/health` gives you. If a release has the same version as yours, all it has is newer libraries, and you can skip it.

## How players use it

With **Show on other devices** on, members go to **Settings → Agent → Other devices → Secure connection → My own name service…** and type your service's address. It has to start with `https://`.

- Starglance gets the PC's name from your service the next time they pair a device.
- When they switch services, Starglance asks the old one to forget the PC and deletes the old name, key, and certificate. Devices that used the old secure address have to be paired again, because that address is gone.
- If a player's router refuses names that point to home addresses, which is called DNS rebinding protection, they need to allow **your** zone, `home.example.net`, wherever [the guide](/guide/other-devices#a-tablet-or-another-pc-at-home) says `home.starglance.net`.

## Troubleshooting

`docker compose logs names` tells you what went wrong with each request.

- **"Name service: Set …" and it stops.** A required setting is missing, and the line says which one. `Set NAMES_EMAIL` means you have Google in `NAMES_CAS` but no contact address.
- **"The DNS server didn't take the update".** The container can't reach the DNS server. Check `NAMES_DNS_SERVER`, make sure BIND is listening there, and make sure TCP port 53 is open from the container.
- **"The DNS server refused the update".** It's either the key or the policy. The key's name and secret have to match BIND's, and the zone's `update-policy` has to grant it `zonesub A TXT`. Try step 3 with the same key.
- **"google couldn't issue" … "needs an external account binding".** Google's account key isn't set, or it was already used by an account you've since lost. Make a new one (step 4).
- **Certificates fail their DNS check.** The internet can't reach the zone. Run the `dig` checks in step 2 from outside your server. It's usually because the name server's A record is proxied (Cloudflare's orange cloud) or port 53 is closed.
- **Players see "Can't reach the name service."** Check the address they typed, and make sure `https://names.example.org/health` answers from outside.
- **Players' Secure connection says their router won't look up the name.** That's their router's DNS rebinding protection, and [How players use it](#how-players-use-it) explains how to fix it.
