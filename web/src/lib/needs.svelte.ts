// What's waiting for the player in Tools (spec decision 523.1): refinery jobs that are ready, and the
// questions the tools' own pages ask. A number in the top bar and on a phone's Tools, and a line
// about it where a tool is picked. Worked out here, from what the agent sends its pages anyway.
import type { BlueprintsState } from "./blueprints";
import { asksNew, type BoughtState, type Purchase } from "./bought";
import type { BoardedState } from "./boarded";
import { t } from "./lang/lang.svelte";
import type { ReputationState } from "./reputation";
import type { OreSeen, SaleSeen } from "./sold";
import { TOOLS, type ToolId, type ToolsState } from "./tools.svelte";

/** One question: what one answer settles, however many things it's about. */
export interface Question {
  /** The record it's about. Asked on two tools' pages it has the same one, and counts once. */
  id: string;
  /** What it asks, in a few words; "" where only its page can say. */
  say: () => string;
}
/** What's shown of it somewhere: the number, and the line that says what it is. */
export interface Needing {
  n: number;
  line: string;
}
export interface Needs {
  ready: number;
  asked: Partial<Record<ToolId, Question[]>>;
}

const assign = (p: Purchase): string => (p.name === null ? "" : t("tools.needs.list", { name: p.name, list: p.wanted[0].list }));
/** What you picked up is asked about together (decision 510.1), so that's one question. */
function pickedUp(rows: Purchase[]): string {
  const n = rows.reduce((x, p) => x + p.n, 0);
  return n > 1 ? t("tools.needs.picked", { n }) : rows[0].name === null ? "" : t("ledger.pickup.ask.one", { name: rows[0].name });
}
/** What's asked about what was received: whether it's yours, or else whether it goes to a list that
 * wants it, once you've set lists to ask first. `lists`: at Requisitions, which only asks that, on the
 * line of the list; the ids are the Ledger's, as an answer there is one to both. */
function received(rows: Purchase[], lists = false): Question[] {
  const fresh = rows.filter(asksNew);
  return [
    ...(fresh.length ? [{ id: "picked up", say: () => (lists ? (fresh.length === 1 ? assign(fresh[0]) : "") : pickedUp(fresh)) }] : []),
    ...rows
      .filter((p) => !asksNew(p) && (p.asks || p.wanted?.length))
      .map((p) => ({ id: p.id, say: () => (p.asks && !lists ? (p.name === null ? "" : t("ledger.buy.asks.title", { name: p.name })) : assign(p)) })),
  ];
}
const rowsOf = (tools: ToolsState): Purchase[] => {
  const { bought } = (tools.parts.cargo?.state ?? {}) as Ledger;
  return [...(bought?.rows ?? []), ...(bought?.waiting ?? [])];
};
const sold = (sales: SaleSeen[] = []): Question[] => sales.map((s) => ({ id: s.id, say: () => t("sell.after.ask", { many: (s.n ?? 0) > 1 ? "yes" : "no", n: String(s.n ?? 0), name: s.name }) }));
const ore = (seen: OreSeen | null | undefined): Question[] => (seen ? [{ id: seen.id, say: () => t("sell.ore.ask") }] : []);

interface Ledger {
  bought?: BoughtState;
  boarded?: BoardedState;
  blueprints?: BlueprintsState;
  reputation?: ReputationState;
}
/** Names in the log that the player has to match: once the game's files are read, as there's nothing
 * to pick from before that. */
const unmatched = ({ blueprints, reputation }: Ledger): Question[] => [
  ...(blueprints?.read ? blueprints.unsure : []).map(({ name }) => ({ id: `blueprint ${name}`, say: () => t("tools.needs.blueprint", { name }) })),
  ...(reputation?.read ? reputation.unsure : []).map(({ title }) => ({ id: `faction ${title}`, say: () => t("tools.needs.faction", { title }) })),
];
/** What each tool's own page asks: a tool that asks something new says so here, and the numbers and
 * the lines follow. */
const ASKS: Partial<Record<ToolId, (tools: ToolsState) => Question[]>> = {
  mining: (tools) => ore((tools.parts.mining?.state as { sold_ore?: OreSeen | null } | undefined)?.sold_ore),
  refinery: (tools) => sold(metal(tools)),
  shopping: (tools) => received(rowsOf(tools).filter((p) => p.wanted?.length), true),
  cargo: (tools) => {
    const ledger = (tools.parts.cargo?.state ?? {}) as Ledger;
    const { bought, boarded } = ledger;
    return [
      ...(tools.destroyed ?? []).map((x) => ({ id: x.id, say: () => t("tools.destroyed.label") })),
      ...(boarded?.asks ?? []).map((x) => ({ id: x.id, say: () => t("ledger.boarded.ask.one", { name: x.name }) })),
      ...ore(bought?.sold_ore),
      ...received(rowsOf(tools)),
      ...sold(bought?.sold),
      ...sold(metal(tools)), // (the Ledger asks about these as well)
      ...unmatched(ledger),
    ];
  },
};
const metal = (tools: ToolsState) => (tools.parts.refinery?.state as { sold?: SaleSeen[] } | undefined)?.sold;

const once = (all: Question[]): Question[] => [...new Map(all.map((q) => [q.id, q])).values()];

/** How many refinery jobs are ready to collect. */
export function readyJobs(tools: ToolsState | null, now: number): number {
  const jobs = (tools?.parts.refinery?.state as { jobs?: { ready_at: number }[] } | undefined)?.jobs ?? [];
  return jobs.filter((j) => j.ready_at <= now).length;
}
/** `ask`: questions count. Not in a seat, where they wait, nor where this page can't answer them. */
export function needsOf(tools: ToolsState | null, ready: number, ask: boolean): Needs {
  const asked: Needs["asked"] = {};
  if (tools && ask) for (const { id } of TOOLS) asked[id] = once(ASKS[id]?.(tools) ?? []);
  return { ready, asked };
}

/** What's waiting now: the page that has the tools' state keeps it, and the bars read it. The
 * hub's page never has any. */
export const needs = $state<{ now: Needs }>({ now: { ready: 0, asked: {} } });

function needing(ready: string, n: number, questions: string): Needing | undefined {
  const line = ready && questions ? t("tools.needs.both", { jobs: ready, questions }) : ready || questions;
  return line ? { n, line } : undefined;
}
/** All of it, for Tools itself. Undefined: nothing waits. */
export function needsAll(x: Needs = needs.now): Needing | undefined {
  const { length } = once(Object.values(x.asked).flat());
  return needing(x.ready ? t("tools.needs.jobs", { n: x.ready }) : "", x.ready + length, length ? t("tools.needs.questions", { n: length }) : "");
}
/** One tool's: a question that's alone is said in its words. */
export function needsAt(id: ToolId, x: Needs = needs.now): Needing | undefined {
  const ready = id === "refinery" ? x.ready : 0;
  const asked = x.asked[id] ?? [];
  const alone = !ready && asked.length === 1 ? asked[0].say() : "";
  return needing(ready ? t("tools.needs.ready", { n: ready }) : "", ready + asked.length, alone || (asked.length ? t("tools.needs.questions", { n: asked.length }) : ""));
}
