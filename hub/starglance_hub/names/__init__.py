"""The Starglance name service (spec decision 62): HTTPS on the home network, no setup.

A player's PC gets a name of its own, ``<pc id>.<zone>`` (``<zone>`` such as
``home.example.net``), which points at the PC's address on its home network, and a real
certificate for that name. *Show on other devices* then serves HTTPS, so a phone on the
same network gets the secure page (and everything a browser only offers there) with
nothing to install.

What it does, for each PC:

- **registers** it: a random id (the name's first label) and a secret that proves it later;
- keeps its **address** record: the agent sends its home-network address (private ranges
  only, so a name can never point at a public site), and the service writes it into the
  zone;
- gets its **certificate**: the PC makes its own key and sends a certificate request for
  its name; the service answers the CA's DNS check (an ACME DNS-01 challenge) in the zone
  and hands back the certificate. The key never leaves the PC, and the PC never talks to
  the CA;
- says when to **renew**: from the CA's renewal information (ARI), checked daily, so a
  certificate the CA will revoke is replaced in time.

The zone itself is served by an ordinary DNS server that accepts signed dynamic updates
(RFC 2136 with TSIG), such as BIND: this service only sends it updates. The CAs are tried
in order (Google Trust Services, then Let's Encrypt, by default).

Optional and off unless configured: it ships in the hub image so anyone can run their
own, and the agent can be pointed at it or switched off. Run it with
``python -m starglance_hub.names`` (deploy/README.md, "Name service").
"""

VERSION = 5
"""The name service's own version, raised only when the service itself changes.

It ships in every hub image, so each Starglance release is also a release of it; this
number says whether that release has anything new for a running name service (Spaceport
offers to update one only when it's higher). ``tests/hub/test_names_version.py`` fails
when the code changes without it.

- 1: the service as it shipped in 1.3.0.
- 2: a certificate is for the asking PC's name alone, checked on the request, the order
  and the certificate, and the zone takes a DNS check only at a PC's own name. Update a
  running name service to this one.
- 3: limits on new certificates (a day for one address, an hour in all, kept across
  restarts), on a PC's address changes, and a wait after a CA refused. Renewals never wait.
- 4: one visitor can't hold up everyone's certificates. A request a CA would refuse (any
  key but P-256, anything but the name) never reaches one; refusals count by address, so
  the wait for everyone takes many addresses; a renewal that's due waits only on that PC's
  own refusal; an IPv6 visitor is counted as their /56.
- 5: every error carries a code and its values beside the English (decision 331.1,
  ../errors.py), for an app in another language. Nothing else changed: no hurry to update.
"""
