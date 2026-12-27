import { describe, expect, it } from "vitest";
import { answer, chooseModels, modelsShown, picturesShown } from "./fleetyardsyes";
import { defaultPrefs, parsePrefs, type Prefs } from "./prefs.svelte";

const shown = (p: Prefs) => [p.fleetyards, modelsShown(p), picturesShown(p)];
const after = (f: (p: Prefs) => void, start: Partial<Prefs> = {}) => {
  const p = { ...defaultPrefs(), ...start };
  f(p);
  return shown(p);
};

describe("one switch for everything from FleetYards", () => {
  it("is asked about once, and answered for all of it", () => {
    expect(shown(defaultPrefs())).toEqual(["ask", "ask", "ask"]);
    expect(after((p) => answer(p, true))).toEqual(["on", "real", "on"]);
    expect(after((p) => answer(p, false))).toEqual(["off", "generic", "off"]);
  });
  it("brings everything with a yes after a no", () => {
    expect(after((p) => (answer(p, false), answer(p, true)))).toEqual(["on", "real", "on"]);
  });
  it("leaves what was picked under it, on and off again", () => {
    const picked = { shipModels: "outline", itemPictures: "off" } as const;
    expect(after((p) => answer(p, true), picked)).toEqual(["on", "outline", "off"]);
    expect(after((p) => (answer(p, false), answer(p, true)), picked)).toEqual(["on", "outline", "off"]);
    expect(after((p) => answer(p, false), { shipModels: "real", itemPictures: "on" })).toEqual(["off", "generic", "off"]);
  });
  it("is a yes to pick real ships, and no answer to pick others", () => {
    expect(after((p) => chooseModels(p, "real"))).toEqual(["on", "real", "on"]);
    expect(after((p) => chooseModels(p, "outline"))).toEqual(["ask", "outline", "ask"]);
    expect(after((p) => chooseModels(p, "generic"), { fleetyards: "on" })).toEqual(["on", "generic", "on"]);
  });
  it("counts the answers from before there was one switch", () => {
    const was = (raw: object) => shown(parsePrefs(raw));
    expect(was({ shipModels: "real" })).toEqual(["on", "real", "on"]);
    expect(was({ shipModels: "real", itemPictures: "off" })).toEqual(["on", "real", "off"]);
    expect(was({ shipModels: "generic", itemPictures: "on" })).toEqual(["on", "generic", "on"]);
    expect(was({ shipModels: "outline" })).toEqual(["off", "outline", "off"]);
    expect(was({ shipModels: "ask", itemPictures: "ask" })).toEqual(["ask", "ask", "ask"]);
    const no = parsePrefs({ shipModels: "generic", itemPictures: "off" });
    expect(shown(no)).toEqual(["off", "generic", "off"]);
    answer(no, true);
    expect(shown(no)).toEqual(["on", "real", "on"]);
  });
  it("is kept as it was, and never made of something else", () => {
    const p = { ...defaultPrefs(), fleetyards: "off", shipModels: "real", itemPictures: "on" } as const;
    expect(shown(parsePrefs(JSON.parse(JSON.stringify(p))))).toEqual(["off", "generic", "off"]);
    expect(shown(parsePrefs({ fleetyards: "yes", shipModels: 1 }))).toEqual(["ask", "ask", "ask"]);
  });
});
