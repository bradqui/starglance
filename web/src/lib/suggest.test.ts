import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { lists } from "./lists.svelte";
import { askPlaces, findModels, findNames, findPlaces, findThings, hereNow, kindChoice, kindsOf, nowAt, OFFERED, pickStuff, stuffNamed, type KnownPlaces, type Stuff } from "./suggest.svelte";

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

describe("a commodity to add", () => {
  const all: Stuff[] = [
    { called: "Old Shinium", group: null, kind: "commodity", id: null },
    { called: "Shinium", group: "Metals", kind: "refined", id: "b" },
    { called: "Shinium (Raw)", group: "Metals", kind: "ore", id: "a" },
    { called: "Example Gem", group: "Minerals", kind: "item", id: "d" },
  ];
  it("is offered by the Market's name, with its group and label, as many as fit", () => {
    expect(pickStuff(all, " shin").map((c) => [c.label, c.sub])).toEqual([
      ["Shinium", "Metals · Refined"],
      ["Shinium (Raw)", "Metals · Ore"],
      ["Old Shinium", "Commodity"],
    ]);
    expect(pickStuff(all, "gem")[0].sub).toBe("Minerals · Hand-mined");
    expect(pickStuff(Array.from({ length: 20 }, (_, i) => ({ ...all[0], called: `Example ${i}` })), "ex")).toHaveLength(OFFERED);
  });
  it("is what its name says, and only a name nobody knows is asked about", () => {
    expect([" shinium ", "SHINIUM (raw)", "example gem", "Shin", ""].map((n) => stuffNamed(all, n)?.kind)).toEqual(["refined", "ore", "item", undefined, undefined]);
    // By a spelling the price list has too.
    const two = [{ ...all[3], aka: ["Exampel Gem"] }];
    expect([stuffNamed(two, "exampel gem")?.called, pickStuff(two, "exampel")[0].label]).toEqual(["Example Gem", "Example Gem"]);
    expect(kindsOf("Whatsit")[0]).toBe("commodity");
    expect([kindsOf("Whatsit (Ore)")[0], kindsOf("Raw Whatsit")[0]]).toEqual(["ore", "ore"]);
    expect(kindsOf("Whatsit").map(kindChoice)).toEqual(["Other", "Refined", "Ore", "Hand-mined"]);
  });
});

describe("names that aren't places", () => {
  let asked: string[] = [];
  const stub = (answer: (url: string) => unknown) => {
    asked = [];
    vi.stubGlobal("fetch", (url: string) => (asked.push(url), Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(answer(url)) })));
  };
  afterEach(() => {
    vi.unstubAllGlobals();
    lists.state = null;
  });
  const stop = new AbortController().signal;

  it("are all of a short list, and those that start with what's typed first", () => {
    const ores = ["Copper", "Iron", "Tin", "Titanium"];
    expect(findNames(ores, "").length).toBe(4);
    expect(findNames(ores, " TI").map((c) => c.label)).toEqual(["Tin", "Titanium"]);
    expect(findNames(ores, "p").map((c) => c.label)).toEqual(["Copper"]);
    expect(findNames(["Lead", "Alloy"], "l").map((c) => c.label)).toEqual(["Lead", "Alloy"]);
    expect(findNames(ores, "gold")).toEqual([]);
  });
  it("are the price lists' only while they're on, and downloads none", async () => {
    stub((url) => (url.includes("/api/lists") ? { ready: false } : { rows: [] }));
    expect(await findThings("shield", stop)).toEqual([]);
    expect(asked).toEqual(["/api/lists?for=cargo"]);
    stub((url) => (url.includes("/api/lists") ? { ready: true } : { rows: [{ id: "i1", name: "Small Shield", category: "Shields", section: "Systems" }] }));
    lists.state = null;
    expect(await findThings("s", stop)).toEqual([]);
    expect(asked).toEqual([]);
    expect(await findThings("shield", stop)).toEqual([{ label: "Small Shield", sub: "Shields", id: "i1", section: "Systems" }]);
  });
  it("are the game's ships, asked for once they're read", async () => {
    stub(() => ({ result: { ships: [] } }));
    expect(await findModels("kite")).toEqual([]);
    stub(() => ({ result: { ships: [{ cls: "K", name: "Test Kite", have: 0 }, { cls: "B", name: "Test Barge", have: 1 }] } }));
    expect(await findModels("kite")).toEqual([{ label: "Test Kite", id: "K" }]);
    await findModels("barge");
    expect(asked.length).toBe(1);
  });
});

describe("where you are, to start a field with", () => {
  it("is where you landed, else what you're at, and nothing to put down there", () => {
    nowAt.where = "Example Station|Fenn|Alder";
    expect([hereNow(), hereNow(true)]).toEqual(["Example Station", "Example Station"]);
    nowAt.where = "|Fenn|Alder";
    expect([hereNow(), hereNow(true)]).toEqual(["Fenn", ""]);
    nowAt.where = "||";
    expect([hereNow(), hereNow(true)]).toEqual(["", ""]);
    nowAt.where = "";
    expect(hereNow()).toBe("");
  });
});
