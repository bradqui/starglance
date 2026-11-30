// The Command view's checks (spec decision 39): for each player in a live op, what the game
// shows: in game, on the op's server, in the ship the slot asks for (or crewing it), at the
// meeting point, fuel. A check the player doesn't share is unknown, never failed.
import { fits, matchModel, type Hangar } from "./fleetyards";
import type { MemberSummary, Op } from "./types";

export type Check = "good" | "warn" | "bad" | "unknown";
export interface Checks {
  game: Check;
  srv: Check;
  ship: Check;
  meet: Check | null;
  fuel: Check;
}

type Slot = Op["slots"][number];
type Signup = Op["signups"][number];

const words = (s: string) =>
  s
    .toLowerCase()
    .replace(/mk\s*ii\b/g, "mk2")
    .split(/[^a-z0-9]+/)
    .filter(Boolean);
/** Two names for one ship ("Gladius" and "Aegis Gladius"): the shorter's words all in the other. */
export function sameShip(a: string | null | undefined, b: string | null | undefined): boolean {
  if (!a || !b) return false;
  const [x, y] = [words(a), words(b)].sort((p, q) => p.length - q.length);
  const have = new Set(y);
  return x.length > 0 && x.every((w) => have.has(w));
}

const inGame = (r: MemberSummary | undefined) => r?.presence === "live" || r?.presence === "stale";
const shares = (r: MemberSummary, what: string) => !r.shares || r.shares.includes(what);

/** The op's server: the commander's; without them in game, where most of the op is. */
export function opShard(op: Op, roster: Record<string, MemberSummary>, people: string[]): string | null {
  const cmdr = op.commander ? roster[op.commander] : undefined;
  if (inGame(cmdr) && cmdr?.location?.shard) return cmdr.location.shard;
  const count = new Map<string, number>();
  for (const id of people) {
    const s = inGame(roster[id]) ? roster[id]?.location?.shard : null;
    if (s) count.set(s, (count.get(s) ?? 0) + 1);
  }
  return [...count].sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
}

/** Is someone at the meeting point: their landing area, last arrival or planet has its name. */
function atMeeting(r: MemberSummary, meeting: string): boolean {
  const want = meeting.toLowerCase();
  const here = [r.location?.landing, r.location?.last_arrived?.destination, r.location?.body]
    .filter((x): x is string => !!x)
    .map((x) => x.toLowerCase());
  return here.some((h) => h.includes(want) || want.includes(h));
}

export function checksFor(
  op: Op,
  slot: Slot | undefined,
  member: string,
  roster: Record<string, MemberSummary>,
  shard: string | null,
  hangar: Hangar,
): Checks {
  const r = roster[member];
  if (!r) return { game: "unknown", srv: "unknown", ship: "unknown", meet: op.meeting ? "unknown" : null, fuel: "unknown" };
  const live = inGame(r);
  const game: Check = live ? "good" : "bad";
  const locOk = shares(r, "location");
  const shipOk = shares(r, "ship");
  // Their own server unknown (not shared, or the game hasn't said yet): unknown, not "no".
  const srv: Check = !live || !locOk || !shard || !r.location?.shard ? "unknown" : r.location.shard === shard ? "good" : "bad";
  const meet: Check | null = !op.meeting
    ? null
    : !live || !locOk || !r.location
      ? "unknown"
      : atMeeting(r, op.meeting)
        ? "good"
        : "bad";
  const fuel: Check =
    !live || !shipOk || !r.ship || r.ship.h2_fuel == null ? "unknown" : r.ship.h2_fuel >= 0.25 ? "good" : "warn";
  let ship: Check = "unknown";
  if (live && slot) {
    const flying = r.ship?.model ?? null;
    const aboard = r.location?.aboard ?? null;
    if (slot.ship_kind === "foot") ship = !shipOk ? "unknown" : flying ? "warn" : "good";
    else if (!shipOk && !locOk) ship = "unknown";
    else if (slot.ship_kind === "any") ship = flying || aboard ? "good" : "bad";
    else if (slot.ship_kind === "model")
      ship = sameShip(flying, slot.ship) || sameShip(aboard?.ship, slot.ship) ? "good" : "bad";
    else if (slot.ship_kind === "kind") {
      const m = hangar.on ? matchModel(flying ?? aboard?.ship ?? null, hangar.models ?? []) : undefined;
      ship = !flying && !aboard ? "bad" : m ? (fits(m, slot.ship) ? "good" : "bad") : "unknown";
    } else if (slot.ship_kind === "crew") {
      // Aboard the ship of whoever has the parent slot: in its seats, or on foot inside.
      const pilots = op.signups.filter((s) => s.slot === slot.parent && !s.waitlist && s.answer !== "cant");
      const ok = pilots.some((p) => {
        const pr = roster[p.member];
        return (
          aboard?.owner_id === p.member ||
          (!!pr?.ship?.id && (r.ship?.id === pr.ship.id || aboard?.ship_id === pr.ship.id))
        );
      });
      ship = ok ? "good" : "bad";
    }
  }
  return { game, srv, ship, meet, fuel };
}

/** Everyone taking part: signed up Going or Maybe and not waiting. */
export function inOp(op: Op): Signup[] {
  return op.signups.filter((s) => s.answer !== "cant" && !s.waitlist);
}

export function isReady(op: Op, s: Signup): boolean {
  return !!op.ready_check_at && !!s.ready_at && s.ready_at >= op.ready_check_at;
}

/** Live, or posted and due within the hour: the checks mean something. */
export function opSoon(o: Op, now: number): boolean {
  return o.state === "live" || (o.state === "posted" && o.starts_at - now <= 3600_000 && o.starts_at + o.length_min * 60_000 > now);
}

/** Your part in an op: commanding it, leading a team, or signed up (not "can't"). */
export function onOp(o: Op, me: string): boolean {
  return (
    o.commander === me ||
    o.deputy === me ||
    o.wings.some((w) => w.lead === me) ||
    o.signups.some((s) => s.member === me && s.answer !== "cant")
  );
}

/** The op your op tab is about (decision 44): the live one you're on; else one you were on
 * that ended in the last 2 hours (its report); else the next one you're on, from when it's
 * posted (a draft too, if you command it). */
export function myOp(ops: Op[], me: string, now: number): Op | undefined {
  const mine = ops.filter((o) => onOp(o, me));
  return (
    mine.find((o) => o.state === "live") ??
    mine
      .filter((o) => o.state === "ended" && o.report && (o.ended_at ?? 0) > now - 2 * 3600_000)
      .sort((a, b) => (b.ended_at ?? 0) - (a.ended_at ?? 0))[0] ??
    mine
      .filter((o) => o.state === "posted" || (o.state === "draft" && (o.commander === me || o.deputy === me)))
      .sort((a, b) => a.starts_at - b.starts_at)[0]
  );
}

/** The ops a Command view is for: live ones, or posted ones due within the hour. */
export function commandOps(ops: Op[], now: number): Op[] {
  return ops
    .filter((o) => opSoon(o, now))
    .sort((a, b) => Number(b.state === "live") - Number(a.state === "live") || a.starts_at - b.starts_at);
}
