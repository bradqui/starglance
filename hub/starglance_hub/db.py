"""SQLite storage: members, sign-in, linked PCs, invites, wings, ops, API keys and the event log.

Live telemetry is never stored here; it lives in memory (``fleet.py``). Calls are
synchronous: each is a single indexed statement on a local file, well under a
millisecond, so they run on the event loop directly.

Every secret is stored as a SHA-256 hash only: sessions, PC tokens, invite and
pairing codes, API keys. Discord tokens (only for members who connect Discord)
are kept so the org role can be re-checked.

Schema changes are numbered migrations (``MIGRATIONS``), tracked with SQLite's
``user_version``: add a new entry at the end, never edit an old one.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from .errors import Coded
from .vault import Vault


class NoAdminLeft(Coded, ValueError):
    """A change to the ranks that would leave no active admin (``Database.save_ranks``):
    the sentence with its code (decision 331.1)."""


MIGRATIONS: list[str] = [
    # 1: accounts owned by the hub; Discord optional
    """
    CREATE TABLE members (
        id              TEXT PRIMARY KEY,
        name            TEXT NOT NULL,
        avatar          TEXT,
        role            TEXT NOT NULL DEFAULT 'member',  -- member | officer | admin
        active          INTEGER NOT NULL DEFAULT 1,      -- 0: suspended (lost the Discord role)
        created_at      INTEGER NOT NULL,
        discord_id      TEXT UNIQUE,
        discord_access  TEXT,
        discord_refresh TEXT,
        discord_expires INTEGER,
        discord_checked INTEGER
    );
    CREATE TABLE sessions (
        id_hash     TEXT PRIMARY KEY,
        member_id   TEXT NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        created_at  INTEGER NOT NULL,
        expires_at  INTEGER NOT NULL
    );
    CREATE TABLE agents (
        id          INTEGER PRIMARY KEY,
        member_id   TEXT NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        token_hash  TEXT NOT NULL UNIQUE,
        machine     TEXT NOT NULL,
        created_at  INTEGER NOT NULL,
        last_seen   INTEGER,
        revoked     INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE invites (
        id          INTEGER PRIMARY KEY,
        code_hash   TEXT NOT NULL UNIQUE,
        role        TEXT NOT NULL DEFAULT 'member',
        note        TEXT,
        created_by  TEXT,                                -- member id, "setup" or "api:<key id>"
        created_at  INTEGER NOT NULL,
        expires_at  INTEGER,                             -- NULL: never
        max_uses    INTEGER,                             -- NULL: unlimited
        uses        INTEGER NOT NULL DEFAULT 0,
        revoked     INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE pair_codes (                            -- short codes typed on another device
        code        TEXT PRIMARY KEY,
        kind        TEXT NOT NULL,                       -- link: an agent shows it
                                                         -- signin: a signed-in browser shows it
        secret_hash TEXT,                                -- link: the agent's polling secret
        machine     TEXT,
        member_id   TEXT REFERENCES members(id) ON DELETE CASCADE,
        created_at  INTEGER NOT NULL,
        expires_at  INTEGER NOT NULL
    );
    CREATE TABLE login_links (                           -- one-time sign-in links the agent opens
        token_hash  TEXT PRIMARY KEY,
        member_id   TEXT NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        expires_at  INTEGER NOT NULL
    );
    CREATE TABLE api_keys (
        id          INTEGER PRIMARY KEY,
        key_hash    TEXT NOT NULL UNIQUE,
        name        TEXT NOT NULL,
        scopes      TEXT NOT NULL,                       -- space-separated: read invites
        created_by  TEXT,
        created_at  INTEGER NOT NULL,
        last_used   INTEGER
    );
    CREATE TABLE events (
        id          INTEGER PRIMARY KEY,
        member_id   TEXT NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        t           INTEGER NOT NULL,
        kind        TEXT NOT NULL,
        data        TEXT NOT NULL
    );
    CREATE INDEX events_t ON events(t);
    CREATE TABLE settings (
        key   TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    """,
    # 2: signed-in devices you can see and sign out (Account page)
    """
    ALTER TABLE sessions ADD COLUMN label TEXT;      -- "Safari on iPhone", from the User-Agent
    ALTER TABLE sessions ADD COLUMN how TEXT;        -- invite | code | link | discord | dev
    ALTER TABLE sessions ADD COLUMN last_seen INTEGER;
    """,
    # 3: problem reports members send to the admins (docs/REPORTS.md)
    """
    CREATE TABLE reports (
        id          INTEGER PRIMARY KEY,
        member_id   TEXT NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        machine     TEXT,                                -- the PC it came from
        created_at  INTEGER NOT NULL,
        status      TEXT NOT NULL DEFAULT 'new',         -- new | forwarded | not_a_bug
        summary     TEXT NOT NULL,                       -- JSON, from the report's report.json
        size        INTEGER NOT NULL,
        zip         BLOB NOT NULL
    );
    CREATE INDEX reports_member ON reports(member_id, created_at);
    CREATE INDEX reports_created ON reports(created_at);
    """,
    # 4: wings (spec decision 32): standing squadrons with a lead; a member flies with one
    """
    CREATE TABLE wings (
        id          INTEGER PRIMARY KEY,
        kind        TEXT NOT NULL DEFAULT 'standing',    -- standing | pickup (op wings later)
        name        TEXT NOT NULL,
        tag         TEXT NOT NULL,                       -- 2 to 4 capitals or digits
        colour      TEXT NOT NULL,                       -- one of WING_COLOURS
        description TEXT,
        voice       TEXT,                                -- https link to its voice channel
        lead_id     TEXT REFERENCES members(id) ON DELETE SET NULL,
        created_by  TEXT,
        created_at  INTEGER NOT NULL
    );
    CREATE TABLE wing_members (
        wing_id     INTEGER NOT NULL REFERENCES wings(id) ON DELETE CASCADE,
        member_id   TEXT NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        state       TEXT NOT NULL DEFAULT 'member',      -- member | asked (asked to join)
        since       INTEGER NOT NULL,
        PRIMARY KEY (wing_id, member_id)
    );
    CREATE INDEX wing_members_member ON wing_members(member_id);
    -- Which of their wings a member flies with; NULL: the one they joined first.
    ALTER TABLE members ADD COLUMN flying_with INTEGER REFERENCES wings(id) ON DELETE SET NULL;
    """,
    # 5: ops (spec decision 36): planned with wings and slots, signed up for, run by a commander
    """
    CREATE TABLE ops (
        id           INTEGER PRIMARY KEY,
        title        TEXT NOT NULL,
        kind         TEXT NOT NULL,                      -- cargo | mining | ... (ops.KINDS)
        starts_at    INTEGER NOT NULL,                   -- ms, UTC
        length_min   INTEGER NOT NULL,                   -- planned length
        meeting      TEXT,                               -- the meeting point
        region       TEXT,                               -- server region (ops.REGIONS)
        notes        TEXT,
        audience     TEXT NOT NULL DEFAULT '[]',         -- JSON standing wing ids; []: everyone
        everyone_at  INTEGER,                            -- with an audience: everyone from then
        state        TEXT NOT NULL DEFAULT 'draft',      -- draft posted live ended cancelled
        commander_id TEXT REFERENCES members(id) ON DELETE SET NULL,
        created_by   TEXT,
        created_at   INTEGER NOT NULL,
        posted_at    INTEGER,
        started_at   INTEGER,
        ended_at     INTEGER,
        reminded_at  INTEGER                             -- the 30-minute reminder went out
    );
    CREATE INDEX ops_starts ON ops(starts_at);
    CREATE TABLE op_wings (
        id           INTEGER PRIMARY KEY,
        op_id        INTEGER NOT NULL REFERENCES ops(id) ON DELETE CASCADE,
        position     INTEGER NOT NULL,
        name         TEXT NOT NULL,
        tag          TEXT NOT NULL,
        colour       TEXT NOT NULL,
        lead_id      TEXT REFERENCES members(id) ON DELETE SET NULL,
        standing_id  INTEGER REFERENCES wings(id) ON DELETE SET NULL
    );
    CREATE TABLE op_slots (
        id           INTEGER PRIMARY KEY,
        op_id        INTEGER NOT NULL REFERENCES ops(id) ON DELETE CASCADE,
        wing_id      INTEGER NOT NULL REFERENCES op_wings(id) ON DELETE CASCADE,
        parent_id    INTEGER REFERENCES op_slots(id) ON DELETE CASCADE,  -- crew: the ship's slot
        position     INTEGER NOT NULL,
        role         TEXT NOT NULL,
        ship_kind    TEXT NOT NULL,                      -- model | any | foot | crew
        ship         TEXT,                               -- the model asked for
        count        INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE op_signups (
        op_id        INTEGER NOT NULL REFERENCES ops(id) ON DELETE CASCADE,
        member_id    TEXT NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        slot_id      INTEGER REFERENCES op_slots(id) ON DELETE SET NULL,
        answer       TEXT NOT NULL,                      -- going | maybe | cant
        ship         TEXT,
        note         TEXT,
        waitlist     INTEGER NOT NULL DEFAULT 0,
        at           INTEGER NOT NULL,
        PRIMARY KEY (op_id, member_id)
    );
    -- Events from the hub itself (ops), for integrations; members' own are in events.
    CREATE TABLE hub_events (
        id           INTEGER PRIMARY KEY,
        t            INTEGER NOT NULL,
        kind         TEXT NOT NULL,
        data         TEXT NOT NULL
    );
    CREATE INDEX hub_events_t ON hub_events(t);
    """,
    # 6: a member's FleetYards username, to match the fleet's ships to them (decision 38)
    """
    ALTER TABLE members ADD COLUMN fleetyards TEXT;
    """,
    # 7: ready checks (decision 39): when one was called and by whom; each player's answer
    """
    ALTER TABLE ops ADD COLUMN ready_check_at INTEGER;
    ALTER TABLE ops ADD COLUMN ready_check_by TEXT;
    ALTER TABLE op_signups ADD COLUMN ready_at INTEGER;
    """,
    # 8: after-action reports (decision 40): who flew an op, written up when it ends
    """
    CREATE TABLE op_crew (                               -- sampled every minute while live
        op_id        INTEGER NOT NULL REFERENCES ops(id) ON DELETE CASCADE,
        member_id    TEXT NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        minutes      INTEGER NOT NULL DEFAULT 0,         -- in game, during the op
        ships        TEXT NOT NULL DEFAULT '[]',         -- JSON: the ships they flew, in order
        earned_first INTEGER,                            -- session aUEC earned (if shared)
        earned_last  INTEGER,
        PRIMARY KEY (op_id, member_id)
    );
    CREATE TABLE op_reports (                            -- kept until deleted
        op_id        INTEGER PRIMARY KEY REFERENCES ops(id) ON DELETE CASCADE,
        created_at   INTEGER NOT NULL,
        data         TEXT NOT NULL
    );
    """,
    # 9: the org's own ranks (decision 41), each giving one permission level
    """
    CREATE TABLE ranks (
        id           INTEGER PRIMARY KEY,
        position     INTEGER NOT NULL,                   -- 0 is the highest
        name         TEXT NOT NULL,
        short        TEXT NOT NULL,                      -- 2 to 4 capitals or digits
        level        TEXT NOT NULL DEFAULT 'member',     -- member | officer | admin
        starting     INTEGER NOT NULL DEFAULT 0          -- new members get it (one rank)
    );
    ALTER TABLE members ADD COLUMN rank_id INTEGER REFERENCES ranks(id) ON DELETE SET NULL;
    """,
    # 10: an op's deputy (decision 42), who can do everything its commander can
    """
    ALTER TABLE ops ADD COLUMN deputy_id TEXT REFERENCES members(id) ON DELETE SET NULL;
    """,
    # 11: bringing a wing (decision 43): a team's places held for its wing, the wing's members
    # invited; and an op's reserve (signing up without a slot), on unless switched off
    """
    ALTER TABLE ops ADD COLUMN reserve INTEGER NOT NULL DEFAULT 1;
    ALTER TABLE op_wings ADD COLUMN held_until INTEGER;  -- the wing's members only until then
    CREATE TABLE op_invites (
        op_id        INTEGER NOT NULL REFERENCES ops(id) ON DELETE CASCADE,
        member_id    TEXT NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        wing_id      INTEGER REFERENCES op_wings(id) ON DELETE SET NULL,  -- the team
        by_id        TEXT,
        at           INTEGER NOT NULL,
        PRIMARY KEY (op_id, member_id)
    );
    """,
    # 12: a live op's phase (decision 44): forming (gathering, ready checks), then running;
    # and when each change happened, for the report's timeline
    """
    ALTER TABLE ops ADD COLUMN phase TEXT;                 -- forming | running, while live
    ALTER TABLE ops ADD COLUMN phases TEXT NOT NULL DEFAULT '[]';  -- JSON [{t, phase, by}]
    UPDATE ops SET phase = 'running' WHERE state = 'live';
    """,
    # 13: team objectives (decision 45): each team's numbered queue, ticked done with a note
    """
    CREATE TABLE op_objectives (
        id           INTEGER PRIMARY KEY,
        op_id        INTEGER NOT NULL REFERENCES ops(id) ON DELETE CASCADE,
        wing_id      INTEGER NOT NULL REFERENCES op_wings(id) ON DELETE CASCADE,  -- the team
        position     INTEGER NOT NULL,
        text         TEXT NOT NULL,
        done_at      INTEGER,
        done_by      TEXT,                                -- member id
        note         TEXT,
        added_by     TEXT
    );
    CREATE INDEX op_objectives_op ON op_objectives(op_id);
    """,
    # 14: live ops (decision 47): which live op each member is on, asking to join one, and
    # declining an invite
    """
    CREATE TABLE op_on (
        member_id    TEXT PRIMARY KEY REFERENCES members(id) ON DELETE CASCADE,
        op_id        INTEGER NOT NULL REFERENCES ops(id) ON DELETE CASCADE,
        at           INTEGER NOT NULL
    );
    CREATE TABLE op_requests (
        op_id        INTEGER NOT NULL REFERENCES ops(id) ON DELETE CASCADE,
        member_id    TEXT NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        wing_id      INTEGER REFERENCES op_wings(id) ON DELETE SET NULL,  -- the team, or any
        note         TEXT,
        at           INTEGER NOT NULL,
        PRIMARY KEY (op_id, member_id)
    );
    ALTER TABLE op_invites ADD COLUMN declined_at INTEGER;
    """,
    # 15: objectives that tick themselves (decision 49): the rule, JSON {"kind", "value"}
    """
    ALTER TABLE op_objectives ADD COLUMN auto TEXT;
    """,
    # 16: an admin's suspension, apart from the Discord role (which only sets `active`), and
    # how many Discord re-checks in a row couldn't get an answer
    """
    ALTER TABLE members ADD COLUMN suspended INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE members ADD COLUMN discord_failures INTEGER NOT NULL DEFAULT 0;
    UPDATE members SET suspended = 1 WHERE active = 0;
    """,
    # 17: a PC that left the fleet (or was unlinked) no longer keeps its name: only PCs
    # still linked have one, for telling them apart
    """
    UPDATE agents SET machine = 'PC' WHERE revoked = 1;
    """,
    # 18: prep (decision 104): what each person gets ready before an op, for everyone in it, a
    # team or a slot; and each person's own answer: done, or can't with why (no row: not yet).
    # IF NOT EXISTS: tests rewind user_version on a migrated database to run 17 again
    """
    CREATE TABLE IF NOT EXISTS op_prep (
        id           INTEGER PRIMARY KEY,
        op_id        INTEGER NOT NULL REFERENCES ops(id) ON DELETE CASCADE,
        wing_id      INTEGER REFERENCES op_wings(id) ON DELETE CASCADE,  -- null: everyone
        slot_id      INTEGER REFERENCES op_slots(id) ON DELETE CASCADE,  -- null: the team
        position     INTEGER NOT NULL,
        text         TEXT NOT NULL,
        auto         TEXT,                                -- JSON {"kind", "value"}: the game's
        added_by     TEXT
    );
    CREATE INDEX IF NOT EXISTS op_prep_op ON op_prep(op_id);
    CREATE TABLE IF NOT EXISTS op_prep_answers (
        item_id      INTEGER NOT NULL REFERENCES op_prep(id) ON DELETE CASCADE,
        member_id    TEXT NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        state        TEXT NOT NULL,                       -- done | cant
        reason       TEXT,                                -- why not (cant)
        at           INTEGER NOT NULL,
        ack_by       TEXT,                                -- who acknowledged a cant
        ack_at       INTEGER,
        PRIMARY KEY (item_id, member_id)
    );
    """,
    # 19: members' own layouts and themes (looks.py), a copy from each PC whose owner said so,
    # and members whose look an admin took off the fleet's pages
    """
    CREATE TABLE IF NOT EXISTS looks (
        agent_id     INTEGER PRIMARY KEY REFERENCES agents(id) ON DELETE CASCADE,
        member_id    TEXT NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        level        TEXT NOT NULL,                       -- me | fleet | save
        look         BLOB NOT NULL,                       -- compressed JSON
        at           INTEGER NOT NULL
    );
    CREATE INDEX IF NOT EXISTS looks_member ON looks(member_id);
    CREATE TABLE IF NOT EXISTS looks_hidden (
        member_id    TEXT PRIMARY KEY REFERENCES members(id) ON DELETE CASCADE
    );
    """,
]

SESSION_DAYS = 30
DEVICE_SESSION_DAYS = 1
"""A session opened by a link that a paired device asked its PC for (decision 269.9)."""
DEVICE_LINK = "d."
"""How such a link's token starts. The whole token is what's hashed and kept, so the mark
can't be taken off a link: without it, it's a token this hub never made."""
SESSION_ID_LEN = 16
PAIR_CODE_TTL_S = 600
LOGIN_LINK_TTL_S = 120
# No 0/O, 1/I/L: codes are read off one screen and typed on another.
CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
# Permission levels, lowest first (spec decision 32). An org's own ranks come later and each
# gives one of these; what officers may do is the admin's choice, feature by feature.
ROLES = ("member", "officer", "admin")
API_SCOPES = ("read", "invites")
OFFICER_CAN = {
    "ops": "Plan ops and name their commanders",
    "wings": "Start, change, and close standing wings",
    "wing_members": "Add and remove members of any wing",
}
"""What an admin can let officers do (Admin -> Settings); admins can always do all of it."""
OFFICER_CAN_DEFAULT = ("ops", "wings", "wing_members")
PICKUP_STARTERS = ("admins", "officers", "members")
"""Who may start a pick-up wing (Admin -> Settings): admins; admins and officers; anyone."""
WING_KINDS = ("standing", "pickup")
WING_COLOURS = ("cyan", "blue", "violet", "pink", "orange", "amber", "green")
"""Wing colours are names; each page theme draws them (--wing-<name>)."""


def now_ms() -> int:
    return int(time.time() * 1000)


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


SHORT_CODE_LEN = 8
"""Typed codes (sign in another device, link a PC): 31^8, about 2^40 (decision 50)."""


def new_short_code() -> str:
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(SHORT_CODE_LEN))
    half = SHORT_CODE_LEN // 2
    return f"{raw[:half]}-{raw[half:]}"


def normalize_code(code: str) -> str:
    raw = "".join(ch for ch in code.upper() if ch.isalnum())
    half = SHORT_CODE_LEN // 2
    return f"{raw[:half]}-{raw[half:]}" if len(raw) == SHORT_CODE_LEN else code.strip().upper()


def clean_name(name: str) -> str:
    """A display name: printable, single line, at most 32 characters."""
    name = " ".join("".join(ch for ch in str(name) if ch.isprintable()).split())
    return name[:32]


@dataclass
class Member:
    id: str
    name: str
    avatar: str | None
    role: str
    active: int
    created_at: int
    discord_id: str | None = None
    discord_access: str | None = None
    discord_refresh: str | None = None
    discord_unreadable: bool = False
    """Tokens are stored but can't be read: sealed with a key the hub no longer has
    (vault.py). Not a column. The role check treats it as Discord refusing the token."""
    discord_expires: int | None = None
    discord_checked: int | None = None
    flying_with: int | None = None
    fleetyards: str | None = None
    rank_id: int | None = None
    suspended: int = 0
    """An admin suspended them: only an admin brings them back (not Discord)."""
    discord_failures: int = 0

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_officer(self) -> bool:
        """An officer or an admin: admins can do everything officers can."""
        return self.role in ("officer", "admin")

    def public(self) -> dict:
        return {"id": self.id, "name": self.name, "avatar": self.avatar, "rank": self.rank_id}

    def account(self) -> dict:
        return {
            **self.public(),
            "role": self.role,
            "active": bool(self.active),
            "discord": self.discord_id is not None,
            "fleetyards": self.fleetyards,
            "created_at": self.created_at,
        }


@dataclass
class Agent:
    id: int
    member_id: str
    machine: str
    created_at: int
    last_seen: int | None
    revoked: bool


@dataclass
class Invite:
    id: int
    role: str
    note: str | None
    created_by: str | None
    created_at: int
    expires_at: int | None
    max_uses: int | None
    uses: int
    revoked: bool

    @property
    def usable(self) -> bool:
        return (
            not self.revoked
            and (self.expires_at is None or self.expires_at > now_ms())
            and (self.max_uses is None or self.uses < self.max_uses)
        )

    def public(self) -> dict:
        return {
            "id": self.id,
            "role": self.role,
            "note": self.note,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "max_uses": self.max_uses,
            "uses": self.uses,
            "usable": self.usable,
        }


class Database:
    def __init__(self, path: Path | str) -> None:
        self.vault = Vault(None)
        """Seals members' Discord tokens. The hub gives it the key, if it has one."""
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        try:
            self.conn = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
            self.conn.execute("PRAGMA user_version").fetchone()
        except sqlite3.OperationalError as exc:
            uid = getattr(os, "getuid", lambda: None)()
            who = f" (uid {uid})" if uid is not None else ""
            raise SystemExit(
                f"Can't open the database {path}: {exc}. Its folder must exist and be "
                f"writable by the user the hub runs as{who}. "
                "In Docker the image fixes this on start; with a host folder mounted at "
                "/data, check it isn't read-only (deploy/README.md, Troubleshooting)."
            ) from exc
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.migrate()
        self.forget_gone_pcs()

    def migrate(self) -> int:
        """Bring the schema up to date. Returns the version it's at. A database from a newer
        version is left alone: this one doesn't know what that version changed, and writing to
        it could spoil it."""
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            self.conn.close()
            raise SystemExit(
                f"This database was last used by a newer version of the hub (it's at version "
                f"{version}, and this one knows up to {len(MIGRATIONS)}). Nothing was changed. "
                "Run that newer version or a later one, or restore a backup from before the "
                "update (deploy/README.md, Troubleshooting)."
            )
        for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
            self.conn.executescript(f"BEGIN;\n{script}\nPRAGMA user_version = {number};\nCOMMIT;")
        return len(MIGRATIONS)

    def close(self) -> None:
        self.conn.close()

    def _one(self, sql: str, *args) -> sqlite3.Row | None:
        return self.conn.execute(sql, args).fetchone()

    # -- members

    def name_taken(self, name: str, *, but: str | None = None) -> bool:
        """Whether another member has this display name, upper and lower case alike."""
        row = self._one(
            "SELECT id FROM members WHERE lower(name)=lower(?) AND id IS NOT ?",
            clean_name(name),
            but,
        )
        return row is not None

    def free_name(self, name: str) -> str:
        """The name, or with a number after it if someone has it already: a new member
        never arrives under a name that's taken (an admin's, say)."""
        name = clean_name(name) or "Pilot"
        if not self.name_taken(name):
            return name
        for n in range(2, 1000):
            tail = f" {n}"
            numbered = name[: 32 - len(tail)].rstrip() + tail
            if not self.name_taken(numbered):
                return numbered
        return name[:23] + " " + secrets.token_hex(4)

    def new_member(self, name: str, *, role: str = "member", avatar: str | None = None) -> Member:
        mid = "m_" + secrets.token_hex(8)
        self.conn.execute(
            "INSERT INTO members (id, name, avatar, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                mid,
                self.free_name(name),
                avatar,
                role if role in ROLES else "member",
                now_ms(),
            ),
        )
        start = self._one("SELECT id, level FROM ranks WHERE starting=1")
        if start is not None and start["level"] == (role if role in ROLES else "member"):
            self.conn.execute("UPDATE members SET rank_id=? WHERE id=?", (start["id"], mid))
        member = self.member(mid)
        assert member is not None
        return member

    def _member(self, row) -> Member:
        """A member as the hub uses them: Discord tokens opened (vault.py)."""
        data = dict(row)
        for field in ("discord_access", "discord_refresh"):
            data[field], ok = self.vault.open(data.get(field))
            if not ok:
                data["discord_unreadable"] = True
        return Member(**data)

    def seal_discord_tokens(self) -> int:
        """Encrypt every Discord token still stored as it is (a hub that just got its
        key). How many members that was."""
        if not self.vault.on:
            return 0
        rows = self.conn.execute(
            "SELECT id, discord_access, discord_refresh FROM members "
            "WHERE discord_access IS NOT NULL OR discord_refresh IS NOT NULL"
        ).fetchall()
        done = 0
        for row in rows:
            sealed = [
                self.vault.seal(row["discord_access"]),
                self.vault.seal(row["discord_refresh"]),
            ]
            if sealed != [row["discord_access"], row["discord_refresh"]]:
                self.conn.execute(
                    "UPDATE members SET discord_access=?, discord_refresh=? WHERE id=?",
                    (*sealed, row["id"]),
                )
                done += 1
        if done:
            # Gone from the file too, not only from the rows: what was there as it was
            # would otherwise sit in the file's free pages.
            self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            self.conn.execute("VACUUM")
        return done

    def discord_token_counts(self) -> dict[str, int]:
        """Members with Discord tokens stored: as they are, sealed, and sealed with a key
        this hub doesn't have."""
        rows = self.conn.execute(
            "SELECT discord_refresh FROM members WHERE discord_refresh IS NOT NULL"
        ).fetchall()
        stored = [r[0] for r in rows]
        sealed = [s for s in stored if self.vault.sealed(s)]
        return {
            "plain": len(stored) - len(sealed),
            "sealed": len(sealed),
            "unreadable": sum(1 for s in sealed if not self.vault.open(s)[1]),
        }

    def member(self, member_id: str) -> Member | None:
        row = self._one("SELECT * FROM members WHERE id=?", member_id)
        return self._member(row) if row else None

    def member_by_discord(self, discord_id: str) -> Member | None:
        row = self._one("SELECT * FROM members WHERE discord_id=?", discord_id)
        return self._member(row) if row else None

    def members(self) -> list[Member]:
        rows = self.conn.execute("SELECT * FROM members ORDER BY name COLLATE NOCASE").fetchall()
        return [self._member(r) for r in rows]

    def admin_count(self) -> int:
        return self._one("SELECT COUNT(*) FROM members WHERE role='admin' AND active=1")[0]

    def rename(self, member_id: str, name: str) -> None:
        self.conn.execute("UPDATE members SET name=? WHERE id=?", (clean_name(name), member_id))

    def set_fleetyards(self, member_id: str, username: str | None) -> None:
        self.conn.execute("UPDATE members SET fleetyards=? WHERE id=?", (username, member_id))

    def set_role(self, member_id: str, role: str) -> None:
        """A permission level set directly: a rank (which would say otherwise) is cleared."""
        self.conn.execute("UPDATE members SET role=?, rank_id=NULL WHERE id=?", (role, member_id))

    # -- ranks (decision 41)

    def ranks(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT r.*, (SELECT COUNT(*) FROM members m WHERE m.rank_id = r.id AND m.active = 1) "
            "AS members FROM ranks r ORDER BY position, id"
        )
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "short": r["short"],
                "level": r["level"],
                "starting": bool(r["starting"]),
                "members": r["members"],
            }
            for r in rows
        ]

    def set_rank(self, member_id: str, rank_id: int | None) -> None:
        """Give a member a rank, and the permission level it carries."""
        if rank_id is None:
            self.conn.execute("UPDATE members SET rank_id=NULL WHERE id=?", (member_id,))
            return
        self.conn.execute(
            "UPDATE members SET rank_id=?, role=(SELECT level FROM ranks WHERE id=?) WHERE id=?",
            (rank_id, rank_id, member_id),
        )

    def save_ranks(self, ranks: list[dict]) -> None:
        """Replace the ladder: ``key`` is an existing rank's id as text (kept, its members
        with it) or new; ranks left out are removed (their members keep their level). Every
        member's level follows their rank. Raises NoAdminLeft (a ValueError), changing
        nothing, if no active admin would be left."""
        self.conn.execute("BEGIN")
        try:
            keep = []
            for i, r in enumerate(ranks):
                row = (i, r["name"], r["short"], r["level"], int(bool(r.get("starting"))))
                key = str(r.get("key") or "")
                if key.isdigit() and self._one("SELECT 1 FROM ranks WHERE id=?", int(key)):
                    self.conn.execute(
                        "UPDATE ranks SET position=?, name=?, short=?, level=?, starting=? "
                        "WHERE id=?",
                        (*row, int(key)),
                    )
                    keep.append(int(key))
                else:
                    cur = self.conn.execute(
                        "INSERT INTO ranks (position, name, short, level, starting) "
                        "VALUES (?, ?, ?, ?, ?)",
                        row,
                    )
                    keep.append(cur.lastrowid)
            marks = ",".join("?" * len(keep)) or "NULL"
            self.conn.execute(f"DELETE FROM ranks WHERE id NOT IN ({marks})", keep)
            self.conn.execute(
                "UPDATE members SET role=(SELECT level FROM ranks WHERE id=members.rank_id) "
                "WHERE rank_id IS NOT NULL"
            )
            if self.admin_count() < 1:
                raise NoAdminLeft("That would leave the fleet without an admin.", "admin.none_left")
            self.conn.execute("COMMIT")
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise

    def set_active(self, member_id: str, active: bool) -> None:
        """Membership by the Discord role. A member an admin suspended stays inactive."""
        self.conn.execute(
            "UPDATE members SET active=? WHERE id=? AND (suspended=0 OR ?=0)",
            (int(active), member_id, int(active)),
        )

    def set_suspended(self, member_id: str, suspended: bool) -> None:
        """An admin suspends (or lets back) a member."""
        self.conn.execute(
            "UPDATE members SET suspended=?, active=? WHERE id=?",
            (int(suspended), int(not suspended), member_id),
        )

    def discord_failed(self, member_id: str) -> int:
        """One more re-check that couldn't get an answer: how many in a row now."""
        self.conn.execute(
            "UPDATE members SET discord_failures = discord_failures + 1, discord_checked=? "
            "WHERE id=?",
            (now_ms(), member_id),
        )
        row = self._one("SELECT discord_failures FROM members WHERE id=?", member_id)
        return row["discord_failures"] if row else 0

    def delete_member(self, member_id: str) -> None:
        """Remove a member and everything about them (PCs, sessions, events)."""
        self.conn.execute("DELETE FROM members WHERE id=?", (member_id,))

    def set_discord(
        self,
        member_id: str,
        discord_id: str | None,
        *,
        access: str | None = None,
        refresh: str | None = None,
        expires: int | None = None,
        avatar: str | None = None,
    ) -> None:
        self.conn.execute(
            """UPDATE members SET discord_id=?, discord_access=?, discord_refresh=?,
                   discord_expires=?, discord_checked=?, avatar=COALESCE(?, avatar)
               WHERE id=?""",
            (
                discord_id,
                self.vault.seal(access),
                self.vault.seal(refresh),
                expires,
                now_ms() if discord_id else None,
                avatar,
                member_id,
            ),
        )

    def discord_checked(
        self,
        member_id: str,
        *,
        access: str | None = None,
        refresh: str | None = None,
        expires: int | None = None,
    ) -> None:
        self.conn.execute(
            """UPDATE members SET discord_checked=?, discord_failures=0,
                   discord_access=COALESCE(?, discord_access),
                   discord_refresh=COALESCE(?, discord_refresh),
                   discord_expires=COALESCE(?, discord_expires)
               WHERE id=?""",
            (now_ms(), self.vault.seal(access), self.vault.seal(refresh), expires, member_id),
        )

    # -- sessions (browser sign-in)

    def new_session(self, member_id: str, label: str | None = None, how: str | None = None) -> str:
        """``how``: invite | code | link | discord | dev, or ``device``: opened by a link a
        paired device asked its PC for, which lasts a day and can't do what would outlast
        it (decision 269.9; ``session_how``)."""
        sid = secrets.token_urlsafe(32)
        t = now_ms()
        days = DEVICE_SESSION_DAYS if how == "device" else SESSION_DAYS
        self.conn.execute(
            """INSERT INTO sessions (id_hash, member_id, created_at, expires_at, label, how,
                                     last_seen) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (sha256(sid), member_id, t, t + days * 86_400_000, label, how, t),
        )
        return sid

    def session_how(self, sid: str) -> str | None:
        """How this session was signed in (None: no such session, or it didn't say)."""
        row = self._one(
            "SELECT how FROM sessions WHERE id_hash=? AND expires_at > ?", sha256(sid), now_ms()
        )
        return row["how"] if row else None

    def touch_session(self, sid: str) -> None:
        """Note the device was used (at most every 5 minutes: it's for "last active")."""
        t = now_ms()
        self.conn.execute(
            "UPDATE sessions SET last_seen=? WHERE id_hash=? AND COALESCE(last_seen, 0) < ?",
            (t, sha256(sid), t - 300_000),
        )

    def member_sessions(self, member_id: str) -> list[dict]:
        """A member's signed-in devices. ``id`` is a prefix of the stored hash: enough to
        name one, useless for signing in."""
        rows = self.conn.execute(
            """SELECT id_hash, label, how, created_at, last_seen FROM sessions
               WHERE member_id=? AND expires_at > ?
               ORDER BY COALESCE(last_seen, created_at) DESC""",
            (member_id, now_ms()),
        ).fetchall()
        return [
            {
                "id": r["id_hash"][:SESSION_ID_LEN],
                "label": r["label"],
                "how": r["how"],
                "created_at": r["created_at"],
                "last_seen": r["last_seen"],
            }
            for r in rows
        ]

    def end_member_session(self, member_id: str, public_id: str) -> bool:
        if len(public_id) != SESSION_ID_LEN or not public_id.isalnum():
            return False
        cur = self.conn.execute(
            "DELETE FROM sessions WHERE member_id=? AND substr(id_hash, 1, ?)=?",
            (member_id, SESSION_ID_LEN, public_id),
        )
        return cur.rowcount > 0

    def end_other_sessions(self, member_id: str, keep_sid: str) -> int:
        cur = self.conn.execute(
            "DELETE FROM sessions WHERE member_id=? AND id_hash<>?", (member_id, sha256(keep_sid))
        )
        return cur.rowcount

    @staticmethod
    def session_public_id(sid: str) -> str:
        return sha256(sid)[:SESSION_ID_LEN] if sid else ""

    def session_member(self, sid: str) -> Member | None:
        row = self._one(
            """SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id
               WHERE s.id_hash=? AND s.expires_at > ?""",
            sha256(sid),
            now_ms(),
        )
        return self._member(row) if row else None

    def end_session(self, sid: str) -> None:
        self.conn.execute("DELETE FROM sessions WHERE id_hash=?", (sha256(sid),))

    def end_member_sessions(self, member_id: str) -> None:
        self.conn.execute("DELETE FROM sessions WHERE member_id=?", (member_id,))

    # -- agents (linked PCs)

    def new_agent(self, member_id: str, machine: str) -> tuple[Agent, str]:
        token = secrets.token_urlsafe(32)
        cur = self.conn.execute(
            "INSERT INTO agents (member_id, token_hash, machine, created_at) VALUES (?, ?, ?, ?)",
            (member_id, sha256(token), clean_name(machine) or "PC", now_ms()),
        )
        agent = self.agent(cur.lastrowid or 0)
        assert agent is not None
        return agent, token

    def agent(self, agent_id: int) -> Agent | None:
        row = self._one("SELECT * FROM agents WHERE id=?", agent_id)
        return _agent(row) if row else None

    def agent_by_token(self, token: str) -> Agent | None:
        row = self._one("SELECT * FROM agents WHERE token_hash=? AND revoked=0", sha256(token))
        return _agent(row) if row else None

    def spare_agents(self, member_id: str, keep: int) -> list[Agent]:
        """A member's linked PCs past the ``keep`` most recently seen (a PC never seen
        counts from when it was linked), the longest unseen first."""
        rows = self.conn.execute(
            "SELECT * FROM agents WHERE member_id=? AND revoked=0 "
            "ORDER BY COALESCE(last_seen, created_at) DESC, id DESC",
            (member_id,),
        ).fetchall()
        return [_agent(r) for r in reversed(rows[keep:])]

    def agents_of(self, member_id: str) -> list[Agent]:
        rows = self.conn.execute(
            "SELECT * FROM agents WHERE member_id=? AND revoked=0 ORDER BY created_at",
            (member_id,),
        ).fetchall()
        return [_agent(r) for r in rows]

    def agent_seen(self, agent_id: int) -> None:
        self.conn.execute("UPDATE agents SET last_seen=? WHERE id=?", (now_ms(), agent_id))

    def revoke_agent(self, agent_id: int, member_id: str | None = None) -> bool:
        # Its name goes with it: nothing is kept of a PC that left but that there was one.
        sql, args = "UPDATE agents SET revoked=1, machine='PC' WHERE id=?", [agent_id]
        if member_id is not None:
            sql += " AND member_id=?"
            args.append(member_id)
        done = self.conn.execute(sql, args).rowcount > 0
        if done:
            self.conn.execute("DELETE FROM looks WHERE agent_id=?", (agent_id,))
        self.forget_gone_pcs()
        return done

    # -- members' own layouts and themes (looks.py)

    def set_look(self, agent_id: int, member_id: str, level: str, look: bytes | None) -> int:
        """What this PC handed over, in place of what it did before (None: nothing any more).
        The PC heard from last is the one a member's look comes from."""
        self.conn.execute("DELETE FROM looks WHERE agent_id=?", (agent_id,))
        if look is None:
            return 0
        last = self.conn.execute("SELECT MAX(at) FROM looks").fetchone()[0] or 0
        at = max(now_ms(), last + 1)
        self.conn.execute(
            "INSERT INTO looks (agent_id, member_id, level, look, at) VALUES (?, ?, ?, ?, ?)",
            (agent_id, member_id, level, look, at),
        )
        return at

    def look(self, member_id: str) -> tuple[str, bytes, int] | None:
        row = self.conn.execute(
            "SELECT level, look, at FROM looks WHERE member_id=? ORDER BY at DESC LIMIT 1",
            (member_id,),
        ).fetchone()
        return (row[0], row[1], row[2]) if row else None

    def hide_look(self, member_id: str, hidden: bool) -> None:
        """An admin takes a member's look off the fleet's pages, or lets it back."""
        self.conn.execute("DELETE FROM looks_hidden WHERE member_id=?", (member_id,))
        if hidden:
            self.conn.execute("INSERT INTO looks_hidden (member_id) VALUES (?)", (member_id,))

    def hidden_looks(self) -> set[str]:
        return {r[0] for r in self.conn.execute("SELECT member_id FROM looks_hidden")}

    def forget_gone_pcs(self) -> int:
        """A problem report says which PC it came from only while that PC is linked: when
        the PC leaves, its name goes from the reports the hub holds too (decision 236.8).
        Also run when the database opens, for the ones that left before this."""
        return self.conn.execute(
            "UPDATE reports SET machine=NULL WHERE machine IS NOT NULL AND NOT EXISTS ("
            "SELECT 1 FROM agents a WHERE a.member_id=reports.member_id AND a.revoked=0 "
            "AND a.machine=reports.machine)"
        ).rowcount

    def member_last_seen(self) -> dict[str, int]:
        rows = self.conn.execute(
            "SELECT member_id, MAX(last_seen) FROM agents WHERE revoked=0 GROUP BY member_id"
        )
        return {r[0]: r[1] for r in rows if r[1]}

    def linked_member_ids(self) -> set[str]:
        rows = self.conn.execute("SELECT DISTINCT member_id FROM agents WHERE revoked=0")
        return {r[0] for r in rows}

    # -- invites

    def new_invite(
        self,
        *,
        role: str = "member",
        note: str | None = None,
        created_by: str | None = None,
        expires_in_s: int | None = 7 * 86400,
        max_uses: int | None = 1,
    ) -> tuple[Invite, str]:
        code = secrets.token_urlsafe(12)
        expires = now_ms() + expires_in_s * 1000 if expires_in_s else None
        cur = self.conn.execute(
            """INSERT INTO invites (code_hash, role, note, created_by, created_at, expires_at,
                                    max_uses) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                sha256(code),
                role if role in ROLES else "member",
                clean_name(note or "")[:80] or None,
                created_by,
                now_ms(),
                expires,
                max_uses,
            ),
        )
        invite = self.invite(cur.lastrowid or 0)
        assert invite is not None
        return invite, code

    def invite(self, invite_id: int) -> Invite | None:
        row = self._one("SELECT * FROM invites WHERE id=?", invite_id)
        return _invite(row) if row else None

    def invite_by_code(self, code: str) -> Invite | None:
        row = self._one("SELECT * FROM invites WHERE code_hash=?", sha256(code.strip()))
        return _invite(row) if row else None

    def invites(self) -> list[Invite]:
        rows = self.conn.execute(
            "SELECT * FROM invites WHERE revoked=0 AND IFNULL(created_by, '') != 'setup' "
            "ORDER BY created_at DESC LIMIT 100"
        ).fetchall()
        return [_invite(r) for r in rows]

    def use_invite(self, code: str) -> Invite | None:
        """Count one use, if the invite is still good. Returns it, or None."""
        invite = self.invite_by_code(code)
        if invite is None or not invite.usable:
            return None
        cur = self.conn.execute(
            "UPDATE invites SET uses = uses + 1 "
            "WHERE id=? AND (max_uses IS NULL OR uses < max_uses)",
            (invite.id,),
        )
        return invite if cur.rowcount else None

    def revoke_invite(self, invite_id: int) -> bool:
        cur = self.conn.execute("UPDATE invites SET revoked=1 WHERE id=?", (invite_id,))
        return cur.rowcount > 0

    def setup_invite(self) -> str | None:
        """While the hub has no admin: a fresh single-use admin invite (old ones revoked)."""
        self.conn.execute("UPDATE invites SET revoked=1 WHERE created_by='setup'")
        if self.admin_count():
            return None
        _invite, code = self.new_invite(
            role="admin", created_by="setup", note="First admin", expires_in_s=None, max_uses=1
        )
        return code

    # -- pairing codes (another device) and one-time sign-in links

    def _new_pair(self, kind: str, *, member_id=None, secret_hash=None, machine=None) -> str:
        t = now_ms()
        self.conn.execute("DELETE FROM pair_codes WHERE expires_at < ?", (t,))
        for _ in range(10):
            code = new_short_code()
            try:
                self.conn.execute(
                    "INSERT INTO pair_codes VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (code, kind, secret_hash, machine, member_id, t, t + PAIR_CODE_TTL_S * 1000),
                )
                return code
            except sqlite3.IntegrityError:
                continue
        raise RuntimeError("couldn't allocate a code")

    def new_link_code(self, machine: str) -> tuple[str, str]:
        """An agent wants linking: (code it shows, secret it polls with)."""
        secret = secrets.token_urlsafe(32)
        code = self._new_pair("link", secret_hash=sha256(secret), machine=clean_name(machine))
        return code, secret

    def link_code(self, code: str) -> sqlite3.Row | None:
        return self._one(
            "SELECT * FROM pair_codes WHERE code=? AND kind='link' AND expires_at > ?",
            normalize_code(code),
            now_ms(),
        )

    def confirm_link_code(self, code: str, member_id: str) -> bool:
        cur = self.conn.execute(
            """UPDATE pair_codes SET member_id=?
               WHERE code=? AND kind='link' AND expires_at > ? AND member_id IS NULL""",
            (member_id, normalize_code(code), now_ms()),
        )
        return cur.rowcount > 0

    def poll_link(self, secret: str) -> tuple[str, Agent | None, str | None]:
        """("pending" | "expired" | "linked", agent, token). The token is issued once."""
        row = self._one(
            "SELECT * FROM pair_codes WHERE secret_hash=? AND kind='link'", sha256(secret)
        )
        if row is None or row["expires_at"] < now_ms():
            return "expired", None, None
        if row["member_id"] is None:
            return "pending", None, None
        self.conn.execute("DELETE FROM pair_codes WHERE code=?", (row["code"],))
        agent, token = self.new_agent(row["member_id"], row["machine"] or "PC")
        return "linked", agent, token

    def new_pc_link(self, member_id: str) -> str:
        """A signed-in member's page hands this PC's app a one-time link (starglance://):
        the secret it redeems for the PC's key. A pair_codes row of kind "pc"."""
        secret = secrets.token_urlsafe(32)
        self._new_pair("pc", member_id=member_id, secret_hash=sha256(secret))
        return secret

    def pc_link(self, secret: str) -> Member | None:
        """Whose PC link this is, while it's unused and fresh (it stays usable)."""
        row = self._one(
            "SELECT * FROM pair_codes WHERE secret_hash=? AND kind='pc' AND expires_at > ?",
            sha256(secret),
            now_ms(),
        )
        return self.member(row["member_id"]) if row is not None else None

    def use_pc_link(self, secret: str, machine: str) -> tuple[Agent, str] | None:
        """Redeem a PC link, once: the new PC and its key."""
        member = self.pc_link(secret)
        if member is None:
            return None
        self.conn.execute(
            "DELETE FROM pair_codes WHERE secret_hash=? AND kind='pc'", (sha256(secret),)
        )
        return self.new_agent(member.id, clean_name(machine) or "PC")

    def new_signin_code(self, member_id: str) -> str:
        """A signed-in member adds a device: the code they type on it."""
        return self._new_pair("signin", member_id=member_id)

    def use_signin_code(self, code: str) -> Member | None:
        row = self._one(
            "SELECT * FROM pair_codes WHERE code=? AND kind='signin' AND expires_at > ?",
            normalize_code(code),
            now_ms(),
        )
        if row is None:
            return None
        self.conn.execute("DELETE FROM pair_codes WHERE code=?", (row["code"],))
        return self.member(row["member_id"])

    def new_login_link(self, member_id: str, *, device: bool = False) -> str:
        """``device``: a paired device asked the member's PC for it (``DEVICE_LINK``)."""
        token = (DEVICE_LINK if device else "") + secrets.token_urlsafe(32)
        self.conn.execute("DELETE FROM login_links WHERE expires_at < ?", (now_ms(),))
        self.conn.execute(
            "INSERT INTO login_links VALUES (?, ?, ?)",
            (sha256(token), member_id, now_ms() + LOGIN_LINK_TTL_S * 1000),
        )
        return token

    def use_login_link(self, token: str) -> Member | None:
        row = self._one(
            "SELECT * FROM login_links WHERE token_hash=? AND expires_at > ?",
            sha256(token),
            now_ms(),
        )
        if row is None:
            return None
        self.conn.execute("DELETE FROM login_links WHERE token_hash=?", (row["token_hash"],))
        return self.member(row["member_id"])

    # -- API keys (integrations: bots, scripts)

    def new_api_key(self, name: str, scopes: list[str], created_by: str) -> tuple[dict, str]:
        key = "ftk_" + secrets.token_urlsafe(32)
        scopes = [s for s in scopes if s in API_SCOPES] or ["read"]
        cur = self.conn.execute(
            "INSERT INTO api_keys (key_hash, name, scopes, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                sha256(key),
                clean_name(name) or "Integration",
                " ".join(scopes),
                created_by,
                now_ms(),
            ),
        )
        return self.api_key(cur.lastrowid or 0) or {}, key

    def api_key(self, key_id: int) -> dict | None:
        row = self._one("SELECT * FROM api_keys WHERE id=?", key_id)
        return _key(row) if row else None

    def api_keys(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM api_keys ORDER BY created_at").fetchall()
        return [_key(r) for r in rows]

    def api_key_by_secret(self, key: str) -> dict | None:
        row = self._one("SELECT * FROM api_keys WHERE key_hash=?", sha256(key))
        if row is None:
            return None
        self.conn.execute("UPDATE api_keys SET last_used=? WHERE id=?", (now_ms(), row["id"]))
        return _key(row)

    def delete_api_key(self, key_id: int) -> bool:
        return self.conn.execute("DELETE FROM api_keys WHERE id=?", (key_id,)).rowcount > 0

    # -- events

    def add_event(self, member_id: str, t: int, kind: str, data: dict) -> None:
        self.conn.execute(
            "INSERT INTO events (member_id, t, kind, data) VALUES (?, ?, ?, ?)",
            (member_id, t, kind, json.dumps(data, separators=(",", ":"))),
        )

    def recent_events(self, limit: int = 100, since: int | None = None) -> list[dict]:
        rows = self.conn.execute(
            "SELECT member_id, t, kind, data FROM events WHERE t > ? "
            "ORDER BY t DESC, id DESC LIMIT ?",
            (since or 0, limit),
        ).fetchall()
        return [
            {
                "member": r["member_id"],
                "t": r["t"],
                "kind": r["kind"],
                "data": json.loads(r["data"]),
            }
            for r in reversed(rows)
        ]

    def prune(self, retention_days: int, report_days: int = 30) -> int:
        cutoff = now_ms() - retention_days * 86_400_000
        n = self.conn.execute("DELETE FROM events WHERE t < ?", (cutoff,)).rowcount
        self.conn.execute("DELETE FROM hub_events WHERE t < ?", (cutoff,))
        self.conn.execute(
            "DELETE FROM reports WHERE created_at < ?", (now_ms() - report_days * 86_400_000,)
        )
        t = now_ms()
        self.conn.execute("DELETE FROM sessions WHERE expires_at < ?", (t,))
        self.conn.execute("DELETE FROM pair_codes WHERE expires_at < ?", (t,))
        self.conn.execute("DELETE FROM login_links WHERE expires_at < ?", (t,))
        return n

    # -- problem reports (reports.py): sent by members, read by admins

    def add_report(self, member_id: str, machine: str | None, summary: dict, data: bytes) -> int:
        cur = self.conn.execute(
            "INSERT INTO reports (member_id, machine, created_at, summary, size, zip) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (member_id, machine, now_ms(), json.dumps(summary), len(data), data),
        )
        return int(cur.lastrowid or 0)

    def reports_since(self, member_id: str, since: int) -> int:
        row = self._one(
            "SELECT COUNT(*) FROM reports WHERE member_id=? AND created_at >= ?", member_id, since
        )
        return int(row[0]) if row else 0

    def reports(self, member_id: str | None = None) -> list[dict]:
        """Newest first, without the files; one member's, or everyone's (admins)."""
        sql = (
            "SELECT r.id, r.member_id, m.name, r.machine, r.created_at, r.status, r.summary, "
            "r.size FROM reports r JOIN members m ON m.id = r.member_id"
        )
        args: tuple = ()
        if member_id is not None:
            sql += " WHERE r.member_id=?"
            args = (member_id,)
        rows = self.conn.execute(sql + " ORDER BY r.created_at DESC, r.id DESC", args)
        return [_report(row) for row in rows]

    def report(self, report_id: int) -> tuple[dict, bytes] | None:
        row = self._one(
            "SELECT r.id, r.member_id, m.name, r.machine, r.created_at, r.status, r.summary, "
            "r.size, r.zip FROM reports r JOIN members m ON m.id = r.member_id WHERE r.id=?",
            report_id,
        )
        return (_report(row), bytes(row["zip"])) if row else None

    def set_report_status(self, report_id: int, status: str) -> bool:
        cur = self.conn.execute("UPDATE reports SET status=? WHERE id=?", (status, report_id))
        return cur.rowcount > 0

    def delete_report(self, report_id: int, member_id: str | None = None) -> bool:
        if member_id is None:
            cur = self.conn.execute("DELETE FROM reports WHERE id=?", (report_id,))
        else:
            cur = self.conn.execute(
                "DELETE FROM reports WHERE id=? AND member_id=?", (report_id, member_id)
            )
        return cur.rowcount > 0

    def new_reports(self) -> int:
        row = self._one("SELECT COUNT(*) FROM reports WHERE status='new'")
        return int(row[0]) if row else 0

    # -- settings (changed by admins on the page)

    # -- wings

    def wings(self) -> list[dict]:
        """Every wing with its members and who asked to join (suspended members left out)."""
        out: dict[int, dict] = {}
        for row in self.conn.execute("SELECT * FROM wings ORDER BY name COLLATE NOCASE"):
            out[row["id"]] = {
                "id": row["id"],
                "kind": row["kind"],
                "name": row["name"],
                "tag": row["tag"],
                "colour": row["colour"],
                "description": row["description"],
                "voice": row["voice"],
                "lead": row["lead_id"],
                "created_at": row["created_at"],
                "members": [],
                "asked": [],
            }
        rows = self.conn.execute(
            "SELECT w.wing_id, w.member_id, w.state, m.name FROM wing_members w "
            "JOIN members m ON m.id = w.member_id WHERE m.active = 1 "
            "ORDER BY w.since, m.name COLLATE NOCASE"
        )
        for row in rows:
            wing = out.get(row["wing_id"])
            if wing is not None:
                key = "members" if row["state"] == "member" else "asked"
                wing[key].append({"id": row["member_id"], "name": row["name"]})
        # Credit (decision 43): the ops each wing was brought to and flew, last 30 days.
        credit = self.wing_credit(now_ms() - 30 * 86_400_000)
        for wing in out.values():
            wing["ops_30d"] = credit.get(wing["id"], 0)
        return list(out.values())

    def wing(self, wing_id: int) -> dict | None:
        return next((w for w in self.wings() if w["id"] == wing_id), None)

    def wing_taken(self, name: str, tag: str, but: int | None = None) -> str | None:
        """'name' or 'tag' if another wing already uses it (names in any case)."""
        for row in self.conn.execute("SELECT id, name, tag FROM wings"):
            if row["id"] == but:
                continue
            if row["name"].casefold() == name.casefold():
                return "name"
            if row["tag"] == tag:
                return "tag"
        return None

    def new_wing(self, fields: dict, created_by: str) -> int:
        cur = self.conn.execute(
            "INSERT INTO wings (kind, name, tag, colour, description, voice, lead_id, "
            "created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                fields.get("kind", "standing"),
                fields["name"],
                fields["tag"],
                fields["colour"],
                fields.get("description"),
                fields.get("voice"),
                fields.get("lead"),
                created_by,
                now_ms(),
            ),
        )
        wing_id = cur.lastrowid
        assert wing_id is not None
        if fields.get("lead"):
            self.set_wing_member(wing_id, fields["lead"], "member")
        return wing_id

    def update_wing(self, wing_id: int, fields: dict) -> None:
        columns = {
            "name": "name",
            "tag": "tag",
            "colour": "colour",
            "description": "description",
            "voice": "voice",
            "lead": "lead_id",
        }
        for key, column in columns.items():
            if key in fields:
                self.conn.execute(f"UPDATE wings SET {column}=? WHERE id=?", (fields[key], wing_id))
        if fields.get("lead"):
            self.set_wing_member(wing_id, fields["lead"], "member")

    def delete_wing(self, wing_id: int) -> bool:
        return self.conn.execute("DELETE FROM wings WHERE id=?", (wing_id,)).rowcount > 0

    def wing_state(self, wing_id: int, member_id: str) -> str | None:
        """member | asked | None."""
        row = self._one(
            "SELECT state FROM wing_members WHERE wing_id=? AND member_id=?", wing_id, member_id
        )
        return row[0] if row else None

    def set_wing_member(self, wing_id: int, member_id: str, state: str) -> None:
        """Add someone (``member``) or note that they asked to join (``asked``). Asking
        never demotes someone who's already in."""
        self.conn.execute(
            "INSERT INTO wing_members (wing_id, member_id, state, since) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(wing_id, member_id) DO UPDATE SET state=excluded.state, "
            "since=excluded.since WHERE wing_members.state <> 'member'",
            (wing_id, member_id, state, now_ms()),
        )

    def remove_wing_member(self, wing_id: int, member_id: str) -> bool:
        gone = self.conn.execute(
            "DELETE FROM wing_members WHERE wing_id=? AND member_id=?", (wing_id, member_id)
        ).rowcount
        if gone:
            self.conn.execute(
                "UPDATE wings SET lead_id=NULL WHERE id=? AND lead_id=?", (wing_id, member_id)
            )
            self.conn.execute(
                "UPDATE members SET flying_with=NULL WHERE id=? AND flying_with=?",
                (member_id, wing_id),
            )
        return gone > 0

    def set_flying_with(self, member_id: str, wing_id: int | None) -> None:
        self.conn.execute("UPDATE members SET flying_with=? WHERE id=?", (wing_id, member_id))

    def flying_wings(self) -> dict[str, int]:
        """member id -> the wing they fly with: the one they chose, else the first they
        joined."""
        out: dict[str, int] = {}
        rows = self.conn.execute(
            "SELECT w.member_id, w.wing_id, m.flying_with FROM wing_members w "
            "JOIN members m ON m.id = w.member_id WHERE w.state='member' ORDER BY w.since"
        )
        for row in rows:
            mid = row["member_id"]
            if mid not in out or row["flying_with"] == row["wing_id"]:
                out[mid] = row["wing_id"]
        return out

    # -- ops (ops.py has the rules; this is storage)

    def ops(self, since: int) -> list[dict]:
        """Ops still to come or running, and the ones that ended or were cancelled since
        ``since`` (ms), each whole: its wings, slots and sign-ups."""
        rows = self.conn.execute(
            "SELECT * FROM ops WHERE state IN ('draft', 'posted', 'live') "
            "OR COALESCE(ended_at, starts_at) >= ? ORDER BY starts_at, id",
            (since,),
        ).fetchall()
        return [self._op(r) for r in rows]

    def op(self, op_id: int) -> dict | None:
        row = self._one("SELECT * FROM ops WHERE id=?", op_id)
        return self._op(row) if row else None

    def _op(self, row: sqlite3.Row) -> dict:
        op_id = row["id"]
        wings = [
            {
                "id": w["id"],
                "name": w["name"],
                "tag": w["tag"],
                "colour": w["colour"],
                "lead": w["lead_id"],
                "standing": w["standing_id"],
                "held_until": w["held_until"],
            }
            for w in self.conn.execute(
                "SELECT * FROM op_wings WHERE op_id=? ORDER BY position, id", (op_id,)
            )
        ]
        invited = [
            {
                "member": i["member_id"],
                "name": i["name"],
                "wing": i["wing_id"],
                "by": i["by_id"],
                "at": i["at"],
                "declined_at": i["declined_at"],
            }
            for i in self.conn.execute(
                "SELECT i.*, m.name FROM op_invites i JOIN members m ON m.id = i.member_id "
                "WHERE i.op_id=? AND m.active=1 ORDER BY i.at, m.name COLLATE NOCASE",
                (op_id,),
            )
        ]
        slots = [
            {
                "id": s["id"],
                "wing": s["wing_id"],
                "parent": s["parent_id"],
                "role": s["role"],
                "ship_kind": s["ship_kind"],
                "ship": s["ship"],
                "count": s["count"],
            }
            for s in self.conn.execute(
                "SELECT * FROM op_slots WHERE op_id=? ORDER BY position, id", (op_id,)
            )
        ]
        signups = [
            {
                "member": s["member_id"],
                "name": s["name"],
                "slot": s["slot_id"],
                "answer": s["answer"],
                "ship": s["ship"],
                "note": s["note"],
                "waitlist": bool(s["waitlist"]),
                "at": s["at"],
                "ready_at": s["ready_at"],
            }
            for s in self.conn.execute(
                "SELECT s.*, m.name FROM op_signups s JOIN members m ON m.id = s.member_id "
                "WHERE s.op_id=? AND m.active=1 ORDER BY s.at",
                (op_id,),
            )
        ]
        return {
            "id": op_id,
            "title": row["title"],
            "kind": row["kind"],
            "starts_at": row["starts_at"],
            "length_min": row["length_min"],
            "meeting": row["meeting"],
            "region": row["region"],
            "notes": row["notes"],
            "audience": json.loads(row["audience"]),
            "everyone_at": row["everyone_at"],
            "state": row["state"],
            "phase": row["phase"] if row["state"] == "live" else None,
            "phases": json.loads(row["phases"]),
            "reserve": bool(row["reserve"]),
            "commander": row["commander_id"],
            "deputy": row["deputy_id"],
            "created_by": row["created_by"],
            "created_at": row["created_at"],
            "posted_at": row["posted_at"],
            "started_at": row["started_at"],
            "ended_at": row["ended_at"],
            "reminded_at": row["reminded_at"],
            "ready_check_at": row["ready_check_at"],
            "ready_check_by": row["ready_check_by"],
            "report": self.op_report(op_id),
            # Names of the people it mentions, for pages that don't have them on the roster.
            "names": self._names(
                [row["commander_id"], row["deputy_id"], row["ready_check_by"], row["created_by"]]
                + [w["lead"] for w in wings]
            ),
            "wings": wings,
            "slots": slots,
            "signups": signups,
            "invited": invited,
            "requests": [
                {
                    "member": r["member_id"],
                    "name": r["name"],
                    "wing": r["wing_id"],
                    "note": r["note"],
                    "at": r["at"],
                }
                for r in self.conn.execute(
                    "SELECT r.*, m.name FROM op_requests r JOIN members m ON m.id = r.member_id "
                    "WHERE r.op_id=? AND m.active=1 ORDER BY r.at",
                    (op_id,),
                )
            ],
            # Members of this op who are on another live op right now (decision 47).
            "away": [
                r["member_id"]
                for r in self.conn.execute(
                    "SELECT o.member_id FROM op_on o JOIN ops x ON x.id = o.op_id "
                    "WHERE o.op_id != ? AND x.state = 'live' AND (o.member_id IN "
                    "(SELECT member_id FROM op_signups WHERE op_id = ?) OR o.member_id IN "
                    "(SELECT commander_id FROM ops WHERE id = ? UNION SELECT deputy_id FROM ops "
                    "WHERE id = ?))",
                    (op_id, op_id, op_id, op_id),
                )
            ],
            "objectives": [
                {
                    "id": o["id"],
                    "wing": o["wing_id"],
                    "text": o["text"],
                    "done_at": o["done_at"],
                    "done_by": o["done_by"],
                    "note": o["note"],
                    "auto": json.loads(o["auto"]) if o["auto"] else None,
                }
                for o in self.conn.execute(
                    "SELECT * FROM op_objectives WHERE op_id=? ORDER BY wing_id, position, id",
                    (op_id,),
                )
            ],
            # Prep (decision 104): the lists, everyone's first, then each team's in order.
            "prep": [
                {
                    "id": p["id"],
                    "wing": p["wing_id"],
                    "slot": p["slot_id"],
                    "text": p["text"],
                    "auto": json.loads(p["auto"]) if p["auto"] else None,
                }
                for p in self.conn.execute(
                    "SELECT * FROM op_prep WHERE op_id=? "
                    "ORDER BY wing_id IS NOT NULL, wing_id, position, id",
                    (op_id,),
                )
            ],
            "prep_answers": [
                {
                    "item": a["item_id"],
                    "member": a["member_id"],
                    "state": a["state"],
                    "reason": a["reason"],
                    "at": a["at"],
                    "ack_by": a["ack_by"],
                    "ack_at": a["ack_at"],
                }
                for a in self.conn.execute(
                    "SELECT a.* FROM op_prep_answers a JOIN op_prep p ON p.id = a.item_id "
                    "WHERE p.op_id=? ORDER BY a.at",
                    (op_id,),
                )
            ],
        }

    # -- after-action reports (decision 40)

    def add_crew_minute(self, op_id: int, member_id: str, ship: str | None, earned) -> None:
        row = self._one(
            "SELECT ships, earned_first FROM op_crew WHERE op_id=? AND member_id=?",
            op_id,
            member_id,
        )
        # Each name once, in the order first seen, with its minutes (spec decision 95): a list
        # of every change filled up with a ship and the carrier it lands in, and lost the first
        # ones. A plain name is from before minutes were counted (an op live at the update):
        # its minutes stay unknown.
        ships = [
            s if isinstance(s, list) else [s, None]
            for s in (json.loads(row["ships"]) if row else [])
        ]
        if ship:
            kept = next((s for s in ships if s[0] == ship), None)
            if kept is not None:
                if kept[1] is not None:
                    kept[1] += 1
            elif len(ships) < 24:
                ships.append([ship, 1])
        first = row["earned_first"] if row and row["earned_first"] is not None else earned
        self.conn.execute(
            "INSERT INTO op_crew (op_id, member_id, minutes, ships, earned_first, earned_last) "
            "VALUES (?, ?, 1, ?, ?, ?) ON CONFLICT(op_id, member_id) DO UPDATE SET "
            "minutes=minutes+1, ships=excluded.ships, earned_first=excluded.earned_first, "
            "earned_last=COALESCE(excluded.earned_last, op_crew.earned_last)",
            (op_id, member_id, json.dumps(ships), first, earned),
        )

    def op_crew(self, op_id: int) -> list[dict]:
        return [
            {
                "member": r["member_id"],
                "name": r["name"],
                "minutes": r["minutes"],
                "ships": json.loads(r["ships"]),
                "earned": (r["earned_last"] - r["earned_first"])
                if r["earned_last"] is not None and r["earned_first"] is not None
                else None,
            }
            for r in self.conn.execute(
                "SELECT c.*, m.name FROM op_crew c JOIN members m ON m.id = c.member_id "
                "WHERE c.op_id=?",
                (op_id,),
            )
        ]

    def events_between(self, member_ids: list[str], t0: int, t1: int) -> list[dict]:
        if not member_ids:
            return []
        rows = self.conn.execute(
            f"SELECT member_id, t, kind, data FROM events WHERE t BETWEEN ? AND ? AND member_id "
            f"IN ({','.join('?' * len(member_ids))}) ORDER BY t, id",
            (t0, t1, *member_ids),
        )
        return [
            {
                "member": r["member_id"],
                "t": r["t"],
                "kind": r["kind"],
                "data": json.loads(r["data"]),
            }
            for r in rows
        ]

    def save_op_report(self, op_id: int, data: dict) -> None:
        self.conn.execute(
            "INSERT INTO op_reports (op_id, created_at, data) VALUES (?, ?, ?) "
            "ON CONFLICT(op_id) DO UPDATE SET data=excluded.data",
            (op_id, now_ms(), json.dumps(data)),
        )

    def op_report(self, op_id: int) -> dict | None:
        row = self._one("SELECT data FROM op_reports WHERE op_id=?", op_id)
        return json.loads(row[0]) if row else None

    def delete_op_report(self, op_id: int) -> bool:
        return self.conn.execute("DELETE FROM op_reports WHERE op_id=?", (op_id,)).rowcount > 0

    def reports_naming(self, member_id: str) -> list[tuple[int, dict]]:
        rows = self.conn.execute(
            "SELECT op_id, data FROM op_reports WHERE data LIKE ?", (f'%"{member_id}"%',)
        )
        return [(r["op_id"], json.loads(r["data"])) for r in rows]

    def past_ops(self, before: int, limit: int = 50) -> list[dict]:
        """Ops that ended with a report, latest first: for the list of past ops."""
        rows = self.conn.execute(
            "SELECT o.id FROM ops o JOIN op_reports r ON r.op_id = o.id "
            "WHERE COALESCE(o.ended_at, o.starts_at) < ? ORDER BY o.ended_at DESC LIMIT ?",
            (before, limit),
        ).fetchall()
        return [op for op in (self.op(r["id"]) for r in rows) if op]

    def _names(self, ids: list[str | None]) -> dict[str, str]:
        want = sorted({i for i in ids if i})
        if not want:
            return {}
        rows = self.conn.execute(
            f"SELECT id, name FROM members WHERE id IN ({','.join('?' * len(want))})", want
        )
        return {r["id"]: r["name"] for r in rows}

    def save_op(self, op_id: int | None, fields: dict, wings: list[dict], slots: list[dict]) -> int:
        """Create an op, or replace its plan, in one transaction. ``wings`` and ``slots``
        carry a ``key``: an existing one's id as text keeps it (and its sign-ups), anything
        else is new; slots name their wing and parent by key. What's left out is removed
        (its sign-ups lose their slot)."""
        cols = (
            "title",
            "kind",
            "starts_at",
            "length_min",
            "meeting",
            "region",
            "notes",
            "everyone_at",
            "commander_id",
            "deputy_id",
            "reserve",
        )
        values = [fields.get(c) for c in cols] + [json.dumps(fields.get("audience") or [])]
        self.conn.execute("BEGIN")
        try:
            if op_id is None:
                cur = self.conn.execute(
                    f"INSERT INTO ops ({', '.join(cols)}, audience, created_by, created_at) "
                    f"VALUES ({', '.join('?' * (len(cols) + 3))})",
                    (*values, fields.get("created_by"), now_ms()),
                )
                op_id = cur.lastrowid
                assert op_id is not None
            else:
                sets = ", ".join(f"{c}=?" for c in cols)
                self.conn.execute(f"UPDATE ops SET {sets}, audience=? WHERE id=?", (*values, op_id))
            wing_ids = self._save_rows(
                "op_wings",
                op_id,
                wings,
                lambda w, i: {
                    "position": i,
                    "name": w["name"],
                    "tag": w["tag"],
                    "colour": w["colour"],
                    "lead_id": w.get("lead"),
                    "standing_id": w.get("standing"),
                    "held_until": w.get("held_until"),
                },
            )
            slot_ids: dict[str, int] = {}
            # Ships first, so crew slots can name them as their parent.
            ordered = sorted(enumerate(slots), key=lambda p: p[1].get("parent") is not None)
            for i, s in ordered:
                row = {
                    "position": i,
                    "wing_id": wing_ids[s["wing"]],
                    "parent_id": slot_ids.get(s.get("parent")) if s.get("parent") else None,
                    "role": s["role"],
                    "ship_kind": s["ship_kind"],
                    "ship": s.get("ship"),
                    "count": s["count"],
                }
                slot_ids[s["key"]] = self._save_row("op_slots", op_id, s["key"], row)
            keep = tuple(slot_ids.values()) or (-1,)
            self.conn.execute(
                f"DELETE FROM op_slots WHERE op_id=? AND id NOT IN ({','.join('?' * len(keep))})",
                (op_id, *keep),
            )
            # Objectives (decision 45), when the plan has them: kept by id (with whether
            # they're done), in order within their team; left out = removed.
            if fields.get("objectives") is not None:
                self._save_rows(
                    "op_objectives",
                    op_id,
                    fields["objectives"],
                    lambda o, i: {
                        "position": i,
                        "wing_id": wing_ids[o["wing"]],
                        "text": o["text"],
                        "auto": json.dumps(o["auto"]) if o.get("auto") else None,
                        "added_by": fields.get("created_by") or fields.get("by"),
                    },
                )
            # Prep (decision 104), the same way: kept by id with its answers, unless its words
            # changed (then it asks something else, and everyone answers again).
            if fields.get("prep") is not None:
                was = dict(
                    self.conn.execute("SELECT id, text FROM op_prep WHERE op_id=?", (op_id,))
                )
                ids = self._save_rows(
                    "op_prep",
                    op_id,
                    fields["prep"],
                    lambda p, i: {
                        "position": i,
                        "wing_id": wing_ids[p["wing"]] if p.get("wing") else None,
                        "slot_id": slot_ids[p["slot"]] if p.get("slot") else None,
                        "text": p["text"],
                        "auto": json.dumps(p["auto"]) if p.get("auto") else None,
                        "added_by": fields.get("created_by") or fields.get("by"),
                    },
                )
                for p in fields["prep"]:
                    item = ids[p["key"]]
                    if item in was and was[item] != p["text"]:
                        self.conn.execute("DELETE FROM op_prep_answers WHERE item_id=?", (item,))
            self.conn.execute("COMMIT")
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        return op_id

    def _save_rows(self, table: str, op_id: int, items: list[dict], row) -> dict[str, int]:
        ids = {
            it["key"]: self._save_row(table, op_id, it["key"], row(it, i))
            for i, it in enumerate(items)
        }
        keep = tuple(ids.values()) or (-1,)
        self.conn.execute(
            f"DELETE FROM {table} WHERE op_id=? AND id NOT IN ({','.join('?' * len(keep))})",
            (op_id, *keep),
        )
        return ids

    def _save_row(self, table: str, op_id: int, key: str, row: dict) -> int:
        """Update the row whose id is ``key`` if it's this op's, else insert one."""
        if key.isdigit() and self._one(
            f"SELECT 1 FROM {table} WHERE id=? AND op_id=?", int(key), op_id
        ):
            sets = ", ".join(f"{c}=?" for c in row)
            self.conn.execute(f"UPDATE {table} SET {sets} WHERE id=?", (*row.values(), int(key)))
            return int(key)
        cols = ", ".join(row)
        cur = self.conn.execute(
            f"INSERT INTO {table} (op_id, {cols}) VALUES (?, {', '.join('?' * len(row))})",
            (op_id, *row.values()),
        )
        assert cur.lastrowid is not None
        return cur.lastrowid

    def set_op(self, op_id: int, **fields) -> None:
        """Update an op's own columns (state, times)."""
        sets = ", ".join(f"{c}=?" for c in fields)
        self.conn.execute(f"UPDATE ops SET {sets} WHERE id=?", (*fields.values(), op_id))

    def delete_op(self, op_id: int) -> bool:
        return self.conn.execute("DELETE FROM ops WHERE id=?", (op_id,)).rowcount > 0

    def set_signup(self, op_id: int, member_id: str, **fields) -> None:
        cols = ("slot_id", "answer", "ship", "note", "waitlist")
        values = [fields.get(c) for c in cols]
        self.conn.execute(
            f"INSERT INTO op_signups (op_id, member_id, {', '.join(cols)}, at) "
            f"VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(op_id, member_id) DO UPDATE SET "
            + ", ".join(f"{c}=excluded.{c}" for c in cols)
            + ", at=CASE WHEN op_signups.slot_id IS excluded.slot_id THEN op_signups.at "
            "ELSE excluded.at END",
            (op_id, member_id, *values, now_ms()),
        )

    def set_ready(self, op_id: int, member_id: str, at: int | None) -> bool:
        return (
            self.conn.execute(
                "UPDATE op_signups SET ready_at=? WHERE op_id=? AND member_id=?",
                (at, op_id, member_id),
            ).rowcount
            > 0
        )

    def add_invites(self, op_id: int, invites: list[tuple[str, int]], by: str | None) -> None:
        """Invite members to an op, each to a team (``(member, op wing id)``); someone
        already invited stays invited where they were."""
        t = now_ms()
        self.conn.executemany(
            "INSERT OR IGNORE INTO op_invites (op_id, member_id, wing_id, by_id, at) "
            "VALUES (?, ?, ?, ?, ?)",
            [(op_id, mid, wing, by, t) for mid, wing in invites],
        )

    def invite_to_op(self, op_id: int, member_id: str, wing: int | None, by: str) -> None:
        """One invite, sent again if they'd declined an earlier one."""
        self.conn.execute(
            "INSERT INTO op_invites (op_id, member_id, wing_id, by_id, at) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(op_id, member_id) DO UPDATE SET wing_id=excluded.wing_id, "
            "by_id=excluded.by_id, at=excluded.at, declined_at=NULL",
            (op_id, member_id, wing, by, now_ms()),
        )

    def decline_invite(self, op_id: int, member_id: str) -> bool:
        return (
            self.conn.execute(
                "UPDATE op_invites SET declined_at=? WHERE op_id=? AND member_id=?",
                (now_ms(), op_id, member_id),
            ).rowcount
            > 0
        )

    def on_live(self, member_id: str) -> int | None:
        row = self._one(
            "SELECT o.op_id FROM op_on o JOIN ops x ON x.id = o.op_id "
            "WHERE o.member_id=? AND x.state='live'",
            member_id,
        )
        return row["op_id"] if row else None

    def clear_on(self, member_id: str, op_id: int) -> None:
        """They left that op (withdrew, can't come, were taken off): not on it any more."""
        self.conn.execute("DELETE FROM op_on WHERE member_id=? AND op_id=?", (member_id, op_id))

    def wing_joined(self, wing_id: int) -> dict[str, int]:
        """When each member joined a wing."""
        return {
            r["member_id"]: r["since"]
            for r in self.conn.execute(
                "SELECT member_id, since FROM wing_members WHERE wing_id=? AND state='member'",
                (wing_id,),
            )
        }

    def set_on(self, member_id: str, op_id: int) -> None:
        self.conn.execute(
            "INSERT INTO op_on (member_id, op_id, at) VALUES (?, ?, ?) "
            "ON CONFLICT(member_id) DO UPDATE SET op_id=excluded.op_id, at=excluded.at",
            (member_id, op_id, now_ms()),
        )

    def set_request(self, op_id: int, member_id: str, wing: int | None, note: str | None) -> None:
        self.conn.execute(
            "INSERT INTO op_requests (op_id, member_id, wing_id, note, at) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(op_id, member_id) DO UPDATE SET wing_id=excluded.wing_id, "
            "note=excluded.note, at=excluded.at",
            (op_id, member_id, wing, note, now_ms()),
        )

    def delete_request(self, op_id: int, member_id: str) -> bool:
        return (
            self.conn.execute(
                "DELETE FROM op_requests WHERE op_id=? AND member_id=?", (op_id, member_id)
            ).rowcount
            > 0
        )

    def wing_credit(self, since: int) -> dict[int, int]:
        """How many ops each wing was brought to and flew, from the reports since then."""
        out: dict[int, int] = {}
        for row in self.conn.execute("SELECT data FROM op_reports WHERE created_at >= ?", (since,)):
            for w in json.loads(row["data"]).get("wings") or []:
                if w.get("flew"):
                    out[w["id"]] = out.get(w["id"], 0) + 1
        return out

    def add_objective(
        self, op_id: int, wing_id: int, text: str, by: str, auto: dict | None = None
    ) -> int:
        row = self._one(
            "SELECT COALESCE(MAX(position), -1) + 1 AS n FROM op_objectives WHERE wing_id=?",
            wing_id,
        )
        cur = self.conn.execute(
            "INSERT INTO op_objectives (op_id, wing_id, position, text, added_by, auto) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (op_id, wing_id, row["n"] if row else 0, text, by, json.dumps(auto) if auto else None),
        )
        assert cur.lastrowid is not None
        return cur.lastrowid

    def set_objective(self, objective_id: int, **fields) -> None:
        sets = ", ".join(f"{c}=?" for c in fields)
        self.conn.execute(
            f"UPDATE op_objectives SET {sets} WHERE id=?", (*fields.values(), objective_id)
        )

    def delete_objective(self, objective_id: int) -> None:
        self.conn.execute("DELETE FROM op_objectives WHERE id=?", (objective_id,))

    def set_prep_answer(
        self, item_id: int, member_id: str, state: str | None, reason: str | None
    ) -> None:
        """A person's answer to a prep item (decision 104): done, cant (with why) or, with
        None, not yet. A new answer drops the acknowledgement: it was of the old one."""
        if state is None:
            self.conn.execute(
                "DELETE FROM op_prep_answers WHERE item_id=? AND member_id=?", (item_id, member_id)
            )
            return
        self.conn.execute(
            "INSERT INTO op_prep_answers (item_id, member_id, state, reason, at) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(item_id, member_id) DO UPDATE SET "
            "state=excluded.state, reason=excluded.reason, at=excluded.at, ack_by=NULL, "
            "ack_at=NULL",
            (item_id, member_id, state, reason, now_ms()),
        )

    def ack_prep(self, item_id: int, member_id: str, by: str) -> None:
        self.conn.execute(
            "UPDATE op_prep_answers SET ack_by=?, ack_at=? WHERE item_id=? AND member_id=?",
            (by, now_ms(), item_id, member_id),
        )

    def set_waitlist(self, op_id: int, member_id: str, waitlist: bool) -> None:
        self.conn.execute(
            "UPDATE op_signups SET waitlist=? WHERE op_id=? AND member_id=?",
            (int(waitlist), op_id, member_id),
        )

    def add_team(self, op_id: int, team: dict, slot: dict) -> int:
        """A team added during the op (decision 46), at the end, with one slot."""
        row = self._one(
            "SELECT COALESCE(MAX(position), -1) + 1 AS n FROM op_wings WHERE op_id=?", op_id
        )
        cur = self.conn.execute(
            "INSERT INTO op_wings (op_id, position, name, tag, colour, lead_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                op_id,
                row["n"] if row else 0,
                team["name"],
                team["tag"],
                team["colour"],
                team.get("lead"),
            ),
        )
        wing_id = cur.lastrowid
        assert wing_id is not None
        n = self._one(
            "SELECT COALESCE(MAX(position), -1) + 1 AS n FROM op_slots WHERE op_id=?", op_id
        )
        self.conn.execute(
            "INSERT INTO op_slots (op_id, wing_id, position, role, ship_kind, count) "
            "VALUES (?, ?, ?, ?, 'any', ?)",
            (op_id, wing_id, n["n"] if n else 0, slot["role"], slot["count"]),
        )
        return wing_id

    def delete_signup(self, op_id: int, member_id: str) -> bool:
        return (
            self.conn.execute(
                "DELETE FROM op_signups WHERE op_id=? AND member_id=?", (op_id, member_id)
            ).rowcount
            > 0
        )

    def member_wing_ids(self, member_id: str) -> set[int]:
        """The standing and pick-up wings a member is in."""
        return {
            r[0]
            for r in self.conn.execute(
                "SELECT wing_id FROM wing_members WHERE member_id=? AND state='member'",
                (member_id,),
            )
        }

    # -- the hub's own events (ops), for integrations

    def add_hub_event(self, t: int, kind: str, data: dict) -> None:
        self.conn.execute(
            "INSERT INTO hub_events (t, kind, data) VALUES (?, ?, ?)", (t, kind, json.dumps(data))
        )

    def integration_events(self, limit: int = 100, since: int | None = None) -> list[dict]:
        """Members' events and the hub's (``member`` null), oldest first."""
        rows = self.conn.execute(
            "SELECT member_id AS member, t, kind, data, id, 0 AS hub FROM events WHERE t > ? "
            "UNION ALL SELECT NULL, t, kind, data, id, 1 FROM hub_events WHERE t > ? "
            "ORDER BY t DESC, hub DESC, id DESC LIMIT ?",
            (since or 0, since or 0, limit),
        ).fetchall()
        return [
            {"member": r["member"], "t": r["t"], "kind": r["kind"], "data": json.loads(r["data"])}
            for r in reversed(rows)
        ]

    def setting(self, key: str) -> str | None:
        row = self._one("SELECT value FROM settings WHERE key=?", key)
        return row[0] if row else None

    def set_setting(self, key: str, value: str | None) -> None:
        if value is None:
            self.conn.execute("DELETE FROM settings WHERE key=?", (key,))
        else:
            self.conn.execute(
                "INSERT INTO settings VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )


def _agent(row: sqlite3.Row) -> Agent:
    return Agent(
        id=row["id"],
        member_id=row["member_id"],
        machine=row["machine"],
        created_at=row["created_at"],
        last_seen=row["last_seen"],
        revoked=bool(row["revoked"]),
    )


def _invite(row: sqlite3.Row) -> Invite:
    return Invite(
        id=row["id"],
        role=row["role"],
        note=row["note"],
        created_by=row["created_by"],
        created_at=row["created_at"],
        expires_at=row["expires_at"],
        max_uses=row["max_uses"],
        uses=row["uses"],
        revoked=bool(row["revoked"]),
    )


def _report(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "member": {"id": row["member_id"], "name": row["name"]},
        "machine": row["machine"],
        "created_at": row["created_at"],
        "status": row["status"],
        "size": row["size"],
        **json.loads(row["summary"]),
    }


def _key(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "scopes": row["scopes"].split(),
        "created_at": row["created_at"],
        "last_used": row["last_used"],
    }
