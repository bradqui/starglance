import { render } from "svelte/server";
import { afterEach, describe, expect, it } from "vitest";
import type { PanelCtx } from "../../lib/context";
import { madeUp } from "../../lib/custom/preview";
import { sampleTools } from "../../lib/custom/sample";
import type { FleetConnection } from "../../lib/fleet.svelte";
import { PRESETS, type Layout } from "../../lib/panels";
import { defaultPrefs } from "../../lib/prefs.svelte";
import { view } from "../../lib/remote.svelte";
import type { ToolsState } from "../../lib/tools.svelte";
import Dashboard from "../Dashboard.svelte";
import ToolsLine from "./ToolsLine.svelte";
import ToolsPanel from "./ToolsPanel.svelte";

const NOW = 1_800_000_000_000;
const words = (body: string) => body.split(/[<>]/).filter((_, i) => i % 2 === 0).join(" ").split(/\s+/).join(" ");
const shown = (tools: ToolsState | null) => words(render(ToolsPanel, { props: { ctx: { tools, now: NOW } } }).body);
afterEach(() => Object.assign(view, { remote: false, full: false }));

describe("the Tools panel", () => {
  it("has the fill, the reminder, and the ways to update", () => {
    const some = shown(sampleTools(NOW));
    for (const x of ["28.3", "/ 48.0 SCU", "9m since update", "Prospector", "Mined 41.2 SCU ≈ 186k aUEC", "Inert 24%", "1h 12m in the game", "Update contents", "Capture in 5 s", "End session"]) expect(some).toContain(x);
  });
  it("says it's nearly full, and that the game closed", () => {
    const t = sampleTools(NOW);
    (t.parts.mining.state as { ships: { fill: number }[] }).ships[0].fill = 47;
    expect(shown(t)).toContain("Nearly full · 9m since update");
    const closed = shown({ ...t, end_offer: true });
    expect(closed).toContain("Game closed.");
    expect(closed).not.toContain("Capture in");
  });
  it("captures at once from a device, and has only End session on one without Full control", () => {
    Object.assign(view, { remote: true, full: true });
    expect(shown(sampleTools(NOW))).toContain("Capture Cargo");
    view.full = false;
    const some = shown(sampleTools(NOW));
    expect(some).toContain("28.3");
    expect(some).not.toContain("Update contents");
    expect(some).toContain("End session");
  });
  it("offers to start a session where it stays without one", () => {
    expect(shown({ ...sampleTools(NOW), running: null })).toContain("No session running Start a mining session");
    expect(shown(null)).not.toContain("Start");
  });
  it("is one line on an op", () => {
    expect(words(render(ToolsLine, { props: { tools: sampleTools(NOW) } }).body)).toContain("Quarry: 28.3 / 48.0 SCU · 9m since update Update contents");
    expect(words(render(ToolsLine, { props: { tools: { ...sampleTools(NOW), running: null } } }).body).trim()).toBe("");
  });
});

describe("its place in the cockpit", () => {
  const titles = (o: { tools?: ToolsState | null; mode?: "grid" | "center" | "deck"; layout?: Layout; fill?: boolean; wing?: boolean }) => {
    const wing = o.wing ? ({ me: { id: "me" }, roster: {}, ops: [], wings: [] } as unknown as FleetConnection) : null;
    const ctx: PanelCtx = { ...madeUp("flight", NOW), prefs: defaultPrefs(), now: NOW, wing, tools: o.tools };
    const { body } = render(Dashboard, { props: { ctx, layout: o.layout ?? PRESETS[0].layout, mode: o.mode ?? "center", fillScreen: o.fill ?? true } });
    // A title, or the tab that's shown (decision TAB.1).
    return [...body.matchAll(/panel-title[^>]*>([^<]*)<|aria-selected="true"[^>]*>(?:(?!<\/button>)[\s\S])*?<\/svg>(?:<!--[^>]*-->)*([^<]*)</g)].map((m) => m[1] ?? m[2]);
  };
  const on = sampleTools(NOW);
  const off = { ...on, running: null };
  it("takes Wingmates' place while a session runs", () => {
    for (const mode of ["center", "grid"] as const) {
      expect(titles({ tools: off, mode, wing: true })).toContain("Wingmates");
      expect(titles({ tools: on, mode, wing: true })).toEqual(expect.arrayContaining(["Quarry"]));
      expect(titles({ tools: on, mode, wing: true })).not.toContain("Wingmates");
      expect(titles({ tools: on, mode })).toContain("Quarry");
      expect(titles({ tools: off, mode })).not.toContain("Quarry");
      expect(titles({ tools: undefined, mode }), "somebody else's").not.toContain("Quarry");
    }
  });
  it("comes first where the panels are stacked", () => {
    for (const mode of ["center", "grid"] as const) expect(titles({ tools: on, mode, fill: false })[0]).toBe("Quarry");
  });
  it("leaves Wingmates alone where the player gave it a place in their Grid", () => {
    const layout = PRESETS[0].layout.map((s) => (s.id === "tools" ? { ...s, hidden: false } : s));
    const both = titles({ tools: on, mode: "grid", layout, wing: true });
    expect(both).toEqual(expect.arrayContaining(["Quarry", "Wingmates"]));
    expect(both.filter((x) => x === "Quarry")).toHaveLength(1);
    expect(titles({ tools: off, mode: "grid", layout, wing: true })).not.toContain("Tools");
  });
});
