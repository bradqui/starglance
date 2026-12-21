#!/bin/sh
# Update the hub to the latest Stable release's own image (deploy/README.md, "Updating").
#
# Every release names the image it was approved with in a file of the release,
# hub-image.txt, by its digest. A tag in a registry (latest, 1.5.0) can be moved to another
# image later; a digest can't, and a published release can't be changed. So this asks the
# release which image is its own, pulls exactly that one, and calls it "latest" on this
# server only, where docker-compose.yml looks for it. Nothing is restarted when the hub
# already runs that image.
#
# Not for betas (HUB_VERSION=beta) or a pinned version: those follow their tag, with
# `docker compose pull && docker compose up -d`.
set -eu
cd "$(dirname "$0")"

name="ghcr.io/bradqui/starglance-hub"
from="https://github.com/bradqui/starglance/releases/latest/download/hub-image.txt"

image=$(curl -fsSL "$from" | head -n 1 | tr -d ' \r\n')
if ! printf '%s\n' "$image" | grep -Eq "^$name@sha256:[0-9a-f]{64}\$"; then
  echo "update.sh: $from doesn't name a hub image. Nothing was changed." >&2
  exit 1
fi

docker pull -q "$image" > /dev/null
docker tag "$image" "$name:latest"
docker compose up -d
