import { describe, expect, it } from "vitest";
import { lootLine, lootPlaces } from "./loot";

describe("loot in words", () => {
  it("names a certain place, and says when there's none", () => {
    expect(lootLine({ rarity: "Rare", at: ["contested", "onyx"] })).toBe("Loot: Contested zones, Onyx Facilities · Rare");
    expect(lootLine({ rarity: "", at: [] })).toBe("Loot: many places");
    expect(lootLine(null)).toBe("");
  });
  it("leaves out a place it doesn't know", () => {
    expect(lootPlaces({ rarity: "", at: ["somewhere-new", "orison"] })).toEqual(["Siege of Orison"]);
  });
});
