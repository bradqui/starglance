import { describe, expect, it } from "vitest";
import { alertLights, chosen, LIGHTS } from "./alerts";

const all = { warning: [...LIGHTS], caution: [...LIGHTS] };

describe("warning lights in the headers", () => {
  it("leaves out an amber WPN: the guns have less than full power, which is a setting", () => {
    expect(alertLights({ wpn: "minor" }, "SCM")).toEqual({});
    expect(alertLights({ wpn: "minor_flashing", thr: "minor" }, "SCM")).toEqual({ thr: "minor" });
  });
  it("keeps a red WPN", () => {
    expect(chosen(alertLights({ wpn: "major" }, "SCM"), all)).toEqual({ warning: ["wpn"], caution: [] });
  });
  it("leaves out an amber WPN an older hub sends", () => {
    expect(chosen({ wpn: "minor", thr: "minor" }, all)).toEqual({ warning: [], caution: ["thr"] });
  });
  it("counts any hit as a warning, and not THR in NAV", () => {
    expect(alertLights({ hit: "minor", thr: "major" }, "NAV")).toEqual({ hit: "major" });
  });
});
