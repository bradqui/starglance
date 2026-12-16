// The Command view's checks (spec decision 39): for each player in a live op, what the game
// shows: in game, on the op's server, in the ship the slot asks for (or crewing it), at the
// meeting point, fuel. A check the player doesn't share is unknown, never failed.
import { fits, matchModel, type Hangar } from "./fleetyards";
import { shipText } from "./ops";
import { prepTallies } from "./prep";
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
    mine.find((o) => o.state === "live" && !(o.away ?? []).includes(me)) ??
    mine.find((o) => o.state === "live") ??
    mine
      .filter((o) => o.state === "ended" && o.report && (o.ended_at ?? 0) > now - 2 * 3600_000)
      .sort((a, b) => (b.ended_at ?? 0) - (a.ended_at ?? 0))[0] ??
    mine
      .filter((o) => o.state === "posted" || (o.state === "draft" && (o.commander === me || o.deputy === me)))
      .sort((a, b) => a.starts_at - b.starts_at)[0]
  );
}

/** Your live ops when you haven't said which you're on (decision 47): two or more, none
 * of them left for another. The page asks. */
export function undecided(ops: Op[], me: string): Op[] {
  const mine = ops.filter((o) => o.state === "live" && onOp(o, me) && !(o.away ?? []).includes(me));
  return mine.length > 1 ? mine : [];
}

/** Who's in your live op (for the top bar's alarms): signed up and not waiting, the
 * commander and the deputy. */
export function crewOf(op: Op): string[] {
  return [
    ...op.signups.filter((s) => s.answer !== "cant" && !s.waitlist).map((s) => s.member),
    ...[op.commander, op.deputy].filter((x): x is string => !!x),
  ];
}

/** The ops a Command view is for: live ones, or posted ones due within the hour. */
export function commandOps(ops: Op[], now: number): Op[] {
  return ops
    .filter((o) => opSoon(o, now))
    .sort((a, b) => Number(b.state === "live") - Number(a.state === "live") || a.starts_at - b.starts_at);
}

/** A fix Needs you offers: a move (slot null: the reserve), taking someone off, a swap
 * (someone from the reserve into a slot, the one there to the reserve), or acknowledging
 * someone's can't on a prep item (decision 104). */
export type Fix =
  | { label: string; kind: "move"; member: string; slot: number | null }
  | { label: string; kind: "remove"; member: string; ask: string }
  | { label: string; kind: "swap"; member: string; with: string; slot: number }
  | { label: string; kind: "ack"; member: string; item: number };

export interface Need {
  key: string;
  /** The team it's about (null: the reserve). */
  team: number | null;
  text: string;
  tone: "bad" | "warn";
  fixes: Fix[];
}

/** Needs you (decision 46): what's wrong in the op, from the same checks as Readiness, each
 * with what would fix it from the reserve. Fixes are for those who run the op; a team's lead
 * sees their own team's (decision 45's rights: the reserve is the commander's). Worst first. */
export function needsYou(
  op: Op,
  roster: Record<string, MemberSummary>,
  shard: string | null,
  hangar: Hangar,
  check: (member: string) => Checks | undefined,
): Need[] {
  const people = inOp(op);
  const reserve = people.filter((s) => s.slot === null);
  const inGame = (id: string) => check(id)?.game === "good";
  const reserveOn = op.reserve !== false;
  const teamOf = (slotId: number | null) => op.slots.find((s) => s.id === slotId)?.wing ?? null;
  // Who from the reserve would fit a slot: in game first, then in the right ship.
  const fitting = (slot: Op["slots"][number]) =>
    reserve
      .map((s) => ({ s, c: checksFor(op, slot, s.member, roster, shard, hangar) }))
      .sort((a, b) => Number(b.c.game === "good") - Number(a.c.game === "good") || Number(b.c.ship === "good") - Number(a.c.ship === "good"))
      .map((x) => x.s);
  const out: Need[] = [];
  for (const p of people) {
    if (p.slot === null) continue;
    const slot = op.slots.find((s) => s.id === p.slot)!;
    const c = check(p.member);
    const r = roster[p.member];
    const swaps = (why: (s: Op["signups"][number]) => boolean): Fix[] =>
      reserveOn
        ? fitting(slot)
            .filter(why)
            .slice(0, 2)
            .map((s) => ({ label: `Swap in ${s.name}`, kind: "swap" as const, member: p.member, with: s.member, slot: slot.id }))
        : [];
    if (!r || c?.game !== "good") {
      out.push({
        key: `game:${p.member}`,
        team: teamOf(p.slot),
        text: `${p.name} ${!r ? "has no PC linked" : r.presence === "offline" ? "is offline" : "isn't in game"}`,
        tone: "bad",
        fixes: [
          ...swaps((s) => inGame(s.member)),
          ...(reserveOn ? [{ label: "To reserve", kind: "move" as const, member: p.member, slot: null }] : []),
          { label: "Remove", kind: "remove", member: p.member, ask: `Take ${p.name} off ${op.title}?` },
        ],
      });
      continue;
    }
    if (c.ship === "bad") {
      out.push({
        key: `ship:${p.member}`,
        team: teamOf(p.slot),
        text: `${p.name} isn't in ${slot.ship_kind === "crew" ? "the ship they crew" : `the ship for ${slot.role} (${shipText(slot, op)})`}`,
        tone: "bad",
        fixes: swaps((s) => checksFor(op, slot, s.member, roster, shard, hangar).ship === "good"),
      });
    }
    if (c.srv === "bad") out.push({ key: `srv:${p.member}`, team: teamOf(p.slot), text: `${p.name} is on another server`, tone: "warn", fixes: [] });
    if (c.fuel === "warn") out.push({ key: `fuel:${p.member}`, team: teamOf(p.slot), text: `${p.name} is low on fuel`, tone: "warn", fixes: [] });
    if (c.meet === "bad" && op.phase !== "running")
      out.push({ key: `meet:${p.member}`, team: teamOf(p.slot), text: `${p.name} isn't at ${op.meeting ?? "the meeting point"}`, tone: "warn", fixes: [] });
  }
  // Prep (decision 104): a can't until someone acknowledges it (whatever the phase), and
  // what's left while the op forms.
  const nameOf = (id: string) => op.signups.find((s) => s.member === id)?.name ?? op.names?.[id] ?? roster[id]?.name ?? "?";
  for (const [id, t] of prepTallies(op, roster)) {
    const team = teamOf(op.signups.find((s) => s.member === id && !s.waitlist && s.answer !== "cant")?.slot ?? null);
    for (const l of t.unacked) {
      const why = l.answer?.reason;
      out.push({
        key: `prep-cant:${id}:${l.item.id}`,
        team,
        text: `${nameOf(id)} can't: ${l.item.text}${why ? ` ("${why}")` : ""}`,
        tone: "bad",
        fixes: [{ label: "Acknowledge", kind: "ack", member: id, item: l.item.id }],
      });
    }
    const left = t.of - t.done - t.cant.length;
    if (left > 0 && op.phase !== "running")
      out.push({ key: `prep:${id}`, team, text: `${nameOf(id)} has ${left} prep item${left === 1 ? "" : "s"} left`, tone: "warn", fixes: [] });
  }
  for (const slot of op.slots) {
    const taken = people.filter((s) => s.slot === slot.id).length;
    if (taken >= slot.count) continue;
    const team = op.wings.find((w) => w.id === slot.wing);
    out.push({
      key: `open:${slot.id}`,
      team: slot.wing,
      text: `${team?.name ?? "A team"}: ${slot.role} ${slot.count - taken > 1 ? `×${slot.count - taken} ` : ""}open`,
      tone: "warn",
      fixes: fitting(slot)
        .slice(0, 2)
        .map((s) => ({ label: `Send ${s.name}`, kind: "move" as const, member: s.member, slot: slot.id })),
    });
  }
  return out.sort((a, b) => Number(b.tone === "bad") - Number(a.tone === "bad"));
}

/** Who's on which live op (decision 48): each live op's people, less those on another one. */
export function liveOpOf(ops: Op[]): Map<string, Op> {
  const out = new Map<string, Op>();
  for (const o of ops.filter((x) => x.state === "live").sort((a, b) => a.starts_at - b.starts_at)) {
    for (const id of crewOf(o)) if (!(o.away ?? []).includes(id) && !out.has(id)) out.set(id, o);
  }
  return out;
}
