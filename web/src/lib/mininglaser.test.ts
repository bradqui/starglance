import { describe, expect, it } from "vitest";
import { activeModules, alwaysOn, headChanged, headSums, inShortOf, lasersSaid, laserRows, laserSums, type Fitted, type MiningHead } from "./mininglaser";
import { changedRows, type DockPart } from "./spacedock";

const part = (name: string, kind: string, stats: Record<string, number | string>): DockPart => ({ id: name, cls: name, name, size: 1, grade: "", make: "", stats: { kind, size: 1, ...stats } });
const laser = part("Karst", "WeaponMining", { power_most: 3000, power_min: 600, range: 90, resistance: 10, modules: 2 });
const mod = (name: string, stats: Record<string, number | string>, works = "passive") => part(name, "MiningModifier", { works, ...stats });
const head = (modules: (DockPart | null)[], o: Partial<MiningHead> = {}): MiningHead => ({ spots: ["a"], laser, modules, empty: 0, stock: { laser, modules: [], empty: 2 }, ...o });
const said = (h: MiningHead, on: number[] = []) => Object.fromEntries(laserRows(h, on).map((r) => [r.key, [r.value, r.diff, r.beside, r.each.join()]]));

describe("a mining laser", () => {
  it("has an always-on module counted in", () => {
    expect(said(head([mod("Ridge", { laser: 20, resistance: -15, window: -5 })]))).toEqual({
      power_most: ["3,600", "+600", 1, ""],
      power_min: ["720", "+120", 0, ""],
      range: ["90 m", "", 0, ""],
      resistance: ["−6.5%", "−16.5%", 1, ""], // 1.10 by 0.85
      window: ["−5%", "−5%", -1, ""],
    });
  });
  it("has an active one only while it's on", () => {
    const h = head([mod("Flare", { laser: 40, lasts: 30, uses: 5 }, "active"), mod("Ridge", { window: 5 })]);
    expect(said(h).power_most).toEqual(["3,000", "", 0, ""]);
    expect(said(h, [0]).power_most).toEqual(["4,200", "+1,200", 1, ""]);
    expect([activeModules(h), alwaysOn(h)]).toEqual([[{ i: 0, name: "Flare", said: "30 s · Active, 5 uses" }], ["Ridge"]]);
  });
  it("has no total where two modules change one figure, and the rest all the same", () => {
    const h = head([mod("Ridge", { laser: 25, rate: 10 }), mod("Ridge", { laser: 25 })]);
    expect(said(h)).toMatchObject({ power_most: ["3,000", "", 0, "+25%,+25%"], range: ["90 m", "", 0, ""], rate: ["+10%", "+10%", 1, ""] });
    expect(said(head([mod("X", { instability: 5 }), mod("Y", { instability: -5 })])).instability).toEqual(["", "", 0, "+5%,−5%"]);
  });
  it("has none where a bonus doesn't multiply, or a module isn't known", () => {
    expect(said(head([mod("Plus", { resistance: 5, adds: "resistance" })])).resistance).toEqual(["+10%", "", 0, "+5%"]);
    expect(Object.keys(said(head([null])))).toEqual(["range"]);
  });
  it("is beside what the ship comes with, when that's there", () => {
    const none: Fitted = { laser: null, modules: [], empty: 0 };
    expect(laserRows(head([], { laser: null }))).toEqual([]);
    expect(laserSums(none)).toEqual({});
    expect(said(head([], { stock: none })).power_most).toEqual(["3,000", "", 0, ""]);
    const was = { laser, modules: [mod("Ridge", { window: 5 })], empty: 1 };
    expect(said(head([], { stock: was })).window[1], "gone is said too").toBe("−5%");
  });
  it("leaves the ship in view on a phone: four figures, and how many more", () => {
    const other = part("Delve", "WeaponMining", { power_most: 3400, power_min: 500, extracts: 1200, range: 60, resistance: -10, instability: 5, window: 3, rate: 25 });
    const moved = (now: DockPart, was: DockPart) => inShortOf(changedRows({ ...headSums([head([], { laser: now })]), power: 2 }, { ...headSums([head([], { laser: was })]), power: 1 }));
    const all = moved(other, { ...laser, stats: { ...laser.stats!, extracts: 1500 } });
    expect([all.shown.map((r) => r.label), all.more]).toEqual([["Max. power", "Max. laser power", "Extraction", "Resistance", "Instability"], 3]);
    const few = moved(part("Karst", "WeaponMining", { ...laser.stats!, range: 60, window: 5 }), laser);
    expect([few.shown.map((r) => r.label), few.more], "the others, when it's only those").toEqual([["Max. power", "Max. range", "Charge window"], 0]);
  });
  it("is said in a line when it's folded: one by its power, several by name", () => {
    expect(lasersSaid([head([])])).toBe("Karst · Max. laser power 3,000");
    expect(lasersSaid([head([mod("Ridge", { laser: 25 }), mod("Crag", { laser: -5 })])])).toBe("Karst · Max. laser power 3,000 · Modules: +25%, −5%");
    const none = head([], { laser: null, spots: ["d"] });
    expect(lasersSaid([head([], { spots: ["a", "b"] }), head([mod("Ridge", {})], { spots: ["c"] }), none])).toBe("3 × Karst · No laser fitted");
  });
  it("is changed by another laser or module, whether or not a figure says so", () => {
    expect(headChanged(head([]))).toBe(false);
    expect(headChanged(head([mod("Ridge", {})]))).toBe(true);
    expect(headChanged(head([], { laser: null }))).toBe(true);
    const [a, b] = [mod("A", {}), mod("B", {})];
    expect(headChanged(head([a, b], { stock: { laser, modules: [b, a], empty: 0 } })), "the other way round is the same").toBe(false);
  });
  it("is in what one change moved", () => {
    const sums = (modules: DockPart[]) => headSums([head(modules, { spots: ["a", "b"] })]);
    const moved = (now: DockPart[], was: DockPart[]) => changedRows(sums(now), sums(was)).map((r) => [r.label, r.value, r.diff]);
    const ridge = mod("Ridge", { laser: 20, window: -5 });
    expect(moved([ridge], [])).toEqual([["Max. laser power", "3,600", "+600"], ["Charge window", "−5%", "−5%"]]);
    expect(moved([ridge, ridge], [ridge]), "nothing made up").toEqual([]);
    expect(moved([ridge], [ridge])).toEqual([]);
    expect(moved([], [ridge])[1], "nothing has no sign").toEqual(["Charge window", "0%", "+5%"]);
  });
});
