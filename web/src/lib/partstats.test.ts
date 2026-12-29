import { describe, expect, it } from "vitest";
import { statRows, type PartStats } from "./partstats";

const shown = (stats: PartStats) => Object.fromEntries(Object.values(statRows(stats)).flat().map((r) => [r.label, r.value]));

describe("a part's figures", () => {
  it("are written with their units, and only the ones there are", () => {
    const gun = { kind: "WeaponGun", size: 3, dps: 1470.5, sustained: 751.24, alpha: 117.64, kinds: "energy", range: 1924, speed: 1480, rate: 750, on: 6, off: 5.74, ends: "charge", spread: 0.6, mass: 200 };
    expect(shown(gun)).toEqual({
      "Damage per second": "1,471",
      Sustained: "751",
      "Damage per shot": "118",
      Kind: "Energy",
      Range: "1.9 km",
      "Shot speed": "1,480 m/s",
      "Rate of fire": "750 per minute",
      "Firing time": "6 s until depleted",
      "Recovery time": "5.7 s",
      Spread: "0.6°",
      Mass: "200 kg",
    });
  });
  it("say which way a module goes, and how it's used", () => {
    expect(shown({ kind: "MiningModifier", size: 1, works: "active", uses: 5, lasts: 60, laser: 35, shatter: -30 })).toEqual({
      Activation: "Active, 5 uses",
      Duration: "60 s",
      "Laser power": "+35%",
      "Shatter damage": "−30%",
    });
    expect(shown({ kind: "MiningModifier", size: 1, works: "passive" }).Activation).toBe("Passive");
  });
  it("say both rates where the files don't agree", () => {
    expect(shown({ kind: "WeaponGun", size: 1, alpha: 39, rate: 500, rate_or: 900 })).toEqual({ "Damage per shot": "39", "Rate of fire": "500 or 900 per minute" });
  });
  it("say the least power it runs on where that's less", () => {
    expect(shown({ kind: "Radar", size: 1, power: 5, power_least: 2, aim: 1028.5 })).toEqual({ "Max. aim assist": "1 km", "Power draw": "2 to 5" });
    expect(shown({ kind: "MissileLauncher", size: 4, holds: 4, holds_size: 2 }).Capacity).toBe("4 × S2");
  });
  it("are nothing for a kind it doesn't know", () => {
    expect(statRows({ kind: "Something", size: 1, odd: 3 })).toEqual({ does: [], ship: [] });
  });
});
