import { describe, expect, it } from "vitest";
import { cameTo, contracts, findTracks, signed, type Over } from "./reputation";

const over = (how: Over["how"], rep: number, shared = false): Over => ({ id: "", title: "", t: 0, how, rep, shared });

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
  it("finds a faction by its name and its work", () => {
    const all = [{ id: "a", by: "Example Yards", work: "Hauling" }, { id: "b", by: "Example Watch", work: "Bounties" }];
    expect(findTracks(all, "exam haul").map((x) => x.id)).toEqual(["a"]);
    expect(findTracks(all, " ")).toBe(all);
  });
});
