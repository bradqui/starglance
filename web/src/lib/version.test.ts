import { describe, expect, it } from "vitest";
import { isBeta, versionName } from "./version";

describe("versions", () => {
  it("says a beta in words, and leaves everything else as it is", () => {
    expect(versionName("1.5.0b2")).toBe("1.5.0 beta 2");
    expect(versionName("1.5.0")).toBe("1.5.0");
    expect(versionName("dev")).toBe("dev");
  });
  it("knows a beta", () => {
    expect(["1.5.0b2", "1.5.0", "1.5.0b", null, undefined].map(isBeta)).toEqual([true, false, false, false, false]);
  });
});
