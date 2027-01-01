import { afterEach, describe, expect, it, vi } from "vitest";
import { showDefault, showWords } from "./lang/lang.svelte";
import { age, best, fitLine, goOn, groupOffers, MAX_RECENT, NEAREST, noteSaid, pickable, price, priced, recent, savedRecent, searchRows, shopsFor, toParams, trust, viewed, whereabouts, type FinderQuery, type Offer } from "./finder.svelte";

const offer = (o: Partial<Offer> = {}): Offer => ({
  at: 1,
  shop: "Example Outfitters",
  place: "Lorville",
  planet: "Hurston",
  system: "Stanton",
  ring: 2,
  price: 100,
  t: 0,
  way: "buy",
  source: "uex",
  old: false,
  before: false,
  ...o,
});
const DAY = 86400000;

describe("the sections to pick from", () => {
  const cat = (name: string, n = 1) => ({ name, n });
  const left = [
    { name: "Armor", n: 3, categories: [cat("Arms"), cat("Helmets", 2)] },
    { name: "Drinks", n: 1, categories: [cat("Drinks")] },
  ];
  it("keeps the picked one, with nothing in it", () => {
    expect(pickable(left, "", "")).toBe(left);
    expect(pickable(left, "Armor", "Arms")).toBe(left);
    expect(pickable(left, "Systems", "").at(-1)).toEqual({ name: "Systems", n: 0, categories: [] });
    expect(pickable(left, "Armor", "Legs")[0].categories.at(-1)).toEqual(cat("Legs", 0));
    expect(pickable([], "Armor", "Legs")).toEqual([{ name: "Armor", n: 0, categories: [cat("Legs", 0)] }]);
  });
  it("lets it go when a filter leaves something, and nothing in it", () => {
    expect(goOn(left, "Systems", "Coolers")).toBe("");
    expect(goOn(left, "Armor", "Legs")).toBe("Armor");
    expect(goOn(left, "Armor", "Arms")).toBeNull();
    expect(goOn(left, "", "")).toBeNull();
    expect(goOn([], "Armor", "")).toBeNull(); // nothing anywhere: where you are isn't known
    expect(goOn(null, "Armor", "")).toBeNull(); // no filter
  });
});

describe("the Market's words", () => {
  it("says how far to trust a price", () => {
    const now = 70 * DAY;
    expect(trust(offer({ t: now - 3 * DAY }), "5.0", now)).toBe("3 d");
    expect(trust(offer({ old: true, before: true }), "5.0", now)).toBe("2 mo, old, before 5.0");
    expect(trust(offer({ before: true }), null, now)).toBe("2 mo");
  });
  it("says how old a price is", () => {
    const now = 1000 * DAY;
    const said = [0, 0.9, 1, 59, 60, 400, 800].map((d) => age(now - d * DAY, now));
    expect(said).toEqual(["today", "today", "1 d", "59 d", "2 mo", "13 mo", "2 y"]);
    expect(age(now + DAY, now)).toBe("today"); // a clock that disagrees
  });
  it("names the system only when it helps", () => {
    expect(whereabouts(offer())).toBe("Lorville, Hurston");
    expect(whereabouts(offer({ ring: 3 }))).toBe("Lorville, Hurston, Stanton");
    expect(whereabouts(offer({ ring: null, planet: "" }))).toBe("Lorville, Stanton");
    expect(whereabouts(offer({ ring: null }), true)).toBe("Lorville, Hurston");
  });
  it("writes prices the same everywhere", () => expect(price(2550000)).toBe("2,550,000"));
});

describe("an item's prices", () => {
  it("are grouped by how near, one way at a time", () => {
    const all = [offer({ ring: 0 }), offer({ ring: 0, price: 120 }), offer({ ring: 3 }), offer({ ring: 0, way: "rent" })];
    expect(groupOffers(all, "buy").map((g) => [g.name, g.offers.length])).toEqual([
      ["Where you are", 2],
      ["Elsewhere", 1],
    ]);
  });
  it("are grouped by system when nobody knows where you are", () => {
    const all = [offer({ ring: null }), offer({ ring: null, system: "Pyro" }), offer({ ring: null })];
    expect(groupOffers(all, "buy").map((g) => [g.name, g.offers.length])).toEqual([
      ["Stanton", 2],
      ["Pyro", 1],
    ]);
  });
});

describe("an item sold in many shops", () => {
  const many = Array.from({ length: 14 }, (_, n) => offer({ shop: `Shop ${n}`, ring: n < 3 ? 0 : 3, price: 200 - n }));
  it("shows the nearest ten, and how many more there are", () => {
    const { shown, more, count, top } = shopsFor([...many, offer({ way: "rent", price: 1 })], "buy", false);
    expect(shown).toEqual(many.slice(0, NEAREST));
    expect([more, count]).toEqual([4, 14]);
    expect(top?.shop).toBe("Shop 13"); // the lowest is known even while it isn't shown
  });
  it("shows them all when asked", () => {
    const { shown, more } = shopsFor(many, "buy", true);
    expect([shown.length, more]).toEqual([14, 0]);
  });
  it("has nothing to hide with ten or fewer, or none", () => {
    expect(shopsFor(many.slice(0, 10), "buy", false).more).toBe(0);
    expect(shopsFor(many, "rent", false)).toEqual({ shown: [], more: 0, count: 0, top: null });
  });
});

describe("what an item's prices come down to", () => {
  it("is the nearest and the cheapest", () => {
    const [near, low] = [offer({ ring: 0, price: 120 }), offer({ ring: 3, price: 90 })];
    expect(best([near, offer({ ring: 0, price: 130 }), low, offer({ way: "rent", price: 1 })])).toEqual({ way: "buy", near, top: low });
    expect(best([])).toBe(null);
  });
  it("is what it rents for when nobody sells it, and never a guess at the nearest", () => {
    const rent = offer({ way: "rent", ring: null });
    expect(best([rent])).toEqual({ way: "rent", near: null, top: rent });
  });
  it("says how far to trust a price", () => {
    expect(trust(offer({ t: 0, old: true, before: true }), "5.0", 90 * DAY)).toBe("3 mo, old, before 5.0");
    expect(trust(offer({ t: 0, before: true }), null, DAY)).toBe("1 d");
  });
});

describe("what was viewed", () => {
  it("is the last few, newest first, each once", () => {
    for (let n = 0; n < MAX_RECENT + 3; n++) viewed(`i${n}`);
    viewed("i9");
    expect(recent.ids.slice(0, 2)).toEqual(["i9", `i${MAX_RECENT + 2}`]);
    expect([recent.ids.length, new Set(recent.ids).size]).toEqual([MAX_RECENT, MAX_RECENT]);
    const none = { q: "", section: "", category: "", way: "" as const, shop: "recent" as const, fits: "", sort: "near" as const };
    expect(toParams(none).get("ids")).toBe(recent.ids.join(","));
  });
  it("is nothing when what was kept isn't a list", () => {
    expect(["{}", "no", null, '[1,"a"]'].map(savedRecent)).toEqual([[], [], [], ["a"]]);
  });
});

describe("a search", () => {
  it("sends only what's set", () => {
    const none = { q: "  ", section: "", category: "", way: "" as const, shop: "" as const, fits: "", sort: "near" as const };
    expect(toParams(none).toString()).toBe("sort=near&limit=40");
    const p = toParams({ ...none, q: " beam & co ", shop: "here", way: "rent" }, 40);
    expect([p.get("q"), p.get("here"), p.get("way"), p.get("offset")]).toEqual(["beam & co", "1", "rent", "40"]);
    expect(toParams({ ...none, fits: "TEST_Kite" }).get("fits")).toBe("TEST_Kite");
  });
});

describe("which ships a part goes on", () => {
  const fits = (yours: [string, number][], others: number, have = 1) =>
    fitLine({ size: 1, all: true, have, yours: yours.map(([name, places]) => ({ name, places })), others: Array(others).fill("Test Barge") });
  it("says yours first, with how many places when there are more", () => {
    expect(fits([["Test Kite", 2], ["Test Heron", 1]], 12)).toBe("Owned: Test Kite (2), Test Heron, and 12 other ships");
    expect(fits([["Test Kite", 1]], 1)).toBe("Owned: Test Kite, and 1 other ship");
    expect(fits([["Test Kite", 1]], 0)).toBe("Owned: Test Kite");
  });
  it("says when it's none of yours, and nothing about yours when you have none", () => {
    expect(fits([], 3)).toBe("None owned, 3 other ships");
    expect(fits([], 3, 0)).toBe("3 ships");
    expect(fits([], 0)).toBe("No ship listed for this part");
  });
  it("names them when only the ones you picked can say", () => {
    const some = { size: 3, all: false, have: 2, yours: [{ name: "Test Kite", places: 4 }], others: ["Test Barge"] };
    expect(fitLine(some)).toBe("Test Kite (4), Test Barge");
    expect(fitLine({ ...some, yours: [], others: [] })).toBe("No ship you've picked so far");
  });
});

describe("the same search again", () => {
  const query: FinderQuery = { q: "", section: "Armor", category: "", way: "", shop: "", fits: "", sort: "near" };
  const asked: string[] = [];
  const stub = (total: number) => {
    asked.length = 0;
    vi.stubGlobal("fetch", (url: string) => {
      const p = new URL(url, "http://x").searchParams;
      const [from, n] = [Number(p.get("offset") ?? 0), Number(p.get("limit"))];
      asked.push(`${from}+${n}`);
      const rows = Array.from({ length: Math.max(0, Math.min(total - from, n)) }, (_, i) => ({ id: `r${from + i}` }));
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ total, rows }) });
    });
  };
  afterEach(() => vi.unstubAllGlobals());
  const go = async (rows: number) => (await searchRows(query, rows, new AbortController().signal)).rows.map((r) => r.id);

  it("has every row Show more brought, in as few answers as it takes", async () => {
    stub(500);
    expect((await go(40)).length).toBe(40);
    expect(asked).toEqual(["0+40"]);
    stub(500);
    const rows = await go(240);
    expect([rows.length, new Set(rows).size, rows[239]]).toEqual([240, 240, "r239"]);
    expect(asked).toEqual(["0+100", "100+100", "200+40"]);
  });
  it("ends where there's no more, and starts with a page", async () => {
    stub(70);
    expect((await go(120)).length).toBe(70);
    expect(asked).toEqual(["0+100"]);
    stub(0);
    expect(await go(0)).toEqual([]);
    expect(asked).toEqual(["0+40"]);
  });
});

describe("a ship's note (decision 375.1)", () => {
  afterEach(showDefault);
  it("is said from its number where the agent gives one, and reads the same in English", () => {
    expect(noteSaid({ note: "96 SCU of cargo", cargo: 96 })).toBe("96 SCU of cargo");
    expect(noteSaid({ note: "5400 SCU of cargo", cargo: 5400 })).toBe("5400 SCU of cargo");
    showWords("fr", [{ "market.item.cargo": "{n} SCU de cargaison" }]);
    expect(noteSaid({ note: "96 SCU of cargo", cargo: 96 })).toBe("96 SCU de cargaison");
  });
  it("stays as it came from an older agent, and for a ship with no cargo", () => {
    showWords("fr", [{ "market.item.cargo": "{n} SCU de cargaison" }]);
    expect(noteSaid({ note: "96 SCU of cargo" })).toBe("96 SCU of cargo");
    expect(noteSaid({ note: "", cargo: null })).toBe("");
    expect(noteSaid({ note: "", cargo: 12 })).toBe("");
  });
});

describe("where to sell", () => {
  const pays = [offer({ way: "sell", ring: 0, price: 90 }), offer({ way: "sell", ring: 2, price: 140 }), offer({ way: "sell", ring: 3, price: 120 })];
  it("has the highest for its best price", () => {
    expect(shopsFor(pays, "sell", false).top?.price).toBe(140);
    const sum = best(pays)!;
    expect([sum.way, sum.near?.price, sum.top.price]).toEqual(["sell", 90, 140]);
    expect(best(pays.map((o) => ({ ...o, ring: null })))?.near).toBeNull();
  });
  it("is asked for in place of the way to get it", () => {
    const q: FinderQuery = { q: "", section: "", category: "", way: "craft", sell: true, shop: "here", fits: "", sort: "price" };
    expect(toParams(q).toString()).toBe("sort=price&limit=40&way=sell&here=1");
    expect(toParams({ ...q, sell: false }).get("way")).toBe("craft");
  });
});

describe("what's sold by the piece and by the SCU", () => {
  const at = (o: Partial<Offer>) => ({ at: 1, shop: "S", place: "P", planet: "", system: "Stanton", ring: 0, price: 1, t: 0, way: "buy", source: "uex", old: false, before: false, ...o }) as Offer;
  const offers = [at({ price: 209 }), at({ price: 50000, box: 1 }), at({ at: 2, price: 205 })];
  it("keeps the two kinds of price apart, so the lowest is the lowest of its own", () => {
    expect(best(priced(offers, false))?.top.price).toBe(205);
    expect(best(priced(offers, true))?.top.price).toBe(50000);
  });
});
