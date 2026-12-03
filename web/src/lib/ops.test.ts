import { describe, expect, it } from "vitest";
import { autoRule, autoText } from "./ops";

describe("objective rules (decision 49)", () => {
  it("by hand unless a rule's chosen", () => {
    expect(autoRule("", "")).toBeNull();
    expect(autoRule("quantum", "Area18")).toBeNull(); // not offered yet
  });

  it("each rule with its value, as the hub takes it", () => {
    expect(autoRule("in_ships", "")).toEqual({ kind: "in_ships" });
    expect(autoRule("fuel", 95)).toEqual({ kind: "fuel", value: 95 });
    expect(autoRule("fuel", "")).toEqual({ kind: "fuel", value: 50 });
    expect(autoRule("kills", "3")).toEqual({ kind: "kills", value: 3 });
    expect(autoRule("contract", "  cargo ")).toEqual({ kind: "contract", value: "cargo" });
    expect(autoRule("contract", "")).toEqual({ kind: "contract", value: null });
  });

  it("reads back the way it's shown", () => {
    expect(autoText(autoRule("fuel", 90))).toBe("Everyone's fuel at least 90%");
  });
});
