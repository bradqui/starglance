import { render } from "svelte/server";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { PanelCtx } from "../../lib/context";
import { activeList, holdPlan, listNow } from "../../lib/activelist.svelte";
import { madeUp } from "../../lib/custom/preview";
import { sampleTools } from "../../lib/custom/sample";
import type { Offer } from "../../lib/finder.svelte";
import type { FleetConnection } from "../../lib/fleet.svelte";
import { defaultPrefs } from "../../lib/prefs.svelte";
import { view } from "../../lib/remote.svelte";
import type { Line, List, Where } from "../../lib/shopping.svelte";
import { onNow, shownIn, turnTo } from "../../lib/toolpanel.svelte";
import type { ToolsState } from "../../lib/tools.svelte";
import Dashboard from "../Dashboard.svelte";
import ToolsLine from "./ToolsLine.svelte";
import ToolsPanel from "./ToolsPanel.svelte";

const NOW = 1_800_000_000_000;
const words = (body: string) => body.split(/[<>]/).filter((_, i) => i % 2 === 0).join(" ").replace(/\s+/g, " ").trim();
const line = (id: string, what: string, o: Partial<Line> = {}): Line => ({
  ...{ id, what, kind: "item", unit: "count", section: "Systems", category: "", ref: id, amount: 2, met: 0, left: 2, how: null, got: [], have: [] },
  ...o,
});
const offer = (place: string, ring: number): Offer => ({ at: 1, shop: "Example Outfitters", place, planet: "", system: "Stanton", ring, price: 100, t: NOW, way: "buy", source: "uex", old: false, before: false });
const LINES = [line("a", "Tallow Shield"), line("b", "Thistle Helmet", { how: { t: "loot" } })];
const list = (o: Partial<List> = {}): List => ({ id: "l", name: "Refit Kestrel", done: false, active: true, closed: null, lines: LINES, materials: [], met: 0, spent: 0, ...o });
const where = (ring = 2): Where => ({ list: "l", priced: true, located: true, here: "Lorville", items: {}, offers: { a: offer("Lorville", ring) }, renew: [], cost: 200, stops: 1 });
const tools = (o: { lists?: List[]; mining?: boolean; bought?: object[] } = {}): ToolsState => {
  const t = sampleTools(NOW);
  const shopping = { id: "shopping", state: { lists: o.lists ?? [list()], undo: null } };
  const cargo = { id: "cargo", state: { bought: { rows: o.bought ?? [] } } };
  return { ...t, running: o.mining ? t.running : null, parts: { ...t.parts, shopping, cargo } } as unknown as ToolsState;
};
const shown = (t: ToolsState) => words(render(ToolsPanel, { props: { ctx: { tools: t, now: NOW } } }).body);

beforeEach(() => holdPlan(where()));
afterEach(() => {
  holdPlan(null);
  Object.assign(view, { remote: false, full: false });
});

describe("the active list in the cockpit (decision LPA.1)", () => {
  it("is the one that's marked, while it's open", () => {
    expect(activeList(tools())?.id).toBe("l");
    expect(activeList(tools({ lists: [list({ active: false })] }))).toBeNull();
    expect(activeList(tools({ lists: [list({ done: true })] }))).toBeNull();
    expect(listNow(null)).toBeNull();
  });

  it("comes after a mining session, and before it where something can be done for it", () => {
    expect(onNow(tools())).toEqual(["shopping"]);
    expect(onNow(tools({ mining: true }))).toEqual(["mining", "shopping"]);
    holdPlan(where(0));
    expect(onNow(tools({ mining: true }))).toEqual(["shopping", "mining"]);
    holdPlan(null);
    const asks = { id: "p", t: NOW, n: 1, unit: "count", place: "Lorville", entries: [], counts: [], wanted: [{ need: "a", n: 1 }] };
    expect(onNow(tools({ mining: true, bought: [asks] })), "the log asks").toEqual(["shopping", "mining"]);
  });

  it("has How's steps, with what completes them", () => {
    const html = shown(tools());
    expect(html).toMatch(/1\. Buy at Lorville .*Tallow Shield 0 of 2 · Example Outfitters · 200 Mark obtained … .*2\. Loot .*Thistle Helmet 0 of 2 · Anywhere Mark obtained … 0 of 2/);
  });

  it("asks about what came in, before anything else", () => {
    const asks = { id: "p", t: NOW, n: 1, unit: "count", place: "Lorville", entries: [], counts: [], wanted: [{ need: "a", n: 1 }] };
    expect(shown(tools({ bought: [asks] }))).toMatch(/^Tallow Shield: Received at Lorville: 1\. Assign to this list\? Assign Don't assign/);
  });

  it("only shows, on a device that may not change it, and says so without the plan", () => {
    Object.assign(view, { remote: true });
    expect(shown(tools())).not.toMatch(/Mark obtained|…/);
    holdPlan(null);
    expect(shown(tools())).toContain("Route available on the PC, or on a device with Full control.");
  });

  it("offers to finish a list that's complete, and never does it", () => {
    const met = LINES.map((l) => ({ ...l, met: 2, left: 0 }));
    expect(shown(tools({ lists: [list({ lines: met, met: 2 })] }))).toMatch(/List complete Finish the list 2 of 2/);
  });

  it("is one line on an op, after a session's", () => {
    const said = (t: ToolsState) => words(render(ToolsLine, { props: { tools: t } }).body);
    expect(said(tools())).toBe("Refit Kestrel: Buy at Lorville How ›");
    expect(said(tools({ mining: true }))).toMatch(/^Quarry: /);
  });
});

describe("more than one thing on", () => {
  const titles = (t: ToolsState) => {
    const wing = { me: { id: "me" }, roster: {}, ops: [], wings: [] } as unknown as FleetConnection;
    const ctx: PanelCtx = { ...madeUp("flight", NOW), prefs: defaultPrefs(), now: NOW, wing, tools: t };
    const { body } = render(Dashboard, { props: { ctx, layout: [], mode: "center", fillScreen: true } });
    return [...body.matchAll(/panel-title[^>]*>([^<]*)<\/span>(?:<!--[^>]*-->|\s)*(?:<span class="links[^>]*>([\s\S]*?)<\/span>)?/g)].map((m) => [m[1], m[2] ? words(m[2]) : ""]).filter((m) => m[1]);
  };
  it("is one press away in the title bar, and so is Wingmates in a fleet", () => {
    expect(titles(tools({ mining: true }))).toEqual([["Quarry", "Refit Kestrel Wingmates Open ›"]]);
    expect(titles(tools())).toEqual([["Refit Kestrel", "Wingmates How ›"]]);
  });
  it("stays at what was picked until something else is on, for each panel by itself", () => {
    turnTo("one", "shopping", ["mining", "shopping"]);
    expect(shownIn("one", ["mining", "shopping"])).toBe("shopping");
    expect(shownIn("one", ["shopping", "mining"]), "another order is the same things").toBe("shopping");
    expect(shownIn("two", ["mining", "shopping"])).toBe("mining");
    expect(shownIn("one", ["mining"])).toBe("mining");
    expect(shownIn("one", [])).toBeUndefined();
  });
});
