# The fleet hub: the web UI (built here) plus the Python server.
# Build from the repo root:  docker build -f hub/Dockerfile -t starglance-hub .
# deploy/docker-compose.yml does this for you.

# Base images pinned by digest (Dependabot updates them).
FROM node:24-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
# Exactly what the lockfile says, and no package's install script runs.
RUN npm ci --ignore-scripts --no-audit --no-fund
# What's new (decision 274.1): the page carries its version's section of the changelog, read
# from the agent's version line (a beta's is stamped there and in the hub's, alike), or the
# notes the release publishes, which the Release workflow writes to release-notes.md
# (decision 277.1; the [s] copies it only where it's there, so any other build works as before).
COPY CHANGELOG.md release-note[s].md /
COPY agent/starglance/__init__.py /agent/starglance/__init__.py
COPY web/ ./
RUN npm run build

# uv, to read the lockfile below: a tool for the build, so it isn't in the finished image.
FROM ghcr.io/astral-sh/uv:0.13.12@sha256:9a080616fc96583cc7014041433121eec66b0e00d255a25b4d9ba81397716fbb AS uv

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/hub:/app/shared \
    HUB_BIND=0.0.0.0 \
    HUB_DATA_DIR=/data \
    HUB_WEB_DIR=/app/web
WORKDIR /app

# Dependencies pinned by uv.lock (the same versions the tests ran with), with their hashes.
# uv reads the lockfile, and comes from its own image, pinned by digest above.
COPY pyproject.toml uv.lock ./
RUN --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    uv export --frozen --no-dev --extra names --no-emit-project -o /tmp/requirements.txt \
    && pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

COPY shared/ shared/
COPY hub/starglance_hub/ hub/starglance_hub/
COPY --from=web /web/dist/ web/

# The hub runs as this user; the entrypoint starts as root only to hand it /data (a
# host folder mounted there is usually root's), then drops to it.
RUN groupadd --system --gid 10001 hub && useradd --system --uid 10001 --gid hub hub \
    && mkdir -p /data && chown hub:hub /data
COPY hub/entrypoint.sh /usr/local/bin/starglance-entrypoint
# (Line endings: a Windows checkout may have given the script CRLFs, which sh can't run.)
RUN sed -i 's/\r$//' /usr/local/bin/starglance-entrypoint \
    && chmod 755 /usr/local/bin/starglance-entrypoint
VOLUME /data
EXPOSE 8100

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/api/health', timeout=4)"

ENTRYPOINT ["starglance-entrypoint"]
CMD ["python", "-m", "starglance_hub"]
