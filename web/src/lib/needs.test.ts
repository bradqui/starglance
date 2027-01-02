import { describe, expect, it } from "vitest";
import { needsAll, needsAt, needsOf, readyJobs, type Needs } from "./needs.svelte";
import type { ToolsState } from "./tools.svelte";

const sale = (id: string, name: string, n?: number) => ({ id, item: "x", name, t: 1, place: null, got: 5, have: 2, n });
const ship = (id: string, name: string, more = {}) => ({ id, name, t: 1, place: null, ...more });
const row = (id: string, name: string, more = {}) => ({ id, name, n: 1, asks: true, wanted: [] as object[], ...more });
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
    const barge = at(row("a", "Kestrel Barge", { wanted }));
    expect(needsAt("cargo", barge)?.line).toBe("Did you buy or rent the Kestrel Barge?");
    expect(needsAt("shopping", barge)?.line, "what its own page asks").toBe("Assign Kestrel Barge to Hauler refit?");
  });
  it("counts each blueprint and faction that couldn't be matched, once there's something to pick from", () => {
    const at = (read: boolean, prints: string[], titles: string[]) =>
      needsAt("cargo", of(tools({ cargo: { blueprints: { read, have: [], unsure: prints.map((name) => ({ name, t: 1, which: [] })) }, reputation: { read, waiting: 0, tracks: [], unsure: titles.map((title) => ({ title, n: 1, t: 1, rep: null, which: [] })) } } })));
    expect(at(true, ["Test Rifle"], [])).toEqual({ n: 1, line: "Select the blueprint: Test Rifle" });
    expect(at(true, [], ["Example Job"])).toEqual({ n: 1, line: "Select the faction: Example Job" });
    expect(at(true, ["Example Job", "Test Rifle"], ["Example Job"])).toEqual({ n: 3, line: "3 questions" });
    expect(at(false, ["Test Rifle"], ["Example Job"])).toBeUndefined();
  });
  it("asks once about all you picked up, and says so at the Ledger", () => {
    const up = (id: string, name: string, more = {}) => row(id, name, { how: "picked_up", ...more });
    const at = (...rows: object[]) => of(tools({ cargo: { bought: { ...NONE, rows } } }));
    expect(needsAt("cargo", at(up("a", "Example Gun")))).toEqual({ n: 1, line: "Is the Example Gun new?" });
    const both = at(up("a", "Example Gun"), up("b", "Example Magazine", { n: 2 }));
    expect(needsAt("cargo", both)).toEqual({ n: 1, line: "Are the 3 items you picked up new?" });
    expect(needsAll(both)).toEqual({ n: 1, line: "1 question" });
    expect(needsAt("cargo", at(up("a", "Example Gun"), row("c", "Kestrel Barge", { how: "bought" })))).toEqual({ n: 2, line: "2 questions" });
    const wanted = [{ need: "l", list: "Hauler refit", n: 1 }];
    const one = at(up("a", "Example Gun", { wanted }), up("b", "Example Pen"));
    expect([needsAll(one)?.n, needsAt("cargo", one)?.line]).toEqual([1, "Are the 2 items you picked up new?"]);
    expect(needsAt("shopping", one)).toEqual({ n: 1, line: "Assign Example Gun to Hauler refit?" });
  });
});
