import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { askPlaces, findPlaces, OFFERED, type KnownPlaces } from "./suggest.svelte";

const at = (label: string, body: string | null = null, system: string | null = null) => ({ label, body, system });
const all: KnownPlaces = {
  yours: [at("My rock"), at("Quiet Town", "Alpha", "First")],
  rest: [at("Alpha", "Alpha", "First"), at("ALP-L3 Quiet Meadow Station", "Alpha", "First"), at("Meadow Pit", "Beta", "Second"), at("Far Gateway (First)", null, "First"), at("Far Gateway (Second)", null, "Second"), ...Array.from({ length: 9 }, (_, i) => at(`Camp ${i}`))],
};
const names = (q: string, here = "") => findPlaces(all, q, here).map((c) => c.label);

describe("the places to offer", () => {
  it("are where you are and yours, with nothing typed", () => {
    expect(names("")).toEqual(["My rock", "Quiet Town"]);
    expect(findPlaces(all, "", "Alpha||First")[0]).toEqual({ label: "Alpha", sub: `Current location · First` });
    expect(names("", "quiet-town|Alpha|First")).toEqual(["Quiet Town", "My rock"]);
    expect(names("", "Far Gateway||Second")).toEqual(["Far Gateway (Second)", "My rock", "Quiet Town"]);
    expect(names("", "Somewhere new||First")[0]).toBe("Somewhere new");
    expect(names("", "|Beta|Second")[0]).toBe("Beta");
    expect(findPlaces(all, "", "Alpha||First", ["Meadow Pit", "quiet town", "Unlisted"]).map((c) => c.label)).toEqual(["Alpha", "Meadow Pit", "Quiet Town", "Unlisted", "My rock"]);
  });
  it("have what's typed in them, however it's spelled, the start of a name first", () => {
    expect(names("alp l3")).toEqual(["ALP-L3 Quiet Meadow Station"]);
    expect(names("QUIET")).toEqual(["Quiet Town", "ALP-L3 Quiet Meadow Station"]);
    expect(names("meadow")).toEqual(["Meadow Pit", "ALP-L3 Quiet Meadow Station"]);
    expect(names("station quiet")).toEqual(["ALP-L3 Quiet Meadow Station"]);
    expect(findPlaces(all, "far")).toEqual([{ label: "Far Gateway (First)", sub: "First" }, { label: "Far Gateway (Second)", sub: "Second" }]);
    expect(findPlaces(all, "quiet town")[0].sub).toBe("Alpha, First");
  });
  it("are few, and none for one letter, nothing known or no match", () => {
    expect(names("camp").length).toBe(OFFERED);
    expect([names("q"), names("nowhere"), findPlaces(null, "alp"), findPlaces(null, "")]).toEqual([[], [], [], []]);
  });
});

describe("asking the PC", () => {
  let asked = 0;
  let ok = true;
  beforeEach(() => {
    asked = 0;
    vi.stubGlobal("fetch", () => (asked++, Promise.resolve({ ok, status: ok ? 200 : 409, json: () => Promise.resolve(ok ? { result: all } : { error: "No." }) })));
  });
  afterEach(() => vi.unstubAllGlobals());
  it("is done once a minute, and again at once after it failed", async () => {
    ok = false;
    expect(await askPlaces(0)).toBeNull();
    ok = true;
    expect((await askPlaces(1))?.yours.length).toBe(2);
    await askPlaces(59_000);
    expect(asked).toBe(2);
    await askPlaces(70_000);
    expect(asked).toBe(3);
  });
});
