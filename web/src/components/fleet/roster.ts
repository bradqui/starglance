import { shardLabel } from "../../lib/format";
import { t } from "../../lib/lang/lang.svelte";
import { liveOpOf } from "../../lib/command";
import type { MemberSummary, Op, Rank, Wing } from "../../lib/types";

export type GroupBy = "op" | "wing" | "rank" | "ship" | "server" | "status" | "name";

export interface Group {
  key: string;
  title: string;
  sub?: string;
  /** Highlight: your own server, your wing. */
  mine?: boolean;
  /** Grouped by wing: the wing (its tag goes in the header). */
  wing?: Wing;
  /** Instead of the member count: "3/4" (online of everyone in a wing). */
  count?: string;
  members: MemberSummary[];
}

const ROLE_ORDER: Record<string, number> = { pilot: 0, copilot: 1, gunner: 2, crew: 3 };

export function online(m: MemberSummary): boolean {
  return m.presence !== "offline";
}

function byRoleThenName(a: MemberSummary, b: MemberSummary): number {
  const ra = ROLE_ORDER[a.role ?? ""] ?? 9;
  const rb = ROLE_ORDER[b.role ?? ""] ?? 9;
  return ra - rb || a.name.localeCompare(b.name);
}

function byName(a: MemberSummary, b: MemberSummary): number {
  return a.name.localeCompare(b.name);
}

/** Which crew someone belongs to: the ship they're seated in, or the one they're aboard on
 * foot (its owner flying it: their ship; otherwise the ship's channel name). */
export function crewKey(m: MemberSummary): string | null {
  if (m.ship) return `ship:${m.ship.id}`;
  const a = m.location?.aboard;
  if (!a) return null;
  return a.ship_id ? `ship:${a.ship_id}` : `aboard:${a.owner.toLowerCase()}:${a.ship}`;
}

/** "Nyota's RSI Constellation Taurus" / "own Origin M80": whose ship someone is aboard. */
export function aboardText(m: MemberSummary, nameOf: (id: string) => string | undefined): string | null {
  const a = m.location?.aboard;
  if (!a) return null;
  if (a.owner_id === m.id) return t("roster.aboard.own", { ship: a.ship });
  const owner = (a.owner_id && nameOf(a.owner_id)) || a.owner;
  return t("roster.aboard.theirs", { owner, ship: a.ship });
}

/** What someone not in a seat is doing: "On foot · aboard Nyota's RSI Constellation Taurus". */
export function footLine(m: MemberSummary, nameOf: (id: string) => string | undefined): string {
  // With Game.log alone (`log_only`) on foot or seated isn't known: in game is.
  const state = m.log_only ? "game" : m.locomotion === "eva" ? "eva" : m.locomotion === "seated" ? "seated" : "foot";
  const a = m.location?.aboard;
  if (!a) return t("roster.foot.plain", { state });
  if (a.owner_id === m.id) return t("roster.foot.own", { state, ship: a.ship });
  return t("roster.foot.theirs", { state, owner: (a.owner_id && nameOf(a.owner_id)) || a.owner, ship: a.ship });
}

/** Crews: seated members' ships, with people aboard on foot added to theirs. */
export function crews(rows: MemberSummary[]): MemberSummary[][] {
  const by = new Map<string, MemberSummary[]>();
  for (const m of rows) {
    const k = online(m) ? crewKey(m) : null;
    if (k) by.set(k, [...(by.get(k) ?? []), m]);
  }
  // A crew is shown under a ship someone's flying, or under the channel's name.
  return [...by.values()].map((crew) =>
    crew.sort((a, b) => Number(!a.ship) - Number(!b.ship) || byRoleThenName(a, b)),
  );
}

/** A crew's ship name: the seated member's model, else the channel's. */
export function crewTitle(crew: MemberSummary[]): string {
  return crew[0].ship?.model ?? crew[0].location?.aboard?.ship ?? t("roster.crew.ship");
}

/** The wings in the order the page shows them: yours first, then the busiest. */
export function wingOrder(wings: Wing[], rows: MemberSummary[], myWing: number | null): Wing[] {
  const on = new Map<number, number>();
  for (const m of rows) if (m.wing != null && online(m)) on.set(m.wing, (on.get(m.wing) ?? 0) + 1);
  return [...wings].sort(
    (a, b) =>
      Number(b.id === myWing) - Number(a.id === myWing) ||
      (on.get(b.id) ?? 0) - (on.get(a.id) ?? 0) ||
      a.name.localeCompare(b.name),
  );
}

/** By wing: each wing with everyone in it, offline members too (dimmed), yours first; then
 * those in no wing. */
function groupByWing(rows: MemberSummary[], wings: Wing[], myWing: number | null): Group[] {
  const known = new Set(wings.map((w) => w.id));
  const out: Group[] = [];
  for (const w of wingOrder(wings, rows, myWing)) {
    const members = rows.filter((m) => m.wing === w.id);
    if (!members.length) continue;
    const live = members.filter(online).sort(byRoleThenName);
    out.push({
      key: `wing:${w.id}`,
      title: w.name,
      sub: w.id === myWing || w.kind === "pickup" ? t("roster.group.wing_sub", { which: w.id !== myWing ? "pickup" : w.kind === "pickup" ? "both" : "mine" }) : undefined,
      mine: w.id === myWing,
      wing: w,
      // online of everyone in it, linked PC or not (as the Overview's Wings box says)
      count: `${live.length}/${Math.max(w.members.length, members.length)}`,
      members: [...live, ...members.filter((m) => !online(m)).sort(byName)],
    });
  }
  const loose = rows.filter((m) => m.wing == null || !known.has(m.wing));
  const live = loose.filter(online).sort(byName);
  if (live.length) out.push({ key: "nowing", title: t("roster.group.no_wing"), members: live });
  const offline = loose.filter((m) => !online(m)).sort(byName);
  if (offline.length) out.push({ key: "offline", title: t("roster.group.offline"), members: offline });
  return out;
}

/** By rank, highest first (the org's own order), offline members dimmed in their rank; then
 * those without one. */
function groupByRank(rows: MemberSummary[], ranks: Rank[]): Group[] {
  const out: Group[] = [];
  for (const r of ranks) {
    const members = rows.filter((m) => m.rank === r.id);
    if (!members.length) continue;
    const live = members.filter(online).sort(byName);
    out.push({
      key: `rank:${r.id}`,
      title: r.name,
      sub: r.short,
      count: `${live.length}/${members.length}`,
      members: [...live, ...members.filter((m) => !online(m)).sort(byName)],
    });
  }
  const known = new Set(ranks.map((r) => r.id));
  const rest = rows.filter((m) => m.rank == null || !known.has(m.rank));
  if (rest.length) {
    const live = rest.filter(online).sort(byName);
    out.push({ key: "norank", title: t("roster.group.no_rank"), count: `${live.length}/${rest.length}`, members: [...live, ...rest.filter((m) => !online(m)).sort(byName)] });
  }
  return out;
}

/** By op (decision 48): each live op with who's on it (offline ones dimmed), then those
 * online on no op, then offline. */
function groupByOp(rows: MemberSummary[], ops: Op[], me: string | null): Group[] {
  const of = liveOpOf(ops);
  const out: Group[] = [];
  for (const op of ops.filter((o) => o.state === "live").sort((a, b) => a.starts_at - b.starts_at)) {
    const members = rows.filter((m) => of.get(m.id)?.id === op.id);
    if (!members.length) continue;
    const live = members.filter(online).sort(byRoleThenName);
    out.push({
      key: `op:${op.id}`,
      title: op.title,
      sub: t("roster.group.op_phase", { phase: op.phase === "forming" ? "forming" : "running" }),
      mine: !!me && of.get(me)?.id === op.id,
      count: `${live.length}/${members.length}`,
      members: [...live, ...members.filter((m) => !online(m)).sort(byName)],
    });
  }
  const rest = rows.filter((m) => !of.has(m.id));
  const live = rest.filter(online).sort(byName);
  if (live.length) out.push({ key: "noop", title: t("roster.group.no_op"), members: live });
  const offline = rest.filter((m) => !online(m)).sort(byName);
  if (offline.length) out.push({ key: "offline", title: t("roster.group.offline"), members: offline });
  return out;
}

/** The roster's sections: crews by ship, people by server, wing or rank, or by what they're doing. */
export function groupRoster(
  rows: MemberSummary[],
  by: GroupBy,
  myShard: string | null,
  wings: Wing[] = [],
  myWing: number | null = null,
  ranks: Rank[] = [],
  ops: Op[] = [],
  me: string | null = null,
): Group[] {
  if (by === "op") return groupByOp(rows, ops, me);
  if (by === "wing") return groupByWing(rows, wings, myWing);
  if (by === "rank") return groupByRank(rows, ranks);
  const live = rows.filter(online);
  const offline = rows.filter((m) => !online(m)).sort(byName);
  const out: Group[] = [];

  if (by === "name") {
    // Static: everyone A to Z, offline included, so nobody moves when they board or log off.
    const all = [...rows].sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base" }));
    return all.length ? [{ key: "all", title: t("roster.group.everyone"), sub: t("roster.group.online", { n: live.length }), members: all }] : [];
  }
  if (by === "ship") {
    const groups = crews(live).sort(
      (a, b) => b.length - a.length || crewTitle(a).localeCompare(crewTitle(b)),
    );
    for (const crew of groups) {
      const ship = crew[0].ship;
      out.push({
        key: crewKey(crew[0])!,
        title: crewTitle(crew),
        sub: crew.length > 1 ? t("roster.group.aboard", { n: crew.length }) : (ship?.manufacturer ?? undefined),
        members: crew,
      });
    }
    const loose = live.filter((m) => !crewKey(m));
    if (loose.length) out.push({ key: "loose", title: t("roster.group.no_ship"), members: loose.sort(byName) });
  } else if (by === "server") {
    const servers = new Map<string, MemberSummary[]>();
    for (const m of live) {
      const k = m.location?.shard ?? "";
      servers.set(k, [...(servers.get(k) ?? []), m]);
    }
    const keys = [...servers.keys()].sort((a, b) => {
      if (a === myShard) return -1;
      if (b === myShard) return 1;
      if (!a) return 1;
      if (!b) return -1;
      return servers.get(b)!.length - servers.get(a)!.length;
    });
    for (const k of keys) {
      const mine = !!k && k === myShard;
      out.push({
        key: `srv:${k}`,
        title: k ? (mine ? t("roster.group.your_server") : t("roster.group.server", { shard: String(shardLabel(k)) })) : t("roster.group.server_unknown"),
        sub: mine ? (shardLabel(k) ?? undefined) : undefined,
        mine,
        members: servers.get(k)!.sort(byName),
      });
    }
  } else {
    const buckets: ["flying" | "foot" | "idle", (m: MemberSummary) => boolean][] = [
      ["flying", (m) => !!m.ship],
      ["foot", (m) => !m.ship && m.presence !== "idle"],
      ["idle", (m) => !m.ship && m.presence === "idle"],
    ];
    for (const [key, test] of buckets) {
      const members = live.filter(test).sort(byName);
      if (members.length) out.push({ key, title: t(`roster.status.${key}`), members });
    }
  }
  if (offline.length) out.push({ key: "offline", title: t("roster.group.offline"), members: offline });
  return out;
}
