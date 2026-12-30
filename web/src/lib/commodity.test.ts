import { describe, expect, it } from "vitest";
import { commoditySaid, formSaid } from "./commodity";

describe("what a commodity is called", () => {
  it("says harvested of what grows, hand-mined of a gem, and nothing of the rest", () => {
    expect(commoditySaid("Minerals", "piece")).toBe("Minerals · Hand-mined");
    expect(commoditySaid("Plants and animals", "piece")).toBe("Plants and animals · Harvested");
    expect(commoditySaid("Food and farming", "piece")).toBe("Food and farming · Harvested");
    for (const group of ["Vice", "Other", "Construction and scrap"]) expect(formSaid("piece", group)).toBe("");
    expect(formSaid("piece"), "with no price lists, only a gem is known").toBe("Hand-mined");
    expect(formSaid("refined", "Metals")).toBe("Refined");
  });
});
