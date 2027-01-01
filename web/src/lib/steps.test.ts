import { describe, expect, it } from "vitest";
import type { Offer } from "./finder.svelte";
import type { Line, Material } from "./shopping.svelte";
import { stepsOf } from "./steps";

const line = (id: string, o: Partial<Line> = {}): Line => ({
  ...{ id, what: id, kind: "item", unit: "count", section: "Systems", category: "", ref: id },
  ...{ amount: 1, met: 0, left: 1, how: null, got: [], have: [], offer: null },
  ...o,
});
const at = (place: string, ring: number | null, o: Partial<Offer> = {}): Partial<Line> => ({
  offer: { at: 1, shop: "Example Outfitters", place, planet: "", system: "Stanton", ring, price: 10, t: 0, way: "buy", source: "uex", old: false, before: false, ...o },
});
const print = (ref: string) => line(`${ref} print`, { kind: "blueprint", ref });
const craft = (id: string, of: [string, number][], o: Partial<Line> = {}) => line(id, { how: { t: "craft" }, craft: { s: 60, choice: false, of: of.map(([what, n]) => ({ what, unit: "SCU", n, min: 0 })) }, ...o });
const metal = (what: string, met: number, amount: number, o: Partial<Material> = {}): Material => ({ ...line(what, { unit: "SCU", amount, met, left: Math.max(0, amount - met) }), quality: null, asked: 0, for: [], loose: [], coming: [], ...o });
const said = (lines: Line[], materials: Material[] = []) => stepsOf(lines, materials).steps.map((s) => `${s.n} ${s.way}${s.stop ? ` ${s.stop.place}` : ""}${s.now ? " now" : ""}${s.waits ? ` after ${s.after}` : ""}: ${s.lines.map((l) => l.id)}`);

describe("a list's steps (decision HOW.1)", () => {
  it("are in one order, whatever the list's own is", () => {
    const held = { id: "h", n: 1, place: null, t: 0, entered: false, gone: null };
    const lines = [
      craft("gun", [["Tin", 1]], { blueprint: "gun" }),
      line("helmet", { how: { t: "loot" } }),
      print("gun"),
      line("far", at("Ruin Station", 3)),
      line("ship", at("Orison", 2, { way: "rent" })),
      line("here", at("Lorville", 0)),
      line("cooler", { how: { t: "loot" }, have: [held] }),
      craft("knife", [["Gold", 1]]),
    ];
    expect(said(lines, [metal("Tin", 0, 1), metal("Gold", 1, 1)])).toEqual([
      "1 buy Lorville now: here",
      "2 craft now: knife",
      "3 own: cooler",
      "4 rent Orison: ship",
      "5 buy Ruin Station: far",
      "6 print: gun print",
      "7 loot: helmet,cooler",
      "8 mine: Tin",
      "9 craft after 6,8: gun",
    ]);
  });

  it("go by distance within a system, and what has none comes after", () => {
    const lines = [line("a", at("A", 2)), line("b", at("B", 2, { away: 60 })), line("c", at("C", 2, { away: 4 })), line("d", at("D", 1)), line("e", at("E", 3))];
    expect(stepsOf(lines, []).steps.map((s) => s.stop?.place)).toEqual(["D", "C", "B", "A", "E"]);
  });

  it("wait for the stop that sells a craft's material", () => {
    const tin = metal("Tin", 0.2, 1, at("Lorville", 2));
    expect(said([craft("gun", [["tin", 1]])], [tin])).toEqual(["1 buy Lorville: Tin", "2 craft after 1: gun"]);
  });

  it("don't wait for a blueprint the records only lack (453.2)", () => {
    expect(said([craft("gun", [["Tin", 1]], { blueprint: "gun" })], [metal("Tin", 1, 1)])).toEqual(["1 craft now: gun"]);
    expect(said([craft("gun", [["Tin", 1]], { blueprint: "gun" }), print("gun")], [metal("Tin", 1, 1)])).toEqual(["1 print: gun print", "2 craft after 1: gun"]);
  });

  it("leave out what's met, and say what no shop has", () => {
    const all = stepsOf([line("met", { left: 0, met: 1, ...at("Lorville", 0) }), line("unsold")], [metal("Iron", 1, 0, { left: 0 })]);
    expect(all.steps).toEqual([]);
    expect(all.nowhere.map((l) => l.id)).toEqual(["unsold"]);
    expect(all.over.map((l) => l.id)).toEqual(["Iron"]);
  });
});
