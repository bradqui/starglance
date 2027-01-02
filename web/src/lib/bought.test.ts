import { describe, expect, it } from "vitest";
import en from "../lang/en.json";
import { idsOf, newOnes, pickedAnswer, waySaid, aboutKind, alike, boughtKinds, byDay, canAdd, choice, countOf, daySaid, eachOf, every, exceptions, findBought, findLearned, firstRows, inAll, joined, kindName, likely, mark, mixed, ofKind, sortOf, trackedBy, untold, waysIn, whyNot, type BoughtState, type Purchase } from "./bought";
import type { Thing } from "./cargo";

const NOON = new Date(2026, 11, 27, 12).getTime();
const HOUR = 3600_000;
const bought = (id: string, o: Partial<Purchase> = {}): Purchase => ({
  id, item: "cola", name: "Fernway Cola", kind: "food", thing: "item", t: NOON, n: 1, unit: "count", paid: 6, place: "Example Station", sure: true,
  tracked: false, asks: false, entries: [], left: 0, became: null, counts: [], wanted: [], ...o,
});
const state = (o: Partial<BoughtState> = {}): BoughtState => ({
  read: true, own: [], lists: "count", rows: [], waiting: [], older: 0, past: 0, back: [],
  kinds: [{ id: "parts", label: "Ship parts and weapons", on: true }, { id: "ships", label: "Ships and vehicles", on: true }, { id: "food", label: "Food and drinks", on: false }, { id: "wear", label: "Clothing", on: false }, { id: "rest", label: "Everything else", on: false }],
  ...o,
});
const need = { need: "n", list: "Hauler refit", n: 1 };

describe("what you bought", () => {
  it("is by day, with what each day cost", () => {
    const days = byDay([bought("a"), bought("b", { t: NOON - HOUR, paid: 12 }), bought("c", { t: NOON - 24 * HOUR })], NOON);
    expect(days.map((d) => [d.label, d.rows.map((p) => p.id), d.paid])).toEqual([["Today", ["a", "b"], 18], ["Yesterday", ["c"], 6]]);
    expect(byDay([bought("d", { t: NOON - 900 * 24 * HOUR })], NOON)[0].label).toContain("2024");
  });
  it("is all there, unless a search says otherwise: one nobody can name too", () => {
    const rows = [bought("a"), bought("b", { name: null, kind: null }), bought("c", { asks: true }), bought("d", { became: "used" })];
    expect(findBought(state(), rows, " ")).toHaveLength(4);
    expect(findBought(state(), rows, "unnamed ITEM").map((p) => p.id)).toEqual(["b"]);
    expect(findBought(state(), rows, "drinks station")).toHaveLength(3);
  });
  it("has each one once when the older ones overlap, or one was taken back", () => {
    const s = state({ rows: [bought("a"), bought("b")], back: [bought("d")] });
    const ids = (rows: Purchase[]) => rows.map((p) => p.id);
    expect(ids(every(s, [bought("b"), bought("c"), bought("d")]).dated)).toEqual(["a", "b", "c"]);
    const asks = { ...s, waiting: [bought("c", { asks: true }), bought("e", { asks: true })], older: 1 };
    expect(ids(every(asks, []).waiting)).toEqual(["c", "e"]);
    expect(ids(every(asks, [bought("c")]).waiting), "one is by its day once that's here").toEqual(["e"]);
    expect(inAll(asks)).toBe(5);
  });
  it("says of how much a day's sum is, when a filter leaves something out", () => {
    const all = [bought("a", { paid: 4200 }), bought("b", { paid: 8730, kind: "parts" }), bought("c", { t: NOON - 24 * HOUR })];
    const days = byDay(all.filter((p) => ofKind(p, "item:food")), NOON, all);
    expect(days.map(daySaid)).toEqual(["4,200 of 12,930 aUEC", "6 aUEC"]);
    const first = firstRows(byDay(all, NOON), 1);
    expect(first.map((d) => [d.rows.length, daySaid(d)]), "the rest of the day is only further down").toEqual([[1, "12,930 aUEC"]]);
  });
  it("is one row for the same loot from one place, minutes apart", () => {
    const loot = (id: string, min: number, o: Partial<Purchase> = {}) => bought(id, { how: "looted", item: "pen", paid: 0, t: NOON - min * 60_000, ...o });
    const ids = (rows: Purchase[]) => joined(rows).map((p) => p.ids ?? p.id);
    const burst = [loot("e", 0), loot("ammo", 1, { item: "ammo" }), loot("d", 4), loot("c", 8), loot("b", 20), loot("a", 21, { place: "Another Station" })];
    expect(ids(burst)).toEqual([["e", "d", "c"], "ammo", "b", "a"]);
    expect(joined(burst)[0]).toMatchObject({ id: "c", n: 3, t: NOON });
    expect(ids([loot("b", 0), loot("a", 1, { became: "used" })]), "not once something else became of one").toEqual(["b", "a"]);
    expect(ids([bought("b"), bought("a")]), "a purchase has its price").toEqual(["b", "a"]);
    const listed = (id: string, min: number) => loot(id, min, { entries: [`${id}1`], left: 1, counts: [need] });
    expect(joined([listed("b", 0), listed("a", 1)])[0]).toMatchObject({ entries: ["b1", "a1"], left: 2, counts: [{ ...need, n: 2 }] });
  });
  it("asks once about all you picked up, the same ones as one row", () => {
    const got = (id: string, o: Partial<Purchase> = {}) => bought(id, { how: "picked_up", kind: "parts", item: "pistol", asks: true, paid: 0, ...o });
    const rows = [got("d"), got("c"), got("b", { item: "helmet" }), got("a", { asks: false }), bought("rover", { kind: "ships", asks: true })];
    const ask = newOnes(rows);
    expect(ask.map((p) => [p.id, p.n])).toEqual([["c", 2], ["b", 1]]);
    expect(pickedAnswer(ask, new Set())).toEqual({ action: "picked_up", new: ["d", "c", "b"], own: [] });
    expect(pickedAnswer(ask, new Set(["c"]))).toEqual({ action: "picked_up", new: ["b"], own: ["d", "c"] });
    expect(newOnes(rows, 1).flatMap(idsOf), "no more than one answer can have").toEqual(["d"]);
    expect([mark(rows[0])?.text, mark(rows[4])?.text, waySaid("picked_up")]).toEqual(["New?", "Bought or rented?", "Picked up"]);
    expect(joined([got("b"), got("a", { asks: false })]), "not with one that was answered").toHaveLength(2);
  });
  it("has a commodity that's had by the piece among the commodities, as the Ledger does", () => {
    const kinds = [...state().kinds, { id: "picked", label: "Gems, plants, and the like", on: true }];
    const gem = bought("g", { how: "looted", name: "Example Gem", kind: "picked", thing: "piece", group: "Minerals", paid: 0 });
    expect(sortOf(state({ kinds }), gem)).toBe("Minerals · Hand-mined");
    expect([ofKind(gem, "material"), ofKind(gem, "item"), ofKind(gem, "item:picked")]).toEqual([true, false, false]);
    expect(findBought(state({ kinds }), [gem, bought("a")], "minerals").map((p) => p.id)).toEqual(["g"]);
  });
  it("finds a blueprint by its name or by what it is, and has its kind in the filter", () => {
    const b = { id: "b", how: "blueprint" as const, t: NOON, name: "Test Rifle", print: "rifle" };
    expect([findLearned([b], "rifle blue"), findLearned([b], "cola"), findLearned([b], "", "ship"), findLearned([b], "", "blueprints")].map((x) => x.length)).toEqual([1, 0, 0, 1]);
    expect(boughtKinds(state(), [bought("a")], true, 2).at(-1)).toMatchObject({ id: "blueprints", n: 2 });
    expect(boughtKinds(state(), [bought("a")], true).some((x) => x.id === "blueprints")).toBe(false);
    expect(byDay(mixed([bought("a")], [b, { ...b, id: "c" }]), NOON)[0].rows, "each is a row of its own").toHaveLength(3);
  });
  it("says that it may be more, of what comes in piles", () => {
    const loot = (o: Partial<Purchase>) => bought("a", { how: "looted", least: true, ...o });
    expect([countOf(loot({ kind: "ammo" })), countOf(loot({ kind: null })), countOf(loot({ kind: "parts" })), countOf(loot({ kind: "ammo", least: false }))]).toEqual(["at least 1", "at least 1", "1", "1"]);
  });
  it("offers the ways there's something of, and the picked one", () => {
    expect(waysIn([bought("a")])).toEqual(["bought"]);
    expect(waysIn([bought("a", { how: "looted" }), bought("b", { how: "bought" })])).toEqual(["bought", "looted"]);
    expect(waysIn([bought("a")], "looted")).toEqual(["bought", "looted"]);
  });
  it("is filtered by the Ledger's kinds, with those of Tracking under Items", () => {
    const rows = [
      bought("cola"), bought("pistol", { kind: "parts" }), bought("suit", { kind: "ships" }), bought("rover", { kind: "ships", thing: "ship" }),
      bought("scrap", { kind: "rest", thing: "commodity", unit: "SCU" }), bought("odd", { kind: null, thing: null, name: null }), bought("mine", { kind: null, name: "My thing" }),
    ];
    const line = (whole: boolean) => boughtKinds(state(), rows, whole).map((x) => [x.under ? `- ${x.label}` : x.label, x.n]);
    expect(line(true)).toEqual([["Items", 4], ["- Ship parts and weapons", 1], ["- Food and drinks", 1], ["Ships", 1], ["Commodities", 1], ["Unknown type", 2]]);
    expect(line(false).every((x) => x[1] === null), "no numbers as long as some aren't here").toBe(true);
    expect(rows.filter((p) => ofKind(p, "")).length).toBe(7);
    const pens = [1, 2, 3].map((i) => bought(`pen${i}`, { how: "looted", item: "pen" }));
    expect(boughtKinds(state(), pens, true)[0].n, "as many as the rows there are").toBe(1);
    expect([untold(rows, ""), untold(rows, "item"), untold(rows, "item:food"), untold(rows, "?")]).toEqual([0, 1, 2, 0]);
  });
  it("says what waits for you before what's settled", () => {
    expect(mark(bought("a"))).toBeNull();
    expect(mark(bought("a", { name: null }))?.text).toBe("Unnamed");
    expect(mark(bought("a", { asks: true }))?.text).toBe("Bought or rented?");
    expect(mark(bought("a", { entries: ["x"], wanted: [need] }))?.text).toBe("Needed on a list");
    expect(mark(bought("a", { entries: ["x"], counts: [need] }))?.text).toBe("On a list");
    expect(mark(bought("a", { entries: ["x"], counts: [{ ...need, done: true }] }))?.text, "that list is finished").toBe("In the Ledger");
    expect(mark(bought("a", { entries: ["x"], counts: [{ ...need, done: true }, need] }))?.text).toBe("On a list");
    expect(mark(bought("a", { entries: ["x"] }))?.text).toBe("In the Ledger");
    expect(mark(bought("a", { became: "handed in" }))?.text).toBe("Handed in");
  });
  it("tells the price of each", () => {
    expect(eachOf(bought("a", { n: 3, paid: 285 }))).toBe("3 × 95");
    expect(eachOf(bought("a", { n: 2.5, unit: "SCU", paid: 900 }))).toBe("2.50 SCU");
  });
});

describe("this purchase", () => {
  it("can go in when it has a name and nothing became of it, with the others like it", () => {
    const rows = [bought("a"), bought("b"), bought("c", { entries: ["x"] }), bought("d", { became: "used" }), bought("e", { item: "pen" })];
    expect(alike(rows[0], rows).map((p) => p.id)).toEqual(["a", "b"]);
    expect([bought("a", { name: null }), bought("a", { asks: true }), bought("a", { became: "rented" })].some(canAdd)).toBe(false);
  });
  it("says why it isn't in the Ledger, and never what a later switch says", () => {
    expect(whyNot(state(), bought("a"))).toBe("Not in the Ledger: tracking is off for Food and drinks");
    expect(whyNot(state(), bought("a", { kind: "wear" }))).toBe("Not in the Ledger: tracking is off for Clothing");
    expect(whyNot(state(), bought("a", { tracked: true }))).toBe("Not in the Ledger");
    expect(whyNot(state(), bought("a", { kind: "parts" }))).toMatch(/tracking is off for this item$/);
    expect(whyNot(state(), bought("a", { kind: null }))).toMatch(/unknown type$/);
  });
});

describe("from now on", () => {
  it("is as the kind is, unless the item has a choice of its own", () => {
    expect(trackedBy(state(), bought("a"))).toBe("Applies to future items. Currently follows food and drinks.");
    const s = state({ own: [{ item: "cola", name: "Fernway Cola", kind: "food", on: true }] });
    expect(trackedBy(s, bought("a", { tracked: true }))).toBe("Applies to future items. Set for this item: food and drinks are off.");
    expect(trackedBy(state(), bought("a", { kind: "ships" }))).toContain("Always asks");
    expect(trackedBy(state(), bought("a", { kind: null, name: null }))).toContain("once it has a name");
  });
  it("needs no choice where the kind says the same", () => {
    expect([choice(state(), bought("a"), true), choice(state(), bought("a"), false)]).toEqual([true, null]);
    const odd = bought("a", { kind: null, name: null });
    expect([choice(state(), odd, true), choice(state(), odd, false)]).toEqual([true, null]);
  });
  it("shows an exception under its kind, and one of no known kind too", () => {
    const own = [{ item: "a", name: "A", kind: "food", on: true }, { item: "b", name: "B", kind: "food", on: false }, { item: "c", name: null, kind: null, on: true }];
    expect(exceptions(state({ own }), "food").map((o) => o.item)).toEqual(["a"]);
    expect(exceptions(state({ own }), null).map((o) => o.item)).toEqual(["c"]);
  });
  it("has the words of every kind of goods: its name, the same inside a sentence, and its line", () => {
    // (The agent's kinds, `goods.SORTS`: the page says each by its id, and one it doesn't know as the agent names it.)
    const words = en as Record<string, string>;
    for (const id of ["parts", "ships", "paint", "armor", "guns", "tools", "boxes", "ammo", "meds", "food", "wear", "decor", "picked", "trade", "rest"])
      for (const key of [`told.kind.${id}`, `ledger.bought.within.${id}`, `ledger.bought.about.${id}`]) expect(words[key], key).toBeTruthy();
    for (const id of ["ammo", "meds", "food"]) expect(words[`ledger.bought.about_used.${id}`], id).toContain(words[`ledger.bought.about.${id}`]);
    expect([kindName({ id: "food", label: "As the agent says it", on: false }), kindName({ id: "new", label: "A new kind", on: false })]).toEqual(["Food and drinks", "A new kind"]);
  });
  it("says how to say that something is used, only while it's tracked", () => {
    expect(aboutKind({ id: "food", label: "", on: true })).toContain("Mark it as Used");
    expect(aboutKind({ id: "food", label: "", on: false })).not.toContain("Mark it as Used");
    expect(aboutKind({ id: "new", label: "", on: false })).toBe("");
  });
});

describe("where it is", () => {
  const thing = (id: string, o: Partial<Thing> = {}) => ({ id, what: id, name: null, kind: "item", in: null, place: null, t: 0, ...o }) as Thing;
  const ship = (id: string, o: Partial<Thing> = {}) => thing(id, { kind: "ship", name: id, place: "Example Station", ...o });
  it("offers where it was bought, on you, and the last two ships there", () => {
    const ships = [ship("Old", { t: 1 }), ship("Hauler", { t: 3 }), ship("Rover", { t: 2 }), ship("Far", { place: "Elsewhere", t: 9 })];
    const spots = likely(thing("x", { place: "example station" }), "Example Station", ships);
    expect(spots.map((x) => [x.label, x.on])).toEqual([["Example Station", true], ["On me", false], ["In Hauler", false], ["In Rover", false]]);
    expect(likely(thing("x", { in: "Far" }), "Example Station", ships).map((x) => [x.label, x.on])).toEqual([["Example Station", false], ["On me", false], ["In Far", true], ["In Hauler", false]]);
  });
  it("never offers to have left loot where it was found", () => {
    expect(likely({ id: "t", kind: "item", place: "On me", in: null } as unknown as Thing, "Example Station", [], "looted").map((x) => x.label)).toEqual(["On me"]);
  });
  it("never has a ship on you", () => {
    expect(likely(ship("Rover"), "Example Station", [ship("Hauler")]).map((x) => x.label)).toEqual(["Example Station"]);
    expect(likely(thing("x"), null, []).map((x) => x.label)).toEqual(["On me"]);
  });
});
