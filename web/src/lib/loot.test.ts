import { describe, expect, it } from "vitest";
import { lootLine, lootPicks, lootPlaces, lootSites } from "./loot";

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

describe("loot places by name", () => {
  const names = (n: number) => Array.from({ length: n }, (_, i) => `Site ${n - i}`);
  const loot = {
    rarity: "",
    at: ["contested", "distribution", "onyx", "orison", "somewhere-new"],
    sites: {
      contested: [{ on: "", names: ["Example Station"] }],
      distribution: [
        { on: "Planet B", names: ["Depot 10", "Depot 2"] },
        { on: "Planet A", names: ["Depot 1"] },
      ],
      onyx: [
        { on: "Moon", names: names(19) },
        { on: "", names: ["Nowhere"] },
        { on: "Planet", names: names(3) },
      ],
    },
  };
  const [contested, distribution, onyx, orison, ...more] = lootSites(loot);
  it("puts each place's sites in order", () => {
    expect(more).toEqual([]);
    expect(distribution).toMatchObject({ count: 3, many: false });
    expect(distribution.sites.map((s) => [s.on, s.names])).toEqual([
      ["Planet A", ["Depot 1"]],
      ["Planet B", ["Depot 2", "Depot 10"]],
    ]);
    expect(orison).toMatchObject({ name: "Siege of Orison", count: 0, sites: [] });
    expect(lootSites({ rarity: "", at: ["onyx"] })[0].count).toBe(0);
  });
  it("picks a site, or a planet or moon where there are many", () => {
    expect(lootPicks(contested)).toEqual([{ on: "", picks: [{ place: "Contested zone, Example Station", label: "Example Station" }] }]);
    expect(lootPicks(distribution)[1].picks[1]).toEqual({ place: "Depot 10", label: "Depot 10" });
    expect(onyx.many).toBe(true);
    expect(lootPicks(onyx)[0].picks).toEqual([
      { place: "Onyx Facilities on Moon", label: "Moon (19)" },
      { place: "Onyx Facilities on Planet", label: "Planet (3)" },
    ]);
    expect(lootPicks(orison)).toEqual([]);
  });
});
