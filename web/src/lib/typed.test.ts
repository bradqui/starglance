import { afterEach, describe, expect, it } from "vitest";
import { showDefault, showWords } from "./lang/lang.svelte";
import { madeLabel, runsLabel, saleLine, type Sale } from "./sales";
import { left, parseCscu } from "./refinery";
import { parseAmount, parseWhole, typedAmount, typedExample } from "./typed";

afterEach(showDefault);

describe("a typed number", () => {
  it("is read as before in English, chosen or not", () => {
    for (const choose of [() => {}, () => showWords("en", [])]) {
      choose();
      expect(["4.4", "26,000", "26 000", ".5", ""].map(parseAmount)).toEqual([4.4, 26000, 26000, 0.5, null]);
      for (const bad of ["1,5", "4,4", "-3", "1e3"]) expect(parseAmount(bad), bad).toBeNaN();
      expect(["2151", "1,853", ""].map(parseWhole)).toEqual([2151, 1853, null]);
      expect(parseWhole("21.51")).toBeNaN();
      expect([typedAmount(4.4), typedAmount(12), typedExample(26000)]).toEqual(["4.4", "12", "26,000"]);
    }
  });

  it("is read with a comma before its decimals where the language writes one", () => {
    showWords("fr", []);
    expect(["4,4", "0,07", ",5", "26 000", "26\u00a0000", "26.000", "1.234.567,5", "7"].map(parseAmount)).toEqual([4.4, 0.07, 0.5, 26000, 26000, 26000, 1234567.5, 7]);
    // (As the game's own panels write it: a "." that three digits don't follow isn't between thousands.)
    expect(["4.4", "12.50", "0.125"].map(parseAmount)).toEqual([4.4, 12.5, 0.125]);
    for (const bad of ["1,5,5", "26,000.5", "1.2.3", "-3", "4,4,"]) expect(parseAmount(bad), bad).toBeNaN();
    expect(["2151", "1.853", "1 853"].map(parseWhole)).toEqual([2151, 1853, 1853]);
    for (const bad of ["21,51", "21.51", "1,853"]) expect(parseWhole(bad), bad).toBeNaN();
    expect(parseCscu("1.853")).toBe(18.53);
  });

  it("is written so that it's read back", () => {
    showWords("fr", []);
    expect(typedAmount(4.4)).toBe("4,4");
    for (const n of [0, 0.07, 4.4, 12, 1234.5]) expect(parseAmount(typedAmount(n))).toBe(n);
    expect(parseAmount(typedExample(26000))).toBe(26000);
    showWords("de", []);
    expect(typedExample(26000)).toBe("26.000");
    expect(parseAmount(typedExample(26000))).toBe(26000);
  });
});

describe("selling and refining in another language", () => {
  const words = {
    "sell.runs.of": "{n, plural, one {sortie du {days}} other {sorties des {days}}}",
    "sell.runs.had": "minerai que vous aviez",
    "sell.line.sold": "{placed, select, yes {{amount}\u00a0SCU pour {price}\u00a0aUEC à {place}} other {{amount}\u00a0SCU pour {price}\u00a0aUEC}}",
    "sell.made.total": "{estimate, select, yes {≈ {total}\u00a0aUEC} other {{total}\u00a0aUEC}}",
    "sell.made.sold": "{amount} vendus",
    "sell.made.of": "{total}\u00a0: {parts}",
    "refinery.left.hours": "{h}\u00a0h {m}\u00a0min",
  };

  it("says its lines in the language on show", () => {
    showWords("fr", [words]);
    const at = new Date(2026, 11, 20, 18).getTime();
    expect(runsLabel([{ id: "a", started: at, amount: 1 }])).toMatch(/^sortie du .*20/);
    expect(runsLabel([{ id: null, started: null, amount: 1 }])).toBe("minerai que vous aviez");
    const sale: Sale = { id: "x", what: "Gold", kind: "ore", quality: 640, why: "sold", t: at, amount: 4.4, price: 26000, place: "Area18", runs: [] };
    // (The amounts themselves are written by lib/mining.ts.)
    expect(saleLine(sale)).toMatch(/^4.40\u00a0SCU pour 26\u00a0000\u00a0aUEC à Area18$/);
    expect(madeLabel({ ore: 10, inert: 0, value: 0, unrated: 0, lines: [], money: { sold: 60000, costs: 0, left: 0, left_unrated: 0 } })).toMatch(/^60\s?k\u00a0aUEC\u00a0: 60\s?k vendus$/);
    expect(left(3.5 * 3600000, 0)).toBe("3\u00a0h 30\u00a0min");
  });
});
