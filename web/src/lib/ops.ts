// Ops on the page (spec decision 36): labels, times, who's where, and what you may do.
import { kindText } from "./fleetyards";
import { auec } from "./format";
import { nameWords } from "./holo/models";
import { listed, maybe, t, wants, when, type Key } from "./lang/lang.svelte";
import type { Account, AutoRule, MemberSummary, Op, OpAnswer, OpKind, OpReport, OpState } from "./types";

export const OP_KINDS: OpKind[] = ["cargo", "mining", "salvage", "bounty", "combat", "rescue", "training", "social"];
/** The game's server regions as the hub takes them, each with the key of its name. */
const REGION_NAMES = {
  US: "opstate.region.us",
  EU: "opstate.region.eu",
  Asia: "opstate.region.asia",
  Australia: "opstate.region.australia",
} as const satisfies Record<string, Key>;
export const REGIONS: string[] = Object.keys(REGION_NAMES);
export const OP_ANSWERS: OpAnswer[] = ["going", "maybe", "cant"];

// Words by id, looked up where they're drawn (decision 326.1). An id this page doesn't know
// (a newer hub's) shows as it came.
/** An op's kind: "Cargo". */
export function kindName(kind: string): string {
  return maybe(`opstate.kind.${kind}`) ?? kind;
}
/** A server region: "EU". */
export function regionName(region: string): string {
  return Object.hasOwn(REGION_NAMES, region) ? t(REGION_NAMES[region as keyof typeof REGION_NAMES]) : region;
}
/** An op's state: "Draft", "Canceled". */
export function stateName(state: OpState): string {
  return maybe(`opstate.state.${state}`) ?? state;
}
/** A sign-up's answer: "Going", "Maybe", "Can't". */
export function answerName(answer: OpAnswer): string {
  return maybe(`ops.answer.${answer}`) ?? answer;
}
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
  return when(ms, {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** "20:00" in your own time. */
export function opClock(ms: number): string {
  return when(ms, { hour: "2-digit", minute: "2-digit" });
}

/** Where an op stands in time, as a case and the length of time that goes with it: a sentence
 * about it is a whole message for each case, never this one's words put into another. */
export function opWhenCase(op: Op, now: number): { id: "live_for" | "live" | "ended" | "cancelled" | "in" | "overdue"; span: string } {
  if (op.state === "live") return op.started_at ? { id: "live_for", span: span(now - op.started_at) } : { id: "live", span: "" };
  if (op.state === "ended" || op.state === "cancelled") return { id: op.state, span: "" };
  const d = op.starts_at - now;
  return d >= 0 ? { id: "in", span: span(d) } : { id: "overdue", span: span(-d) };
}

/** "in 2h 10m", "in 3 days", "started 20m ago". */
export function opWhen(op: Op, now: number): string {
  const w = opWhenCase(op, now);
  if (w.id === "live_for") return t("ops.when.live_for", { span: w.span });
  if (w.id === "in") return t("ops.when.in", { span: w.span });
  if (w.id === "overdue") return t("ops.when.overdue", { span: w.span });
  return t(`ops.when.${w.id}`);
}

/** A length of time in a few words: "20m", "2h 10m", "3 days". */
export function span(ms: number): string {
  const m = Math.round(ms / 60_000);
  if (m < 48 * 60) return lengthText(m);
  return t("ops.length.days", { n: Math.round(m / 1440) });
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
  // (The numbers go as text: they're written as they always were, with no thousands.)
  const h = String(Math.floor(min / 60));
  const m = String(min % 60);
  if (min < 60) return t("ops.length.minutes", { m: String(min) });
  return min % 60 ? t("ops.length.hours_minutes", { h, m }) : t("ops.length.hours", { h });
}

/** What a slot asks for, in words. */
export function shipText(slot: Slot, op: Op): string {
  if (slot.ship_kind === "model") return slot.ship ?? t("ops.ship.a_ship");
  if (slot.ship_kind === "kind") return kindText(slot.ship);
  if (slot.ship_kind === "foot") return t("ops.ship.foot");
  if (slot.ship_kind === "crew") {
    const parent = op.slots.find((s) => s.id === slot.parent);
    if (parent?.ship_kind === "model" && parent.ship) return t("ops.ship.crew_on", { ship: parent.ship });
    return parent?.role ? t("ops.ship.crew_for", { role: parent.role.toLowerCase() }) : t("ops.ship.crew");
  }
  return t("ops.ship.any");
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

/** "Wolf only until Tue 25 Nov, 20:00": a team's places, held for the wing it was brought
 * from. `wing` is that wing's name, or null when it's gone. */
export function heldText(wing: string | null, until: number): string {
  return wing != null ? t("ops.held", { wing, time: opTime(until) }) : t("ops.held_gone", { time: opTime(until) });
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
  const ms = new Date(value).getTime();
  return Number.isFinite(ms) ? ms : null;
}

export type AutoKind = Exclude<AutoRule["kind"], "arrive" | "quantum">;
/** The rules an objective can tick itself on (decision 49), as the hub offers them: what the
 * game says directly, or a stable Game.log line. Where someone is and quantum arrivals wait
 * until the game's telemetry gives them directly. Their words are keys by kind: `autoText`,
 * and `ops.auto.pick.<kind>` in the picker. */
export const AUTO_KINDS: { kind: AutoKind; value?: "percent" | "count" | "text" }[] = [
  { kind: "in_game" },
  { kind: "in_ships" },
  { kind: "fuel", value: "percent" },
  { kind: "left_armistice" },
  { kind: "contract", value: "text" },
  { kind: "kills", value: "count" },
];

/** The rule a picker's choice and value make, as the hub takes it (null: ticked by hand). */
export function autoRule(kind: string, value: string | number | null | undefined): AutoRule | null {
  const k = AUTO_KINDS.find((x) => x.kind === kind);
  if (!k) return null;
  if (k.value === "text") return { kind: k.kind, value: String(value ?? "").trim() || null };
  if (k.value) return { kind: k.kind, value: Number(value) || (k.value === "percent" ? 50 : 1) };
  return { kind: k.kind };
}

/** A rule in words, with its value: "Everyone's fuel at least 90%". */
export function autoText(rule: AutoRule | null | undefined): string | null {
  const v = rule?.value;
  switch (rule?.kind) {
    case "in_game":
      return t("ops.auto.in_game");
    case "in_ships":
      return t("ops.auto.in_ships");
    case "fuel":
      return t("ops.auto.fuel", { value: String(v) });
    case "left_armistice":
      return t("ops.auto.left_armistice");
    case "contract":
      return t("ops.auto.contract", { named: v ? "yes" : "no", name: String(v ?? "") });
    case "kills":
      return t("ops.auto.kills", { value: String(v) });
    default: // by hand, or a rule this page doesn't offer
      return null;
  }
}

/** The same on an objective's line, after what else is said of it: "checks itself off:
 * everyone's fuel at least 90%". */
export function autoNote(rule: AutoRule | null | undefined): string | null {
  const v = rule?.value;
  switch (rule?.kind) {
    case "in_game":
      return t("ops.auto.note.in_game");
    case "in_ships":
      return t("ops.auto.note.in_ships");
    case "fuel":
      return t("ops.auto.note.fuel", { value: String(v) });
    case "left_armistice":
      return t("ops.auto.note.left_armistice");
    case "contract":
      return t("ops.auto.note.contract", { named: v ? "yes" : "no", name: String(v ?? "").toLowerCase() });
    case "kills":
      return t("ops.auto.note.kills", { value: String(v) });
    default:
      return null;
  }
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
  if (!form.title.trim()) out.set("title", t("planner.problem.title"));
  if (fromLocalInput(form.starts) === null) out.set("starts", t("planner.problem.starts"));
  for (const w of form.wings) {
    if (!w.name.trim()) out.set(`team:${w.key}`, t("planner.problem.team_name"));
    else if (!/^[A-Z0-9]{2,4}$/.test(w.tag)) out.set(`team:${w.key}`, t("planner.problem.team_tag"));
  }
  for (const s of form.slots) {
    const count = Number(s.count);
    if (!s.role.trim()) out.set(`slot:${s.key}`, t("planner.problem.slot_role"));
    else if (s.ship_kind === "model" && !s.ship.trim()) out.set(`slot:${s.key}`, t("planner.problem.slot_ship"));
    else if (s.ship_kind === "kind" && (!s.ship || s.ship === "//"))
      out.set(`slot:${s.key}`, t("planner.problem.slot_kind"));
    else if (!Number.isInteger(count) || count < 1 || count > 20) out.set(`slot:${s.key}`, t("planner.problem.slot_count"));
  }
  return out;
}

/** A line's code as the hub makes them (ops.py `LINES`): `kill_ship`. */
const LINE = /^[a-z][a-z0-9]*(_[a-z0-9]+)*$/;

/** One of a line's values as words: a name, a ship or a place as it came, several people as
 * the language lists them, and null, a member who has since deleted their account, in the
 * page's own words. Undefined when it's none of those. */
function lineValue(v: unknown): string | undefined {
  if (v === null) return t("opreport.former");
  if (typeof v === "string") return v;
  if (!Array.isArray(v) || !v.length) return undefined;
  const names: string[] = [];
  for (const one of v) {
    if (one !== null && typeof one !== "string") return undefined;
    names.push(one ?? t("opreport.former"));
  }
  return listed(names);
}

/** A line of a report's timeline in the language on show (decision 374.1). The hub keeps each
 * as an English sentence, `text`, with the code that names the sentence and the values that
 * were filled in beside it; the page has that code's words as the key `opreport.line.<code>`
 * (held to the hub's list by tests/hub/test_report_lines.py and lang-report.test.ts). A line
 * without a code (an older hub, a report written before), with a code this page doesn't have,
 * or whose values didn't all come is shown as it came. */
export function lineText(e: OpReport["timeline"][number]): string {
  const { code, values } = e;
  if (typeof code !== "string" || code.length > 40 || !LINE.test(code)) return e.text;
  if (!values || typeof values !== "object" || Array.isArray(values)) return e.text;
  const key = `opreport.line.${code}`;
  const asked = wants(key);
  if (!asked) return e.text;
  const got: Record<string, string> = {};
  for (const name of asked) {
    const v = Object.hasOwn(values, name) ? lineValue(values[name]) : undefined;
    if (v === undefined) return e.text;
    got[name] = v;
  }
  return maybe(key, got) ?? e.text;
}

/** A person's role in a report. Someone with a slot has its role, the planner's own words.
 * For someone without one the hub writes a word of its own, "Commander" or "Deputy": that is
 * said here in the language on show, told by who they are and not by the hub's word (an op
 * that ended keeps its commander and deputy), so reports written before read the same. */
export function reportRole(op: Pick<Op, "commander"> & { deputy?: string | null }, p: OpReport["people"][number]): string | null {
  if (p.wing === null && p.role) {
    if (p.member === op.commander) return t("opreport.role.commander");
    if (op.deputy && p.member === op.deputy) return t("opreport.role.deputy");
  }
  return p.role;
}

/** Who commanded, by name. One who has since deleted their account is "a former member" in
 * the report, in the hub's English, and `former` says which: said here in the page's words. */
export function reportCommand(report: OpReport): { commander: string | null; deputy: string | null } {
  const name = (who: "commander" | "deputy") => (report[who] && report.former?.includes(who) ? t("opreport.former") : (report[who] ?? null));
  return { commander: name("commander"), deputy: name("deputy") };
}

/** The after-action report as text, for Discord or a file. `hub` is the hub's own address,
 * for a link to the op, or null where the page only has this PC's (the app, issue #310). */
export function reportText(op: Pick<Op, "id" | "title" | "commander"> & { deputy?: string | null }, report: OpReport, hub: string | null): string {
  // (All of it in the language of whoever copies it, the timeline's lines too: `lineText`.)
  const totals = report.totals;
  const { commander, deputy } = reportCommand(report);
  const lines = [
    t("opreport.text.title", { title: op.title }),
    t("opreport.text.when", {
      from: opTime(report.started_at),
      to: opClock(report.ended_at),
      length: lengthText(report.minutes),
      has_commander: commander ? "yes" : "no",
      commander: commander ?? "",
      has_deputy: deputy ? "yes" : "no",
      deputy: deputy ?? "",
    }),
    [
      totals.objectives_of ? t("opreport.text.objectives", { done: String(totals.objectives), of: String(totals.objectives_of) }) : null,
      t("opreport.text.flew", { n: totals.flew }),
      t("opreport.text.contracts", { n: totals.contracts }),
      totals.earned != null ? t("opreport.text.earned", { amount: auec(totals.earned) }) : null,
      t("opreport.text.quantum", { n: totals.quantum }),
      t("opreport.text.kills", { n: totals.kills }),
      t("opreport.text.lost", { n: totals.lost }),
    ]
      .filter(Boolean)
      .join(" · "),
    ...(report.wings?.length
      ? [t("opreport.text.wings", { list: report.wings.map((w) => t("opreport.text.wing", { name: w.name, n: w.flew })).join(", ") })]
      : []),
    "",
    ...report.people
      // (The commander is listed whether they flew or not. By who they are, not by the word
      // for it: with no slot of their own, their role is the hub's word, "Commander".)
      .filter((p) => p.minutes || (p.member === op.commander && p.wing === null))
      .map((p) => ({ ...p, role: reportRole(op, p) }))
      .map(
        (p) =>
          `- **${p.name}**${p.role ? ` (${p.role})` : ""}${p.ships.length ? `, ${shipsText(p)}` : ""}, ${lengthText(p.minutes)}${p.kills ? `, ${t("opreport.text.kills", { n: p.kills })}` : ""}${p.lost ? `, ${t("opreport.text.person_lost", { n: p.lost })}` : ""}`,
      ),
  ];
  if (report.timeline.length) {
    lines.push("", ...report.timeline.slice(0, 15).map((e) => `${opClock(e.t)} ${lineText(e)}`));
  }
  if (hub) lines.push("", `${hub}/#op=${op.id}`);
  return lines.join("\n");
}
