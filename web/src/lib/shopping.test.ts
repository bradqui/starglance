import { afterEach, describe, expect, it } from "vitest";
import { showDefault, showWords } from "./lang/lang.svelte";
import { forShips, byPlace, canCraft, goneSince, heldAt, lineCost, listedIds, materialsOf, much, oreComing, parsePrice, parseQuality, parseScu, progress, shown, stopCost, stops, toMine, towards, target, waitsFor, wantedOn, withPlan, type Line, type List, type Material, type ShoppingPart, type Where } from "./shopping.svelte";

const line = (what: string, place: string, ring: number | null, extra: Partial<Line> = {}, shop = "Example Outfitters", price = 10): Line => ({
  id: what,
  what,
  kind: "item",
  unit: "count",
  section: "Systems",
  category: "",
  ref: what,
  item: "i1",
  amount: 2,
  met: 0,
  left: 2,
  how: null,
  got: [],
  have: [],
  offer: { at: 1, shop, place, planet: "", system: "Stanton", ring, price, t: 0, way: "buy", source: "uex", old: false, before: false },
  ...extra,
});

describe("where to go", () => {
  it("is by place, nearest first, with the shops in it", () => {
    const s = stops([
      line("far", "Ruin Station", 3),
      line("a", "Lorville", 0),
      line("b", "Lorville", 0, {}, "Placeholder Parts"),
      line("met", "Orison", 1, { left: 0 }),
      line("unsold", "", null, { offer: null }),
    ]);
    expect(s.map((x) => [x.place, x.shops.length])).toEqual([
      ["Lorville", 2],
      ["Ruin Station", 1],
    ]);
    expect(stopCost(s[0])).toBe(40);
  });
  it("never counts a day's rent as a price", () => {
    const l = line("ship", "Lorville", 0);
    l.offer!.way = "rent";
    expect(stopCost(stops([l])[0])).toBe(0);
  });
});

describe("the list that's added to", () => {
  const list = (id: string, done = false): List => ({ id, name: id, done, closed: null, lines: [], materials: [], met: 0, spent: 0 });
  const state = { lists: [list("a"), list("b"), list("c", true)] } as ShoppingPart;
  it("is the one being worked on, while it's open", () => {
    expect(target(state, "b")?.id).toBe("b");
    expect(target(state, "c")?.id).toBe("a");
    expect(target(state, "gone")?.id).toBe("a");
    expect(target({ ...state, lists: [] }, "a")).toBe(null);
    expect(target(null, null)).toBe(null);
  });
  it("shows a finished one when that's picked", () => {
    expect(shown(state, "c")?.id).toBe("c");
    expect(shown(state, null)?.id).toBe("a");
  });
  it("has a plan only when it's this list's", () => {
    const a = { ...list("a"), lines: [line("x", "Lorville", 0, { offer: undefined })] };
    const offer = line("x", "Lorville", 0).offer!;
    const plan = { list: "a", items: { x: "i1" }, offers: { x: offer } } as unknown as Where;
    expect(withPlan(a, plan)[0]).toMatchObject({ item: "i1", offer });
    expect(withPlan(a, { ...plan, list: "b" })[0]).toMatchObject({ item: null, offer: null });
  });
});

describe("a price as it's typed", () => {
  it("may have thousands marked, and is never part of one", () => {
    expect(["24000", "24,000", "24.000", " 1 200 000 ", "0"].map(parsePrice)).toEqual([24000, 24000, 24000, 1200000, 0]);
    for (const odd of ["1.5", "24,00", "-5", "5k", "1,2000"]) expect(parsePrice(odd), odd).toBeNaN();
    expect(parsePrice("  ")).toBe(null);
  });
});

describe("what's on your lists, in the Market", () => {
  const list = (name: string, lines: Line[], done = false): List => ({ id: name, name, done, closed: null, lines, materials: [], met: 0, spent: 0 });
  const uuid = "00000000-0000-0000-0000-000000000001";
  const known = line("Shield", "Lorville", 0, { ref: uuid, amount: 3, met: 1 });
  const numbered = line("Cola", "Lorville", 0, { ref: "uex-i7" });
  const s = { lists: [list("A", [known, numbered]), list("B", [known, line("x", "", 0, { ref: "" })]), list("Old", [line("y", "", 0)], true)], undo: null } as ShoppingPart;
  it("is what the open ones want, each thing once", () => {
    expect(listedIds(s)).toEqual([uuid, "uex-i7"]);
    expect(listedIds(null)).toEqual([]);
  });
  it("is the same thing by the game's id, or by a number and its name", () => {
    expect(wantedOn(s, { id: uuid, name: "Renamed" }).map((w) => [w.list, w.amount, w.met])).toEqual([
      ["A", 3, 1],
      ["B", 3, 1],
    ]);
    expect(wantedOn(s, { id: "uex-i7", name: "COLA" })).toHaveLength(1);
    expect(wantedOn(s, { id: "uex-i7", name: "Another drink" })).toEqual([]);
  });
});

describe("crafting", () => {
  const metal = (what: string, met: number, amount: number, extra: Partial<Material> = {}): Material => ({
    ...line(what, "Lorville", 0),
    unit: "SCU",
    amount,
    met,
    left: Math.max(0, amount - met),
    quality: null,
    asked: 0,
    loose: [],
    coming: [],
    for: [{ id: "gun", what: "Gun", n: amount }],
    ...extra,
  });
  const of = [
    { what: "Titanium", unit: "SCU", n: 0.1, min: 0 },
    { what: "Glowstone", unit: "count", n: 2, min: 0 },
  ];
  const gun = line("Gun", "", null, { offer: null, how: { t: "craft" }, craft: { s: 60, of, choice: false }, left: 3 });
  const stones = (met: number) => metal("glowstone", met, 6, { unit: "count" });

  it("waits for what isn't counted yet", () => {
    expect(waitsFor(gun, [metal("Titanium", 0.1, 0.3), stones(6)])).toEqual(["Titanium"]);
    expect(waitsFor(gun, [metal("Titanium", 0.3, 0.3), stones(6)])).toEqual([]);
  });

  it("can make as many as the scarcest material does, and no more than are wanted", () => {
    expect(canCraft(gun, [metal("Titanium", 0.3, 0.3), stones(4)])).toBe(2);
    expect(canCraft(gun, [metal("Titanium", 0.3, 0.3), stones(60)])).toBe(3);
    expect(canCraft(gun, [metal("Titanium", 0.3, 0.3)])).toBe(0);
    expect(canCraft(line("Hat", "Lorville", 0), [])).toBe(0);
  });

  it("counts whole boxes at a stop, and the plan is only its own list's", () => {
    const offer = { ...line("x", "Lorville", 0).offer!, price: 800, box: 4, buys: 4 };
    const list: List = { id: "a", name: "a", done: false, closed: null, lines: [gun], materials: [metal("Titanium", 0, 0.3)], met: 0, spent: 0 };
    const where = { list: "a", offers: { Titanium: offer } } as unknown as Where;
    const [m] = materialsOf(list, where);
    expect(lineCost(m)).toBe(3200);
    expect(stopCost(stops([m])[0])).toBe(3200);
    expect(materialsOf(list, { ...where, list: "b" })[0].offer).toBeNull();
  });

  it("says how far along a material is, where it is and what ore is on its way", () => {
    expect(progress(metal("Titanium", 0.3, 0.42))).toBe("0.3 of 0.42 SCU");
    expect(progress(stones(4))).toBe("4 of 6");
    expect([heldAt({ place: "ARC-L1", inside: "Mule" }), heldAt({ place: "ARC-L1" }), heldAt({ place: null })]).toEqual(["in Mule, at ARC-L1", "at ARC-L1", "place not said"]);
    const ore = (n: number) => ({ id: `${n}`, n, quality: null, place: null, inside: null, refining: false, ready: null });
    expect(oreComing(metal("Titanium", 0, 1, { coming: [ore(0.1), ore(0.2)] }))).toBe(0.3);
  });

  it("reads amounts and qualities as they're typed", () => {
    expect(["0.42", "0,42", "3", "0", "-1", "1.2345", ""].map(parseScu)).toEqual([0.42, 0.42, 3, NaN, NaN, NaN, NaN]);
    expect(["", "0", "1000", "1001", "7.5"].map(parseQuality)).toEqual([null, 0, 1000, NaN, NaN]);
    expect([much(0.42, "SCU"), much(1200, "count")]).toEqual(["0.42 SCU", "1,200"]);
  });

  describe("what to mine, for all the lists", () => {
    const list = (id: string, done: boolean, ...materials: Material[]): List => ({ id, name: id, done, closed: null, lines: [], materials, met: 0, spent: 0 });
    const ti = (id: string, left: number, how: Material["how"], extra: Partial<Material> = {}) => metal("Titanium", 0, left, { id, how, ...extra });
    const s = {
      undo: null,
      lists: [
        list("A", false, ti("a", 0.1, { t: "mine", place: "Lyria" }), metal("Copper", 0, 1, { id: "c", how: null })),
        list("B", false, ti("b", 0.2, { t: "mine", place: "lyria" }), metal("Gold", 0, 1, { id: "g", how: { t: "buy" } })),
        list("C", false, ti("d", 0.3, { t: "mine", place: "Daymar" })),
        list("Old", true, ti("o", 9, { t: "mine" })),
      ],
    };

    it("adds up what the open ones mine, and what no shop has", () => {
      expect(toMine(s, null).map((d) => [d.what, d.left, d.parts.map((p) => p.list)])).toEqual([["Titanium", 0.6, ["A", "B", "C"]]]);
      expect(toMine(s, ["c"]).map((d) => d.what)).toEqual(["Copper", "Titanium"]);
    });

    it("is by place, however that was typed, and what has none is last", () => {
      const at = byPlace(toMine(s, ["c"])).map((p) => [p.place, p.digs.map((d) => [d.dig.what, d.left])]);
      expect(at).toEqual([
        ["Daymar", [["Titanium", 0.3]]],
        ["Lyria", [["Titanium", 0.3]]],
        ["", [["Copper", 1]]],
      ]);
    });

    it("says what you have towards it, each entry once, and how much ore is good enough", () => {
      const ore = (id: string, n: number, quality: number, refining = false) => ({ id, n, quality, place: null, inside: null, refining, ready: null });
      const have = [{ id: "h", n: 0.4 }] as Material["have"];
      const mine = { t: "mine" } as const;
      const a = ti("a", 1, mine, { coming: [ore("x", 1.2, 560), ore("y", 0.5, 720), ore("z", 2, 810, true)], have });
      const b = ti("b", 1, mine, { quality: 700, coming: [ore("y", 0.5, 720), ore("z", 2, 810, true)], have });
      const [dig] = toMine({ undo: null, lists: [list("A", false, a), list("B", false, b)] }, null);
      expect(towards(dig)).toEqual({ ore: 1.7, refining: 2, refined: 0.4, best: 700, good: 2.5 });
    });
  });
});

describe("something counted that's no longer yours (decision 375.1)", () => {
  afterEach(showDefault);
  it("reads in English as it always did, for every way the records say it went", () => {
    expect(["used", "sold", "lost", "handed in", "entered wrong", "collected", "removed"].map(goneSince)).toEqual([
      "used since",
      "sold since",
      "lost since",
      "handed in since",
      "entered wrong since",
      "collected since",
      "removed since",
    ]);
    // One this page doesn't know: the agent's own word, as before.
    expect(goneSince("traded")).toBe("traded since");
  });
  it("is said by the state's id in another language", () => {
    showWords("fr", [{ "req.gone.handed_in": "remis depuis", "req.counted.gone": "{state, select, used {utilisé depuis} other {{state} depuis}}" }]);
    expect(goneSince("handed in")).toBe("remis depuis");
    expect(goneSince("used")).toBe("utilisé depuis");
    expect(goneSince("traded")).toBe("traded depuis");
  });
});

it("says which ships a line is for", () => {
  const line = (amount: number, ...ships: [string, number][]) => ({ amount, ships: ships.map(([name, n]) => ({ name, n })) }) as never;
  expect(forShips(line(2))).toBe("");
  expect(forShips(line(2, ["Kite", 2]))).toBe("For Kite");
  expect(forShips(line(3, ["Kite", 2]))).toBe("For Kite (2)");
  expect(forShips(line(3, ["Kite", 1], ["Barge", 1], ["Heron", 1]))).toBe("For Kite (1), Barge (1) and Heron (1)");
});
