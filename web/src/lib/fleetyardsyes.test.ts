import { describe, expect, it } from "vitest";
import { answer, chooseModels, choosePictures, settled, unasked } from "./fleetyardsyes";
import { defaultPrefs, parsePrefs } from "./prefs.svelte";

const said = (f: (p: ReturnType<typeof defaultPrefs>) => void, start = {}) => {
  const p = { ...defaultPrefs(), ...start };
  f(p);
  return [p.shipModels, p.itemPictures];
};

describe("one question for everything from FleetYards", () => {
  it("is answered for all of it, wherever it's asked", () => {
    expect(unasked(defaultPrefs())).toBe(true);
    expect(said((p) => answer(p, true))).toEqual(["real", "on"]);
    expect(said((p) => answer(p, false))).toEqual(["generic", "off"]);
  });
  it("leaves what was switched by itself", () => {
    expect(said((p) => answer(p, true), { itemPictures: "off" })).toEqual(["real", "off"]);
    expect(said((p) => answer(p, true), { shipModels: "outline" })).toEqual(["outline", "on"]);
    expect(said((p) => answer(p, false), { itemPictures: "on" })).toEqual(["generic", "on"]);
  });
  it("isn't asked after somebody chose in Settings", () => {
    expect(said((p) => chooseModels(p, "real"))).toEqual(["real", "on"]);
    expect(said((p) => chooseModels(p, "outline"))).toEqual(["outline", "off"]);
    expect(said((p) => choosePictures(p, true))).toEqual(["generic", "on"]);
    expect(said((p) => choosePictures(p, false), { shipModels: "real", itemPictures: "on" })).toEqual(["real", "off"]);
  });
  it("counts an answer about 3D ships from before", () => {
    expect(settled({ shipModels: "ask", itemPictures: "on" })).toEqual({ shipModels: "ask", itemPictures: "on" });
    for (const [was, now] of [["real", "on"], ["generic", "off"], ["outline", "off"]]) expect(parsePrefs({ shipModels: was }).itemPictures).toBe(now);
    expect(parsePrefs({ shipModels: "generic", itemPictures: "on" }).itemPictures).toBe("on");
  });
});
