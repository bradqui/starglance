import { describe, expect, it } from "vitest";
import { byKind, findBlueprints, kindsOf, latest, type Blueprint } from "./blueprints";

const bp = (name: string, section: string, category = section, t: number | null = 0): Blueprint => ({ id: name, name, section, category, maker: "", t });
const all = [bp("Odd Lamp", "Other", "Other", null), bp("Test Helmet", "Armor", "Helmets", 5), bp("Test Rifle", "Personal Weapons", "Personal Weapons", 9), bp("Test Legs", "Armor", "Legs", 7)];
const names = (rows: Blueprint[]) => rows.map((b) => b.name);

describe("blueprints", () => {
  it("are found by every word of a name or a kind", () => {
    expect(names(findBlueprints(all, "test arm"))).toEqual(["Test Helmet", "Test Legs"]);
    expect(names(findBlueprints(all, "test", "Personal Weapons"))).toEqual(["Test Rifle"]);
    expect(findBlueprints(all, " ")).toBe(all);
  });
  it("are under their kinds, with what has none last", () => {
    expect(kindsOf(all)).toEqual(["Armor", "Personal Weapons", "Other"]);
    expect(names(byKind(all)[0].rows)).toEqual(["Test Helmet", "Test Legs"]);
  });
  it("show the last ones got, and those from the start after them", () => {
    expect(names(latest(all, 2))).toEqual(["Test Rifle", "Test Legs"]);
    expect(names(latest(all, 9)).at(-1)).toBe("Odd Lamp");
  });
});
