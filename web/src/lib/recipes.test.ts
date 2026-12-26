import { describe, expect, it } from "vitest";
import { changeAt, changes, craftTime, howMuch, who, type Change, type Recipe } from "./recipes";

const mitigation: Change = { name: "Damage Mitigation", steps: [[0, 1000, 0.85, 1.15]], adds: false };
const at = (c: Change) => [0, 500, 700, 1000].map((q) => changeAt(c, q));

describe("what a material's quality changes", () => {
  it("is in percent, along the line the game gives", () => {
    expect(at(mitigation)).toEqual(["-15%", "0%", "+6%", "+15%"]);
  });
  it("goes by the step the quality is in", () => {
    const steps: Change["steps"] = [[0, 500, 1.1, 1], [501, 1000, 1, 0.8]];
    expect(at({ name: "Recoil", steps, adds: false })).toEqual(["+10%", "0%", "-8%", "-20%"]);
  });
  it("is a whole number where it's added", () => {
    const steps: Change["steps"] = [[0, 399, -1, -1], [400, 899, 0, 0], [900, 1000, 1, 1]];
    expect(at({ name: "Power Pips", steps, adds: true })).toEqual(["-1", "0", "0", "+1"]);
  });
  it("isn't made up where the game doesn't say", () => {
    expect(at({ name: "Integrity", steps: [[500, 1000, 1, 1.2]], adds: false })).toEqual([null, "0%", "+8%", "+20%"]);
  });
  it("is listed with its part", () => {
    const part = (name: string, ...makes: Change[]) => ({ name, pick: 1, of: [], makes });
    const recipe = { parts: [part("Shell", mitigation, mitigation), part("Case")] } as unknown as Recipe;
    expect(changes(recipe).map((c) => [c.key, c.part])).toEqual([["0 0", "Shell"], ["0 1", "Shell"]]);
  });
});

describe("a recipe's words", () => {
  it("say how long and how much", () => {
    expect([10, 210, 3600, 3723, 0].map(craftTime)).toEqual(["10 s", "3 min 30 s", "1 h", "1 h 2 min 3 s", "no time"]);
    const of = { id: "x", name: "Tin", min: 0 };
    expect([howMuch({ ...of, scu: 0.04 }), howMuch({ ...of, scu: 15 }), howMuch({ ...of, n: 4 })]).toEqual(["0.04 SCU", "15 SCU", "× 4"]);
  });
  it("say who gives the blueprint", () => {
    const from = { by: "Example Yards", rank: "Expert", need: 1900, jobs: [], more: false };
    expect(who(from)).toBe("Example Yards, from Expert (1,900 reputation)");
    expect(who({ ...from, rank: "", need: 0 })).toBe("Example Yards");
    expect(who({ ...from, by: "", rank: "", need: 0 })).toBe("Contracts");
  });
});
