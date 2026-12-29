import { afterEach, describe, expect, it } from "vitest";
import fr from "../lang/fr.json";
import { showDefault, showWords } from "./lang/lang.svelte";
import { cameTo, contracts, count, findTracks, parseRep, signed, toGo, toNext, way, type Over, type Standing } from "./reputation";

const over = (how: Over["how"], rep: number, shared = false): Over => ({ id: "", title: "", t: 0, how, rep, shared });

afterEach(showDefault);

describe("reputation", () => {
  it("says what a contract came to", () => {
    expect(cameTo(over("complete", 1500))).toBe("+1,500");
    expect(cameTo(over("complete", 150, true))).toBe("+150, shared");
    expect(cameTo(over("failed", 0))).toBe("Failed");
    expect(cameTo(over("failed", -40))).toBe("Failed, −40");
    expect(cameTo(over("abandoned", 0))).toBe("Abandoned");
    expect(signed(0)).toBe("0");
    expect([contracts(1), contracts(1200)]).toEqual(["1 contract", "1,200 contracts"]);
  });
  it("says how far the next rank is, as far as that's known", () => {
    const ranks = [{ name: "Hostile", min: -1 }, { name: "Regular", min: 500 }, { name: "Trusted", min: 2000 }];
    const at = (rank: number, left: number | null, should: number | null = null): Standing => ({ rank, t: 0, gained: 0, n: 0, now: left === null ? null : ranks[rank + 1].min - left, typed: false, exact: false, left, should });
    expect(toNext(ranks, at(1, 1150))).toBe("~1,150 to Trusted");
    expect(way(ranks, at(1, 1150))).toBeCloseTo(0.233, 2);
    expect(toNext(ranks, at(1, 0, 2))).toBe("Should be Trusted by now");
    expect(way(ranks, at(1, 0, 2))).toBe(1);
    expect(toNext(ranks, at(2, null))).toBe("The highest rank");
    expect([toNext(ranks, at(0, null)), way(ranks, at(0, null))]).toEqual(["", null]);
    expect(way(ranks, at(1, 1540))).toBe(0); // one that failed cost some
  });
  it("says what's left to every rank ahead, and what each takes stands without one", () => {
    const ranks = [{ name: "Hostile", min: -500 }, { name: "Newcomer", min: 0 }, { name: "Regular", min: 500 }, { name: "Trusted", min: 2000 }];
    const at = (rank: number, now: number | null, exact = false): Standing => ({ rank, t: 0, gained: 0, n: 0, now, typed: exact, exact, left: null, should: null });
    expect(toGo(ranks, at(1, 150))).toEqual(["", "", "~350 to go", "~1,850 to go"]);
    expect(toGo(ranks, at(0, -300, true))).toEqual(["", "300 to go", "800 to go", "2,300 to go"]);
    expect(toGo(ranks, at(1, 700))).toEqual(["", "", "", "~1,300 to go"]); // Regular is asked about
    expect(toGo(ranks, at(0, null))).toEqual(["", "", "", ""]);
    expect(toGo(ranks, null)).toEqual(["", "", "", ""]);
    expect(toNext(ranks, { ...at(2, 1650, true), left: 350 })).toBe("350 to Trusted");
  });
  it("reads a reputation as it's typed", () => {
    expect(["1,360", " 1360 ", "1 360", "-300", "−1,300", "0", ""].map(parseRep)).toEqual([1360, 1360, 1360, -300, -1300, 0, null]);
    expect(["1.5", "abc", "12,34", "--3"].map(parseRep)).toEqual([NaN, NaN, NaN, NaN]);
    expect(count(-1300)).toBe("−1,300");
  });
  it("reads and writes one as the language on show does", () => {
    showWords("fr", [fr as Record<string, string>]);
    expect(count(-1300)).toBe("−1\u00a0300");
    expect(["1 360", "1\u00a0360", "1.360", "−1\u00a0300", count(1360)].map(parseRep)).toEqual([1360, 1360, 1360, -1300, 1360]);
    expect(["1,360", "1,5"].map(parseRep)).toEqual([NaN, NaN]); // a comma is before decimals there
    expect([cameTo(over("failed", -40)), contracts(2)]).toEqual(["Échoué, −40", "2 contrats"]);
  });
  it("finds a faction by its name and its work", () => {
    const all = [{ id: "a", by: "Example Yards", work: "Hauling" }, { id: "b", by: "Example Watch", work: "Bounties" }];
    expect(findTracks(all, "exam haul").map((x) => x.id)).toEqual(["a"]);
    expect(findTracks(all, " ")).toBe(all);
  });
});
