import { describe, expect, it } from "vitest";
import { needsAll, needsAt, needsOf, readyJobs, type Needs } from "./needs.svelte";
import type { ToolsState } from "./tools.svelte";

const sale = (id: string, name: string, n?: number) => ({ id, item: "x", name, t: 1, place: null, got: 5, have: 2, n });
const ship = (id: string, name: string, more = {}) => ({ id, name, t: 1, place: null, ...more });
const row = (id: string, name: string, more = {}) => ({ id, name, asks: true, wanted: [] as object[], ...more });
function tools(parts: Record<string, unknown>, more: Partial<ToolsState> = {}): ToolsState {
  return { parts: Object.fromEntries(Object.entries(parts).map(([id, state]) => [id, { id, state }])), ...more } as unknown as ToolsState;
}
const of = (state: ToolsState | null, ask = true, now = 100): Needs => needsOf(state, readyJobs(state, now), ask);
const NONE = { rows: [], waiting: [], sold: [], sold_ore: null };

describe("what waits in Tools (523.1)", () => {
  it("is nothing without anything, from an older agent or none", () => {
    for (const state of [null, tools({}), tools({ cargo: {}, refinery: {}, mining: {} }), tools({ cargo: { bought: NONE }, refinery: { jobs: [] } })]) {
      expect(needsAll(of(state))).toBeUndefined();
      expect(needsAt("cargo", of(state))).toBeUndefined();
    }
  });
  it("counts a refinery job from when it's ready", () => {
    const state = tools({ refinery: { jobs: [{ ready_at: 100 }, { ready_at: 101 }] } });
    expect(readyJobs(state, 99)).toBe(0);
    expect(needsAll(of(state))).toEqual({ n: 1, line: "1 refinery job ready" });
    expect(needsAt("refinery", of(state, true, 101))).toEqual({ n: 2, line: "2 jobs ready" });
    expect(needsAt("cargo", of(state))).toBeUndefined();
  });
  it("has only the job in a seat, and no question where it can't be answered", () => {
    const state = tools({ refinery: { jobs: [{ ready_at: 1 }] }, cargo: { bought: { ...NONE, sold: [sale("s", "Example Scrap")] } } });
    expect(needsAll(of(state))).toEqual({ n: 2, line: "1 refinery job ready, 1 question" });
    expect(needsAll(of(state, false))).toEqual({ n: 1, line: "1 refinery job ready" });
    expect(needsAt("cargo", of(state, false))).toBeUndefined();
  });
  it("says a question that's alone in its words, and counts several", () => {
    const at = (bought: object, more = {}) => needsAt("cargo", of(tools({ cargo: { bought: { ...NONE, ...bought }, ...more } })));
    expect(at({ sold: [sale("s", "Example Scrap")] })).toEqual({ n: 1, line: "Confirm sale: Example Scrap" });
    expect(at({ sold: [sale("s", "Example Pen", 3)] })?.line).toBe("Confirm sale: 3 × Example Pen");
    expect(at({ rows: [row("a", "Kestrel Barge")] })?.line).toBe("Did you buy or rent the Kestrel Barge?");
    expect(at({ rows: [row("a", "Kestrel Barge", { asks: false })] })).toBeUndefined();
    expect(at({}, { boarded: { asks: [ship("b", "Kestrel Kite")], by_itself: [ship("c", "Kestrel Barge")] } })).toEqual({ n: 1, line: "Do you own the Kestrel Kite?" });
    expect(at({ waiting: [row("a", "Kestrel Barge")], sold: [sale("s", "Example Scrap"), sale("u", "Example Pen", 1)] })).toEqual({ n: 3, line: "3 questions" });
    expect(needsAll(of(tools({}, { destroyed: [{ id: "d" }] as ToolsState["destroyed"] })))).toEqual({ n: 1, line: "1 question" });
  });
  it("counts a question once that two tools ask, and says it at both", () => {
    const seen = { id: "o", t: 1, place: null, ships: ["1"] };
    const x = of(tools({ mining: { sold_ore: seen }, refinery: { jobs: [], sold: [sale("m", "Example Metal")] }, cargo: { bought: { ...NONE, sold_ore: seen } } }));
    expect(needsAll(x)).toEqual({ n: 2, line: "2 questions" });
    expect(needsAt("mining", x)).toEqual({ n: 1, line: "Confirm raw ore sale" });
    expect(needsAt("refinery", x)?.line).toBe("Confirm sale: Example Metal");
    expect(needsAt("cargo", x)?.n).toBe(2);
  });
  it("counts what a list wants, at the Ledger and at Requisitions, and once in all", () => {
    const wanted = [{ need: "l", list: "Hauler refit", n: 1 }];
    const at = (...rows: object[]) => of(tools({ cargo: { bought: { ...NONE, rows } } }));
    const one = at(row("a", "Brightwater Cooler", { asks: false, wanted }));
    for (const id of ["cargo", "shopping"] as const) expect(needsAt(id, one)).toEqual({ n: 1, line: "Assign Brightwater Cooler to Hauler refit?" });
    expect(needsAll(one)).toEqual({ n: 1, line: "1 question" });
    expect(needsAll(at(row("a", "Kestrel Barge", { wanted })))?.n, "whose it is comes first").toBe(1);
    expect(needsAt("cargo", at(row("a", "Kestrel Barge", { wanted })))?.line).toBe("Did you buy or rent the Kestrel Barge?");
    const picked = at(row("a", "Example Gun", { how: "example_way", wanted }), row("b", "Example Pen", { how: "example_way" }));
    expect([needsAll(picked)?.n, needsAt("shopping", picked)?.n, needsAt("cargo", picked)?.n]).toEqual([1, 1, 1]);
  });
  it("counts as one what's asked together, whatever way it came", () => {
    const rows = [row("a", "Example Gun", { how: "example_way" }), row("b", "Example Pen", { how: "example_way" }), row("c", "Kestrel Barge", { how: "bought" }), row("d", "Kestrel Kite", { how: "bought" })];
    expect(needsAt("cargo", of(tools({ cargo: { bought: { ...NONE, rows } } })))).toEqual({ n: 3, line: "3 questions" });
    expect(needsAt("cargo", of(tools({ cargo: { bought: { ...NONE, rows: rows.slice(0, 2) } } })))).toEqual({ n: 1, line: "1 question" });
  });
});
