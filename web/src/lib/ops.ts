// Ops on the page (spec decision 36): labels, times, who's where, and what you may do.
import { kindText } from "./fleetyards";
import { auec } from "./format";
import { nameWords } from "./holo/models";
import type { Account, AutoRule, MemberSummary, Op, OpAnswer, OpKind, OpReport, OpState } from "./types";

export const OP_KINDS: OpKind[] = ["cargo", "mining", "salvage", "bounty", "combat", "rescue", "training", "social"];
export const REGIONS = ["US", "EU", "Asia", "Australia"];
export const STATE_NAMES: Record<OpState, string> = {
  draft: "Draft",
  posted: "Posted",
  live: "Live",
  ended: "Ended",
  cancelled: "Canceled",
};
export const ANSWER_NAMES: Record<OpAnswer, string> = { going: "Going", maybe: "Maybe", cant: "Can't" };
export const LENGTHS = [30, 60, 90, 120, 180, 240, 360, 480];

type Slot = Op["slots"][number];
type Signup = Op["signups"][number];

/** Who may plan ops (and see drafts): admins; officers if the admin allows. */
export function plansOps(me: Account, officerCan: string[]): boolean {
  return me.role === "admin" || (me.role === "officer" && officerCan.includes("ops"));
}

/** The op's commander or deputy (decision 42). */
export function commandsOp(op: Op, me: Account): boolean {
  return op.commander === me.id || (!!op.deputy && op.deputy === me.id);
}

/** May change and run the whole op: its commander or deputy; planners until it's live
 * (then they take command first). */
export function runsOp(op: Op, me: Account, officerCan: string[]): boolean {
  return commandsOp(op, me) || (plansOps(me, officerCan) && op.state !== "live");
}

/** "Tue 25 Nov, 20:00" in your own time. */
export function opTime(ms: number): string {
  return new Date(ms).toLocaleString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** "in 2h 10m", "in 3 days", "started 20m ago". */
export function opWhen(op: Op, now: number): string {
  if (op.state === "live") return op.started_at ? `live for ${span(now - op.started_at)}` : "live";
  if (op.state === "ended" || op.state === "cancelled") return STATE_NAMES[op.state].toLowerCase();
  const d = op.starts_at - now;
  return d >= 0 ? `in ${span(d)}` : `was due ${span(-d)} ago`;
}

/** A length of time in a few words: "20m", "2h 10m", "3 days". */
export function span(ms: number): string {
  const m = Math.round(ms / 60_000);
  if (m < 60) return `${m}m`;
  if (m < 48 * 60) return `${Math.floor(m / 60)}h${m % 60 ? ` ${m % 60}m` : ""}`;
  return `${Math.round(m / 1440)} days`;
}

/** A report's ships for someone, each once (spec decision 95): the hub does this for new
 * reports, and this does it for those written before. The same ship has two names, the
 * model from the game's stream ("Hornet F7A Mk2", seated) and its comms channel's from
 * Game.log ("Anvil F7A Hornet Mk II", aboard): one's words all in the other's. The fuller
 * name is kept, in the order first used. */
export function distinctShips(names: string[]): string[] {
  const out: { name: string; words: Set<string> }[] = [];
  for (const name of names) {
    const words = new Set(nameWords(name));
    if (!words.size) continue;
    const within = (a: Set<string>, b: Set<string>) => [...a].every((w) => b.has(w));
    const kept = out.find((k) => within(k.words, words) || within(words, k.words));
    if (!kept) out.push({ name, words });
    else if (words.size > kept.words.size) Object.assign(kept, { name, words });
  }
  return out.map((k) => k.name);
}

/** A report row's ships with the minutes in or aboard each, where the hub counted them and
 * there's more than one ship (one ship's minutes are about what Flew says; spec decision
 * 95); reports written before have the names alone. */
export function shipsFlown(p: { ships: string[]; ship_time?: { ship: string; minutes: number | null }[] }): {
  ship: string;
  minutes: number | null;
}[] {
  if (p.ship_time && p.ship_time.length > 1) return p.ship_time;
  return (p.ship_time?.length ? p.ship_time.map((s) => s.ship) : distinctShips(p.ships)).map((ship) => ({ ship, minutes: null }));
}

/** For Copy for Discord: "Anvil F7A Hornet Mk II (1h 20m), Anvil Liberator (21m)". */
export function shipsText(p: Parameters<typeof shipsFlown>[0]): string {
  return shipsFlown(p)
    .map((s) => (s.minutes ? `${s.ship} (${lengthText(s.minutes)})` : s.ship))
    .join(", ");
}

export function lengthText(min: number): string {
  return min < 60 ? `${min}m` : `${Math.floor(min / 60)}h${min % 60 ? ` ${min % 60}m` : ""}`;
}

/** What a slot asks for, in words. */
export function shipText(slot: Slot, op: Op): string {
  if (slot.ship_kind === "model") return slot.ship ?? "A ship";
  if (slot.ship_kind === "kind") return kindText(slot.ship);
  if (slot.ship_kind === "foot") return "On foot";
  if (slot.ship_kind === "crew") {
    const parent = op.slots.find((s) => s.id === slot.parent);
    if (parent?.ship_kind === "model" && parent.ship) return `Crew on the ${parent.ship}`;
    return parent?.role ? `Crew for the ${parent.role.toLowerCase()}` : "Crew on that ship";
  }
  return "Any ship";
}

/** Who's in a slot (not waiting), who waits, and how many places are open. */
export function slotPeople(op: Op, slot: Slot): { in: Signup[]; waiting: Signup[]; open: number } {
  const here = op.signups.filter((s) => s.slot === slot.id && s.answer !== "cant");
  const inSlot = here.filter((s) => !s.waitlist);
  return { in: inSlot, waiting: here.filter((s) => s.waitlist), open: Math.max(0, slot.count - inSlot.length) };
}

export function openPlaces(op: Op): number {
  return op.slots.reduce((n, s) => n + slotPeople(op, s).open, 0);
}

export function placesTotal(op: Op): number {
  return op.slots.reduce((n, s) => n + s.count, 0);
}

export function going(op: Op): number {
  return op.signups.filter((s) => s.answer === "going" && !s.waitlist).length;
}

export function mySignup(op: Op, me: string): Signup | undefined {
  return op.signups.find((s) => s.member === me);
}

/** Invited to a team (a wing was brought) and not signed up yet. */
export function myInvite(op: Op, me: string): NonNullable<Op["invited"]>[number] | undefined {
  const s = mySignup(op, me);
  return s && s.answer !== "cant" ? undefined : op.invited?.find((i) => i.member === me && !i.declined_at);
}

/** A team's places still held for the wing it was brought from: until when, or null. */
export function heldUntil(team: Op["wings"][number], now: number): number | null {
  return team.standing && team.held_until && team.held_until > now ? team.held_until : null;
}

/** Your other ops at the same time (going or maybe), for the warning on signing up. */
export function clashes(op: Op, ops: Op[], me: string): Op[] {
  const end = (o: Op) => o.starts_at + o.length_min * 60_000;
  return ops.filter(
    (o) =>
      o.id !== op.id &&
      (o.state === "posted" || o.state === "live") &&
      o.starts_at < end(op) &&
      op.starts_at < end(o) &&
      o.signups.some((s) => s.member === me && s.answer !== "cant"),
  );
}

let gameList: Promise<string[]> | null = null;
/** Every ship in the game (spec decision 37): the hub's list from members' game files, or
 * in the app, this PC's own. Asked once per page; nothing (an older hub) is fine. */
export function gameShips(): Promise<string[]> {
  gameList ??= fetch("/api/ships")
    .then((r) => (r.ok ? r.json() : []))
    .then((list) => (Array.isArray(list) ? list.filter((x): x is string => typeof x === "string") : []))
    .catch(() => []);
  return gameList;
}

/** Ship names to offer: every ship in the game, and what the fleet is flying and what ops
 * asked for and brought. */
export function knownShips(rows: MemberSummary[], ops: Op[], more: string[] = []): string[] {
  const names = new Set(more);
  for (const r of rows) if (r.ship?.model) names.add(r.ship.model);
  for (const o of ops) {
    for (const s of o.slots) if (s.ship) names.add(s.ship);
    for (const s of o.signups) if (s.ship) names.add(s.ship);
  }
  return [...names].sort((a, b) => a.localeCompare(b));
}

/** Coming up first (live, then soonest), then drafts, then the past (latest first). */
export function sortOps(ops: Op[]): { upcoming: Op[]; drafts: Op[]; past: Op[] } {
  const upcoming = ops
    .filter((o) => o.state === "posted" || o.state === "live")
    .sort((a, b) => Number(b.state === "live") - Number(a.state === "live") || a.starts_at - b.starts_at);
  const drafts = ops.filter((o) => o.state === "draft").sort((a, b) => a.starts_at - b.starts_at);
  const past = ops
    .filter((o) => o.state === "ended" || o.state === "cancelled")
    .sort((a, b) => (b.ended_at ?? b.starts_at) - (a.ended_at ?? a.starts_at));
  return { upcoming, drafts, past };
}

/** A datetime-local input's value for a time, and back. */
export function toLocalInput(ms: number): string {
  const d = new Date(ms - new Date(ms).getTimezoneOffset() * 60_000);
  return d.toISOString().slice(0, 16);
}
export function fromLocalInput(value: string): number | null {
  const t = new Date(value).getTime();
  return Number.isFinite(t) ? t : null;
}

/** The rules an objective can tick itself on (decision 49), as the hub offers them: what the
 * game says directly, or a stable Game.log line. Where someone is and quantum arrivals wait
 * until the game's telemetry gives them directly. */
export const AUTO_KINDS: { kind: AutoRule["kind"]; label: string; value?: "percent" | "count" | "text" }[] = [
  { kind: "in_game", label: "Everyone's in game" },
  { kind: "in_ships", label: "Everyone's in a ship" },
  { kind: "fuel", label: "Everyone's fuel at least", value: "percent" },
  { kind: "left_armistice", label: "Everyone's out of armistice" },
  { kind: "contract", label: "A contract is done", value: "text" },
  { kind: "kills", label: "Kills reach", value: "count" },
];

/** The rule a picker's choice and value make, as the hub takes it (null: ticked by hand). */
export function autoRule(kind: string, value: string | number | null | undefined): AutoRule | null {
  const k = AUTO_KINDS.find((x) => x.kind === kind);
  if (!k) return null;
  if (k.value === "text") return { kind: k.kind, value: String(value ?? "").trim() || null };
  if (k.value) return { kind: k.kind, value: Number(value) || (k.value === "percent" ? 50 : 1) };
  return { kind: k.kind };
}

/** "ticks itself: everyone's fuel at least 90%". */
export function autoText(rule: AutoRule | null | undefined): string | null {
  if (!rule) return null;
  const k = AUTO_KINDS.find((x) => x.kind === rule.kind);
  if (!k) return null;
  const v = rule.value;
  return `${k.label}${k.value === "percent" ? ` ${v}%` : k.value === "count" ? ` ${v}` : k.value === "text" && v ? ` (${v})` : ""}`;
}

/** A slot as the hub takes it (spec decision 36): a crew slot names its ship's slot, and a
 * slot for a named model or a kind of ship sends what it asks for ("combat/medium/"). */
export function slotForHub<T extends { ship_kind: string; parent?: string | null; ship?: string | null; count: number | string }>(
  s: T,
): T & { parent: string | null; ship: string | null; count: number } {
  return {
    ...s,
    parent: s.ship_kind === "crew" ? s.parent || null : null,
    ship: s.ship_kind === "model" || s.ship_kind === "kind" ? (s.ship ?? null) : null,
    count: Number(s.count),
  };
}

/** What's missing from an op plan before it goes to the hub, keyed by where to say so:
 * "title", "starts", "team:<key>", "slot:<key>". The hub checks the same and more. */
export function planProblems(form: {
  title: string;
  starts: string;
  wings: { key: string; name: string; tag: string }[];
  slots: { key: string; role: string; ship_kind: string; ship: string; count: number | string }[];
}): Map<string, string> {
  const out = new Map<string, string>();
  if (!form.title.trim()) out.set("title", "Give the op a title.");
  if (fromLocalInput(form.starts) === null) out.set("starts", "Pick when it starts.");
  for (const w of form.wings) {
    if (!w.name.trim()) out.set(`team:${w.key}`, "Give the team a name.");
    else if (!/^[A-Z0-9]{2,4}$/.test(w.tag)) out.set(`team:${w.key}`, "Give the team a tag of 2 to 4 letters or digits.");
  }
  for (const s of form.slots) {
    const count = Number(s.count);
    if (!s.role.trim()) out.set(`slot:${s.key}`, "Give the slot a role, like Pilot.");
    else if (s.ship_kind === "model" && !s.ship.trim()) out.set(`slot:${s.key}`, "Name the ship, or choose Any ship.");
    else if (s.ship_kind === "kind" && (!s.ship || s.ship === "//"))
      out.set(`slot:${s.key}`, "Pick a type, a size or the cargo it needs.");
    else if (!Number.isInteger(count) || count < 1 || count > 20) out.set(`slot:${s.key}`, "A slot is for 1 to 20 people.");
  }
  return out;
}

/** The after-action report as text, for Discord or a file. `hub` is the hub's own address,
 * for a link to the op, or null where the page only has this PC's (the app, issue #310). */
export function reportText(op: Pick<Op, "id" | "title" | "commander">, report: OpReport, hub: string | null): string {
  const t = report.totals;
  const clock = (ms: number) => new Date(ms).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  const lines = [
    `**${op.title}**: after-action report`,
    `${opTime(report.started_at)} to ${clock(report.ended_at)} (${lengthText(report.minutes)})${report.commander ? ` · Commander ${report.commander}` : ""}${report.deputy ? ` · Deputy ${report.deputy}` : ""}`,
    [
      t.objectives_of ? `${t.objectives}/${t.objectives_of} objectives` : null,
      `${t.flew} flew`,
      `${t.contracts} contracts`,
      t.earned != null ? `${auec(t.earned)} aUEC` : null,
      `${t.quantum} quantum trips`,
      `${t.kills} kills`,
      `${t.lost} ships lost`,
    ]
      .filter(Boolean)
      .join(" · "),
    ...(report.wings?.length ? [`Wings: ${report.wings.map((w) => `${w.name} (${w.flew} flew)`).join(", ")}`] : []),
    "",
    ...report.people
      // (The commander is listed whether they flew or not. By who they are, not by the word
      // for it: with no slot of their own, their role is the hub's word, "Commander".)
      .filter((p) => p.minutes || (p.member === op.commander && p.wing === null))
      .map(
        (p) =>
          `- **${p.name}**${p.role ? ` (${p.role})` : ""}${p.ships.length ? `, ${shipsText(p)}` : ""}, ${lengthText(p.minutes)}${p.kills ? `, ${p.kills} kills` : ""}${p.lost ? `, ${p.lost} lost` : ""}`,
      ),
  ];
  if (report.timeline.length) {
    lines.push("", ...report.timeline.slice(0, 15).map((e) => `${clock(e.t)} ${e.text}`));
  }
  if (hub) lines.push("", `${hub}/#op=${op.id}`);
  return lines.join("\n");
}
