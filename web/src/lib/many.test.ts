import { describe, expect, it } from "vitest";
import { byWhat, type CargoState, type Thing } from "./cargo";
import { ofAll, ofRow, rowsOf, stuck, tick, ticked, unpicked } from "./many";

const thing = (id: string, o: Partial<Thing> = {}): Thing => ({ id, what: id, name: null, kind: "item", n: 1, unit: "count", quality: null, in: null, how: null, place: null, state: "stored", ready: null, source: "entered", t: 0, counted: 0, also: { tools: [], claims: [] }, free: true, removable: true, ...o }) as Thing;
const all = [
  thing("hull", { kind: "ship", name: "Hull", place: "Example Station" }),
  thing("rover", { kind: "ship", name: "Rover", in: "hull", how: "stowed" }),
  thing("kit", { in: "hull", how: "stowed" }),
  thing("gun", { in: "hull", how: "fitted" }),
  thing("pod", { kind: "bag", name: "Pod 2", in: "hull", how: "attached" }),
  thing("ore", { kind: "ore", unit: "SCU", in: "pod" }),
  thing("lamp", { place: "Example Station" }),
  thing("job", { kind: "job", free: false, also: { tools: ["refinery"], claims: [] } }),
];
const by = new Map(all.map((x) => [x.id, x]));
const state = { things: all, places: [] } as unknown as CargoState;

describe("several of the Ledger's things at once", () => {
  it("leaves ships and what's equipped to be picked one by one", () => {
    const rows = byWhat(all);
    expect(ofAll(rows, by).sort()).toEqual(["kit", "lamp"]);
    expect(rows.flatMap((r) => ofRow(r, by)).sort()).toEqual(["gun", "hull", "kit", "lamp", "pod", "rover"]);
  });
  it("says why something can't be picked", () => {
    expect(stuck(by.get("ore")!, by)).toBe("In Pod 2. Move the pod instead.");
    expect(stuck(by.get("job")!, by)).toBe("Managed in Refinery");
    expect(stuck(by.get("gun")!, by)).toBe("");
  });
  it("knows how a box for several stands", () => {
    const one = tick(new Set(), ["a", "b"], true);
    expect([ticked(["a", "b"], one), ticked(["a", "c"], one), ticked(["c"], one), ticked([], one)]).toEqual(["all", "some", "", ""]);
    expect([...tick(one, ["a"], false)]).toEqual(["b"]);
  });
  it("counts what's picked as the list has it: a row for each place", () => {
    const two = [...all, thing("k2", { what: "kit", in: "hull" }), thing("k3", { what: "kit", place: "Example Station" })];
    expect(rowsOf({ ...state, things: two }, new Set(["kit", "k2", "k3", "hull"])).map((r) => r.parts.length)).toEqual([1, 2, 1]);
  });
  it("asks only about what wasn't picked and is in what goes", () => {
    const ids = (picked: string[], into: string | null = null) => unpicked(all, new Set(picked), into).map((x) => x.id);
    expect(ids(["lamp"])).toEqual([]);
    expect(ids(["hull"])).toEqual(["rover", "kit"]);
    expect(ids(["hull", "rover"])).toEqual(["kit"]);
    expect(ids(["hull", "lamp"], "hull")).toEqual([]);
  });
});
