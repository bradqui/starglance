import { render } from "svelte/server";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { PanelCtx } from "../../lib/context";
import { activeList, holdPlan, listNow } from "../../lib/activelist.svelte";
import type { LayoutPart } from "../../lib/custom/model";
import { madeUp } from "../../lib/custom/preview";
import { sampleTools } from "../../lib/custom/sample";
import type { Offer } from "../../lib/finder.svelte";
import type { FleetConnection } from "../../lib/fleet.svelte";
import { PRESETS, type Layout } from "../../lib/panels";
import { defaultPrefs } from "../../lib/prefs.svelte";
import { view } from "../../lib/remote.svelte";
import type { Line, List, Where } from "../../lib/shopping.svelte";
import { onNow, shownIn, turnTo, waitsFor } from "../../lib/toolpanel.svelte";
import type { ToolsState } from "../../lib/tools.svelte";
import Placed from "../custom/Placed.svelte";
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

describe("the active list in the cockpit (decision 533.1)", () => {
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
    expect(html).toMatch(/1\. Buy at Lorville .*Tallow Shield 0 of 2 · Example Outfitters · 200 Mark obtained … .*2\. Loot .*Thistle Helmet 0 of 2 · Anywhere Mark obtained …/);
  });

  it("asks about what came in, before anything else", () => {
    const asks = { id: "p", t: NOW, n: 1, unit: "count", place: "Lorville", entries: [], counts: [], wanted: [{ need: "a", n: 1 }] };
    expect(shown(tools({ bought: [asks] }))).toMatch(/^Refit Kestrel 0 of 2 Tallow Shield: Received at Lorville: 1\. Assign to this list\? Assign Don't assign/);
  });

  it("only shows, on a device that may not change it, and says so without the plan", () => {
    Object.assign(view, { remote: true });
    expect(shown(tools())).not.toMatch(/Mark obtained|…/);
    holdPlan(null);
    expect(shown(tools())).toContain("Route available on the PC, or on a device with Full control.");
  });

  it("offers to finish a list that's complete, and never does it", () => {
    const met = LINES.map((l) => ({ ...l, met: 2, left: 0 }));
    expect(shown(tools({ lists: [list({ lines: met, met: 2 })] }))).toMatch(/^Refit Kestrel 2 of 2 List complete Finish the list/);
  });

  it("is one line on an op, after a session's", () => {
    const said = (t: ToolsState) => words(render(ToolsLine, { props: { tools: t } }).body);
    expect(said(tools())).toBe("Refit Kestrel: Buy at Lorville How ›");
    expect(said(tools({ mining: true }))).toMatch(/^Quarry: /);
  });
});

describe("more than one thing on (decision 546.1)", () => {
  const board = (t: ToolsState, o: { wing?: boolean; mode?: "center" | "grid"; layout?: Layout } = {}) => {
    const wing = o.wing === false ? null : ({ me: { id: "me" }, roster: {}, ops: [], wings: [] } as unknown as FleetConnection);
    const ctx: PanelCtx = { ...madeUp("flight", NOW), prefs: defaultPrefs(), now: NOW, wing, tools: t };
    return render(Dashboard, { props: { ctx, layout: o.layout ?? [], mode: o.mode ?? "center", fillScreen: true } }).body;
  };
  const tabs = (body: string) => [...body.matchAll(/<button[^>]*data-tab="[^>]*>/g)].map(([b]) => `${/data-tab="(\w+)"/.exec(b)![1]}${b.includes('aria-selected="true"') ? " shown" : ""}`);

  it("has a tab for each in one order, whichever is shown, and Wingmates last", () => {
    expect(tabs(board(tools({ mining: true })))).toEqual(["shopping", "mining shown", "wingmates"]);
    holdPlan(where(0));
    expect(tabs(board(tools({ mining: true })))).toEqual(["shopping shown", "mining", "wingmates"]);
    expect(tabs(board(tools()))).toEqual(["shopping shown", "wingmates"]);
    expect(tabs(board(tools({ mining: true }), { wing: false }))).toEqual(["shopping shown", "mining"]);
  });
  it("says List, and the list's own name as its hint and in the panel", () => {
    holdPlan(where(0));
    const body = board(tools({ mining: true }));
    expect(body).toMatch(/title="Refit Kestrel"[^>]*>(?:(?!<\/button>)[\s\S])*<\/svg>(?:<!--[^>]*-->)*List/);
    expect(shown(tools())).toMatch(/^Refit Kestrel 0 of 2 1\. /);
  });
  it("names what the tabs switch for a screen reader", () => {
    const body = board(tools({ mining: true }));
    const panel = /<div[^>]*role="tabpanel"[^>]*>/.exec(body)![0];
    const id = /id="([^"]+)"/.exec(panel)![1];
    expect(panel).toContain('aria-label="Quarry"');
    expect(body.split(`aria-controls="${id}"`)).toHaveLength(4);
    expect(body.match(/role="tab"[^>]*tabindex="0"/g), "one stop for the Tab key").toHaveLength(1);
  });
  it("has a title and no tabs with one thing on", () => {
    const body = board(tools(), { wing: false });
    expect(tabs(body)).toEqual([]);
    expect(body).toMatch(/panel-title[^>]*>List</);
    expect(body).not.toContain("tabpanel");
  });
  it("keeps Wingmates out of a Tools panel the player placed", () => {
    const layout = PRESETS[0].layout.map((s) => (s.id === "tools" ? { ...s, hidden: false } : s));
    expect(tabs(board(tools({ mining: true }), { mode: "grid", layout }))).toEqual(["shopping", "mining shown"]);
  });
  it("has its own pick in each of two panels in a layout of one's own", () => {
    const ctx: PanelCtx = { ...madeUp("flight", NOW), prefs: defaultPrefs(), now: NOW, wing: null, tools: tools({ mining: true }) };
    const at = (id: string) => tabs(render(Placed, { props: { ctx, part: { id, kind: "panel", panel: "tools", x: 0, y: 0, w: 4, h: 4 } as unknown as LayoutPart } }).body);
    turnTo("p1", "shopping", ["mining", "shopping"]);
    expect(at("p1")).toEqual(["shopping shown", "mining"]);
    expect(at("p2")).toEqual(["shopping", "mining shown"]);
  });
  it("knows what waits for the player", () => {
    const t = tools({ mining: true });
    expect([waitsFor("shopping", t), waitsFor("mining", t), waitsFor("wingmates", t)]).toEqual([false, true, false]);
    holdPlan(where(0));
    expect(waitsFor("shopping", t)).toBe(true);
    (t.parts.mining.state as { ships: { mined_since_ms: number }[] }).ships[0].mined_since_ms = 0;
    expect(waitsFor("mining", { ...t })).toBe(false);
    expect(waitsFor("mining", { ...t, end_offer: true }), "the game closed").toBe(true);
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
