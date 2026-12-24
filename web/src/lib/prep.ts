// Prep (spec decision 104): what each person gets ready before an op, listed for everyone in
// it, a team or a slot, and answered by each person for themselves: done, not yet, or can't
// with a reason. An item can name a reading the game gives (decoys, fuel); the page reads it
// live from the roster, and what the game says wins wherever it knows. The person's own
// answer counts where it can't tell (not shared, on foot, Game.log only).
import { t, type Key } from "./lang/lang.svelte";
import type { MemberSummary, Op, PrepAnswer, PrepItem, PrepRule } from "./types";

export type PrepState = "done" | "cant" | "not_yet";

/** What the game says about an item's reading for someone: null when it can't tell. */
export interface Reading {
  ok: boolean;
  /** "48 decoys", "fuel 62%". */
  text: string;
}

export interface PrepLine {
  item: PrepItem;
  state: PrepState;
  /** Their own answer, if any (it may be outvoted by the game's reading). */
  answer?: PrepAnswer;
  /** The game's reading, for an item that names one and when it can tell. */
  reading: Reading | null;
  /** Done because the game says so. */
  byGame: boolean;
  /** The reading's own number (decoys, or fuel in percent), for a sentence about it. */
  seen: number | null;
}

export interface PrepGroup {
  /** What tells it from the others: "everyone", or a team's. Never shown. */
  id: string;
  /** "Everyone", "Escort", "Fighter pilot · Escort". */
  title: string;
  lines: PrepLine[];
}

const inGame = (r: MemberSummary | undefined) => r?.presence === "live" || r?.presence === "stale";
const shares = (r: MemberSummary, what: string) => !r.shares || r.shares.includes(what);

/** Who prep asks: everyone taking part (Going or Maybe, not waiting), the commander and the
 * deputy. Mirrors ops.py `crew_ids`. */
export function prepCrew(op: Op): string[] {
  const ids = op.signups.filter((s) => s.answer !== "cant" && !s.waitlist).map((s) => s.member);
  for (const id of [op.commander, op.deputy]) if (id && !ids.includes(id)) ids.push(id);
  return ids;
}

/** The people an item asks: everyone's for the whole crew, a team's for its people, a
 * slot's for that slot's. Mirrors ops.py `prep_people`. */
export function prepPeople(op: Op, item: PrepItem): string[] {
  if (item.wing === null) return prepCrew(op);
  const teamOf = new Map(op.slots.map((s) => [s.id, s.wing]));
  return op.signups
    .filter(
      (s) =>
        s.answer !== "cant" &&
        !s.waitlist &&
        (item.slot !== null ? s.slot === item.slot : s.slot !== null && teamOf.get(s.slot) === item.wing),
    )
    .map((s) => s.member);
}

/** The items that ask this person, in the op's order (everyone's first). */
export function prepItemsFor(op: Op, member: string): PrepItem[] {
  return (op.prep ?? []).filter((p) => prepPeople(op, p).includes(member));
}

/** The game's reading for a rule: null when it can't tell (not in game, not shared, no ship,
 * or the ship doesn't say). */
export function reading(rule: PrepRule, r: MemberSummary | undefined): Reading | null {
  const m = measure(rule, r);
  return m && { ok: m.ok, text: m.text };
}

/** The reading with its number: decoys, or fuel in percent. */
function measure(rule: PrepRule, r: MemberSummary | undefined): (Reading & { n: number }) | null {
  if (!r || !inGame(r) || !r.ship) return null;
  if (rule.kind === "decoys") {
    const n = shares(r, "weapons") ? r.ship.countermeasures?.decoy : undefined;
    return n == null ? null : { ok: n >= rule.value, text: t("prep.reading.decoys", { n }), n };
  }
  const f = shares(r, "ship") ? r.ship.h2_fuel : null;
  const percent = Math.round((f ?? 0) * 100);
  return f == null ? null : { ok: f * 100 >= rule.value, text: t("prep.reading.fuel", { percent: String(percent) }), n: percent };
}

/** Under an item the game can see: what it sees and what the item needs, or, where it can't
 * tell, when the item checks itself off. Null for an item answered by hand. */
export function prepRuleNote(l: PrepLine): string | null {
  const rule = l.item.auto;
  if (!rule) return null;
  const min = String(rule.value);
  if (l.seen === null) return rule.kind === "decoys" ? t("prep.auto.decoys", { min }) : t("prep.auto.fuel", { min });
  return rule.kind === "decoys" ? t("prep.sees.decoys", { n: l.seen, min }) : t("prep.sees.fuel", { percent: String(l.seen), min });
}

/** Beside an item in somebody's list: "(the game sees 12 decoys)". Null when it can't tell. */
export function prepSeen(l: PrepLine): string | null {
  if (!l.item.auto || l.seen === null) return null;
  return l.item.auto.kind === "decoys" ? t("prep.seen.decoys", { n: l.seen }) : t("prep.seen.fuel", { percent: String(l.seen) });
}

/** Where someone stands on one item. The game's reading wins when it can tell: done when it
 * holds; otherwise their can't stands, and a "done" it contradicts is not yet. */
export function prepLine(op: Op, item: PrepItem, member: string, roster: Record<string, MemberSummary>): PrepLine {
  const answer = (op.prep_answers ?? []).find((a) => a.item === item.id && a.member === member);
  const m = item.auto ? measure(item.auto, roster[member]) : null;
  const read = m && { ok: m.ok, text: m.text };
  const seen = m ? m.n : null;
  if (read?.ok) return { item, state: "done", answer, reading: read, byGame: true, seen };
  if (read) return { item, state: answer?.state === "cant" ? "cant" : "not_yet", answer, reading: read, byGame: false, seen };
  return { item, state: answer?.state ?? "not_yet", answer, reading: null, byGame: false, seen };
}

/** Everything that asks someone, each where they stand. */
export function prepLines(op: Op, member: string, roster: Record<string, MemberSummary>): PrepLine[] {
  return prepItemsFor(op, member).map((item) => prepLine(op, item, member, roster));
}

/** Someone's lines in groups: Everyone, then each team (its slots' items titled with the role). */
export function prepGroups(op: Op, lines: PrepLine[]): PrepGroup[] {
  const out: PrepGroup[] = [];
  for (const l of lines) {
    const team = l.item.wing === null ? null : op.wings.find((w) => w.id === l.item.wing);
    const slot = l.item.slot === null ? null : op.slots.find((s) => s.id === l.item.slot);
    const title = !team ? t("prep.group.everyone") : slot ? `${slot.role} · ${team.name}` : team.name;
    // (Everyone's group is known apart from a team somebody named "Everyone".)
    const id = team ? `team:${title}` : "everyone";
    const g = out.find((x) => x.id === id);
    if (g) g.lines.push(l);
    else out.push({ id, title, lines: [l] });
  }
  return out;
}

export interface PrepTally {
  done: number;
  of: number;
  /** Items they can't, and of those not yet acknowledged. */
  cant: PrepLine[];
  unacked: PrepLine[];
  /** When the last of their items was done (all done only), for the op's activity. */
  doneAt: number | null;
}

export function tally(lines: PrepLine[]): PrepTally {
  const done = lines.filter((l) => l.state === "done");
  const cant = lines.filter((l) => l.state === "cant");
  const all = lines.length > 0 && done.length === lines.length;
  // A reading has no time; the person's own answers say when they finished.
  const times = done.map((l) => l.answer?.at ?? 0);
  return {
    done: done.length,
    of: lines.length,
    cant,
    unacked: cant.filter((l) => !l.answer?.ack_by),
    doneAt: all && times.some((at) => at > 0) ? Math.max(...times) : null,
  };
}

/** Each person's tally, for everyone prep asks (people with no items are left out). */
export function prepTallies(op: Op, roster: Record<string, MemberSummary>): Map<string, PrepTally> {
  const out = new Map<string, PrepTally>();
  if (!op.prep?.length) return out;
  for (const id of prepCrew(op)) {
    const lines = prepLines(op, id, roster);
    if (lines.length) out.set(id, tally(lines));
  }
  return out;
}

/** The readings an item can name (ops.py PREP_AUTO), as the planner offers them. Their words
 * are keys by kind (`prep.rule.<kind>.pick`, `.value`); `unit` is the key of what follows the
 * number, and `hint` a number to show in the empty field. */
export const PREP_RULES: { kind: PrepRule["kind"]; unit: Key; max: number; hint: string }[] = [
  { kind: "decoys", unit: "prep.rule.decoys.unit", max: 999, hint: "40" },
  { kind: "fuel", unit: "unit.percent", max: 100, hint: "90" },
];

/** A planner's choice as the hub takes it: null for "ticked by hand", or an empty value. */
export function prepRule(kind: string, value: string | number): PrepRule | null {
  const r = PREP_RULES.find((x) => x.kind === kind);
  const v = Math.round(Number(value));
  return r && value !== "" && Number.isFinite(v) && v >= 1 && v <= r.max ? { kind: r.kind, value: v } : null;
}
