import { describe, expect, it } from "vitest";
import { age, groupOffers, price, toParams, trust, whereabouts, type Offer } from "./finder.svelte";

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

describe("the Finder's words", () => {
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

describe("a search", () => {
  it("sends only what's set", () => {
    const none = { q: "  ", section: "", category: "", way: "" as const, here: false, sort: "near" as const };
    expect(toParams(none).toString()).toBe("sort=near&limit=40");
    const p = toParams({ ...none, q: " beam & co ", here: true, way: "rent" }, 40);
    expect([p.get("q"), p.get("here"), p.get("way"), p.get("offset")]).toEqual(["beam & co", "1", "rent", "40"]);
  });
});
