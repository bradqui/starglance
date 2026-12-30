import { afterEach, describe, expect, it } from "vitest";
import { showDefault, showWords } from "./lang/lang.svelte";
import { exact, scuText, slack } from "./scu";

describe("an amount in SCU (465.1)", () => {
  afterEach(showDefault);

  it("has every place it's kept with under 1 SCU, and two or one from there", () => {
    expect([0.004, 0.05, 0.5, 0.999].map((n) => scuText(n))).toEqual(["0.004", "0.05", "0.5", "0.999"]);
    expect([1, 1.005, 9.999, 1250.5].map((n) => scuText(n))).toEqual(["1.00", "1.00", "10.00", "1250.50"]);
    expect([0.25, 12.34].map((n) => scuText(n, 1))).toEqual(["0.25", "12.3"]);
    expect([0, -0, 0.0001, -0.004].map((n) => scuText(n))).toEqual(["0", "0", "0", "-0.004"]);
    // A sum's rounding doesn't show.
    expect([scuText(0.1 + 0.2), scuText(0.9996)]).toEqual(["0.3", "1.00"]);
  });

  it("is written the language's way", () => {
    showWords("de", []);
    expect([scuText(0.004), scuText(1.5)]).toEqual(["0,004", "1,50"]);
  });

  it("loses nothing in a field, and takes what's shown for all of it", () => {
    expect([exact(0.004), exact(1.236), exact(0.1 + 0.2)]).toEqual([0.004, 1.236, 0.3]);
    expect(1.24 <= 1.236 + slack(1.236)).toBe(true);
    expect(0.005 <= 0.004 + slack(0.004)).toBe(false);
  });
});
