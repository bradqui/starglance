// The active list (spec decision LPA.1): the one list of Requisitions that the cockpit shows. Which
// one it is comes with the lists; where to go for it is asked here while the cockpit is open, as
// How asks it for the list it shows.

import { justBought, offered, purchases, type Purchase } from "./justbought";
import { lists as prices, openLists } from "./lists.svelte";
import { asPC } from "./remote.svelte";
import { changeShopping, materialsOf, shopping, whereToGo, withPlan, workOn, type CameBy, type Line, type List, type Material, type ShoppingPart, type Where } from "./shopping.svelte";
import { stepsOf, type Step } from "./steps";
import { changeFailed, changeSaid, pickTool, toolCall, type Changed, type ToolsState } from "./tools.svelte";

const partOf = (tools: ToolsState | null | undefined) => (tools?.parts.shopping?.state as ShoppingPart | undefined) ?? null;
export const activeList = (tools: ToolsState | null | undefined): List | null => partOf(tools)?.lists.find((l) => l.active && !l.done) ?? null;

export interface ListNow {
  list: List;
  lines: Line[];
  materials: Material[];
  /** Where to go; null: not known yet, or not this device's to ask. */
  known: Where | null;
  steps: Step[];
  /** What no shop has and nothing else was picked for: only How says more of it. */
  nowhere: number;
  /** What the game's log says you received, for a line of it that asks first (407.1). */
  asks: { line: Line; what: Purchase }[];
  /** Received, in the Ledger. */
  received: Purchase[];
  /** Something can be done for it where you are, or it asks: it comes before whatever else is on. */
  now: boolean;
}

let held = $state.raw<Where | null>(null);
let last: { tools: ToolsState; held: Where | null; out: ListNow | null } | null = null;

/** What the cockpit shows of it. The same answer until the records or the plan change: a panel asks
 * with every reading of the ship. */
export function listNow(tools: ToolsState | null | undefined): ListNow | null {
  if (!tools) return null;
  if (last?.tools === tools && last.held === held) return last.out;
  const list = activeList(tools);
  let out: ListNow | null = null;
  if (list) {
    const known = held?.list === list.id ? held : null;
    const lines = withPlan(list, known);
    const materials = materialsOf(list, known);
    const { steps, nowhere } = stepsOf(lines, materials);
    const received = purchases(tools.parts.cargo?.state);
    const asks = [...lines, ...materials].filter((l) => l.left).flatMap((line) => offered(received, line.id).map((what) => ({ line, what })));
    out = { list, lines, materials, known, steps: known ? steps : [], nowhere: nowhere.length, asks, received, now: !!asks.length || (!!known && !!steps[0]?.now) };
  }
  last = { tools, held, out };
  return out;
}

/** Keeps the plan while the cockpit is open: asked again when the list changed, on any device, when
 * the prices are new, and when you're somewhere else. For the page that shows it (App.svelte). */
export function watchActiveList(at: () => { tools: ToolsState | null | undefined; where: string; on: boolean }): void {
  const list = $derived(activeList(at().tools));
  const on = $derived(at().on && !!list && asPC());
  const wants = $derived(list ? JSON.stringify([list.id, shopping.plan, [...list.lines, ...list.materials].map((l) => [l.id, l.left, l.how, l.quality])]) : "");
  const where = $derived(at().where);
  $effect(() => {
    // (A line's name goes by what else is on the lists.)
    if (on) shopping.part = partOf(at().tools);
  });
  $effect(() => {
    if (on) openLists("shopping").catch(() => {}); // the prices may be due
  });
  $effect(() => {
    void [wants, where, prices.state?.uex.fetched, prices.state?.ready, prices.state?.refineries];
    const id = list?.id;
    if (!on || !id) return;
    let gone = false;
    whereToGo(id, shopping.plan).then(
      (w) => {
        if (!gone) held = w;
      },
      () => {}, // the next change asks again
    );
    return () => (gone = true);
  });
}
/** For tests. */
export const holdPlan = (w: Where | null): void => void (held = w);

/** Requisitions, at this list's How, or at one of its lines. */
export function openHow(list: string, line = "how"): void {
  workOn(list);
  shopping.at = line;
  pickTool("shopping");
  location.hash = "#tools";
}

// ---------------------------------------------------------------- got it

/** Some of it was got: entered at once, unless some came in just now, which may be the same one
 * (407.2): then `ask` has to. */
export function gotSome(received: Purchase[], now: number, l: Line, got: { amount: number; place: string; by?: CameBy; quality?: number }, ask: (more: () => void) => void): void {
  const more = () => void changeShopping({ action: "got", need: l.id, ...got });
  if (justBought(received, l.id, now, got.by)) ask(more);
  else more();
}

/** The player's answer to what the log says: it's for that line, or it isn't for a list. */
export const countFor = (need: string, p: Purchase) => changeShopping({ action: "count", need, purchase: p.id });
export async function notForList(p: Purchase): Promise<void> {
  try {
    const out = await toolCall<Changed>("cargo", { action: "not_for_list", id: p.id });
    // Its Undo is the Ledger's: here it's only said.
    shopping.said = { ...changeSaid(out), undo: null };
  } catch (e) {
    shopping.said = changeFailed(e);
  }
}
