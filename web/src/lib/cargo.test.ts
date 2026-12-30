import { afterEach, describe, expect, it } from "vitest";
import { showDefault, showWords } from "./lang/lang.svelte";
import { aboard, amount, byWhat, called, emptyPods, findShips, firstFew, holds, inside, isFitted, numbered, title, goneSaid, kindSaid, nearSaid, pick, placed, placeKey, ringOf, runs, samePlace, scuIn, sortName, SORTS, thingKinds, tileWord, wheres, whereSaid, type CargoState, type Thing } from "./cargo";

const thing = (id: string, o: Partial<Thing> = {}): Thing => ({
  id, what: id, name: null, kind: "item", n: 1, unit: "count", quality: null, in: null, how: null, place: null,
  state: "stored", ready: null, source: "entered", t: 0, counted: 0, also: { tools: [], claims: [] }, free: true, removable: false, ...o,
});
const spot = (label: string, body: string | null, system: string | null) => ({ label, body, system, landing: null });
const s: CargoState = {
  models: 0, undo: null,
  things: [
    thing("ship", { what: "MISC Prospector", name: "Digger", kind: "ship", place: "Area18", also: { tools: ["mining"], claims: [] } }),
    thing("bag", { name: "Pod 1", kind: "bag", in: "ship", also: { tools: ["mining"], claims: [] } }),
    thing("gold", { what: "Gold", kind: "ore", unit: "SCU", quality: 640, n: 1.1, in: "bag" }),
    thing("gold2", { what: "Gold", kind: "ore", unit: "SCU", quality: 640, n: 2.2, in: "ship" }),
    thing("pens", { what: "MedPen", n: 4, place: "area18 " }),
    thing("pens2", { what: "medpen", n: 2, place: "Ruin Station", counted: 2 }),
    thing("loose", { what: "Odd thing" }),
  ],
  gone: [], gone_older: 0, gone_past: 0, days: 30,
  places: [spot("Area18", "ArcCorp", "Stanton"), spot("Ruin Station", null, "Pyro")],
};
const by = new Map(s.things.map((t) => [t.id, t]));

describe("where things are", () => {
  it("is the ship they're in, at any depth, or the place, nearest first", () => {
    const w = wheres(s, "Area18|ArcCorp|Stanton");
    expect(w.map((x) => [x.name, x.ring, x.things.map((t) => t.id)])).toEqual([
      ["Digger", 0, ["bag", "gold", "gold2"]],
      ["Area18", 0, ["ship", "pens"]],
      ["Ruin Station", 3, ["pens2"]],
      ["No location", null, ["loose"]],
    ]);
    expect(scuIn(w[0].things)).toBe(3.3);
    expect(whereSaid(by.get("gold")!, by)).toBe("Pod 1, in Digger");
  });
  it("isn't guessed when nobody said it", () => {
    expect(ringOf("Area18", s.places, "||")).toBeNull();
    expect(ringOf("Typed by hand", s.places, "Area18|ArcCorp|Stanton")).toBeNull();
    expect(ringOf("Ruin Station", s.places, "Lorville|Hurston|Stanton")).toBe(3);
    expect(ringOf("Area18", s.places, "|ArcCorp|Stanton")).toBe(1);
  });
  it("is with you when it's on you, wherever that is", () => {
    expect(ringOf("On me", s.places, "Lorville|Hurston|Stanton")).toBe(0);
    expect(ringOf("area-18", s.places, "Area18|ArcCorp|Stanton")).toBe(0);
    const ends = [spot("Far Gateway (Nyx)", null, "Nyx"), spot("Far Gateway (Pyro)", null, "Pyro")];
    expect(ends.map((e) => ringOf(e.label, ends, "Far Gateway||Nyx"))).toEqual([0, 3]);
    expect(ringOf("on me", s.places, "||")).toBe(0);
    const w = wheres({ ...s, things: [...s.things, thing("mine", { place: "On me" })] }, "||");
    expect(w.filter((x) => x.kind === "place").map((x) => x.name)).toEqual(["On me", "Area18", "Ruin Station"]);
  });
  it("shows a ship with no place as a row of what has none", () => {
    const w = wheres({ ...s, things: [thing("x", { kind: "ship", name: "Empty" })] }, "||");
    expect(w.map((x) => [x.kind, x.things.map((t) => t.id)])).toEqual([["ship", []], ["unsaid", ["x"]]]);
  });
  it("ends with a loop, which can't be", () => {
    expect(wheres({ ...s, things: [thing("a", { in: "b" }), thing("b", { in: "a" })] }, "||")).toHaveLength(1);
  });
});

describe("a commodity", () => {
  const lots = [thing("a", { kind: "commodity", what: "Example Scrap", unit: "SCU", n: 2.5, in: "ship" }), thing("b", { kind: "commodity", what: "Example Scrap", unit: "SCU", n: 1, place: "Area18" })];
  it("is material by the SCU, one row however many lots", () => {
    const [row] = byWhat(lots);
    expect([row.n, row.parts.length, kindSaid(row.first), amount(row.first, row.n)]).toEqual([3.5, 2, "Commodity", "3.50 SCU"]);
    expect(pick(lots, "", "material", lots)).toHaveLength(2);
    expect(runs(lots[0])).toBeNull();
  });
  it("is asked about when its ship moves, and told by the SCU", () => {
    const ship = s.things[0];
    expect(aboard(ship, [ship, ...lots]).map((t) => t.id)).toEqual(["a"]);
    expect(holds([lots[0]])).toBe("2.50 SCU");
  });
});

describe("by what", () => {
  it("adds up one item, one quality of material or one kind of bag, and never ships", () => {
    const w = byWhat(s.things);
    expect(w.find((x) => x.first.what === "MedPen")).toMatchObject({ n: 6, parts: [{ id: "pens" }, { id: "pens2" }] });
    expect(w.find((x) => x.first.what === "Gold")?.n).toBe(3.3);
    const two = (kind: string) => byWhat([thing("a", { kind, what: "MOLE bag", name: "Pod 1" }), thing("b", { kind, what: "MOLE bag", name: "Pod 2" })]);
    expect(two("bag").map((x) => [called(x), x.n])).toEqual([["MOLE bag", 2]]);
    expect(two("ship").map(called)).toEqual(["Pod 1", "Pod 2"]);
    expect(w.map((x) => x.first.kind)).toEqual(["ship", "item", "item", "ore", "bag"]);
    expect(byWhat([thing("a", { what: "Gold", unit: "SCU", quality: 1 }), thing("b", { what: "Gold", unit: "SCU", quality: 2 })])).toHaveLength(2);
  });
});

it("finds by name, by what it's in and by place, and by kind", () => {
  const ids = (q: string, sort = "") => pick(s.things, q, sort, s.things).map((t) => t.id);
  expect(ids("medpen")).toEqual(["pens", "pens2"]);
  expect(ids("gold digger")).toEqual(["gold", "gold2"]);
  expect(ids("area18", "material")).toEqual(["gold", "gold2"]);
  expect(ids("", "ship")).toEqual(["ship"]);
});

it("has ore beside its metal, by the Market's names, and finds both by group and label", () => {
  const of = (id: string, kind: string, more: Partial<Thing> = {}) => thing(id, { kind, what: "Shinium", unit: "SCU", ...more });
  const ore = of("o", "ore", { called: "Shinium (Raw)", group: "Metals" });
  const things = [of("z", "commodity", { what: "Aloe", called: "Aloe", group: null }), ore, of("r", "refined", { called: "Shinium", group: "Metals" }), of("i", "inert", { what: "Inert material" })];
  expect(byWhat(things).map(called)).toEqual(["Aloe", "Shinium", "Shinium (Raw)", "Inert material"]);
  expect(things.map(kindSaid)).toEqual(["Commodity", "Metals · Ore", "Metals · Refined", "Inert"]);
  const found = (q: string) => pick(things, q, "material", things).map((x) => x.id);
  expect([found("metals"), found("shinium ore"), found("refined"), found("(raw)")]).toEqual([["o", "r"], ["o"], ["r"], ["o"]]);
  // From an agent that doesn't say so yet, ore still isn't called like its metal.
  expect(title(of("p", "ore"))).toBe("Shinium (Ore)");
  expect(title(of("u", "ore", { what: "Unknown ore (read Jheph)", unknown: true, read: "Jheph" }))).toBe("Unknown ore (read Jheph)");
});

it("leads to the tool that runs a thing, and to none for the rest", () => {
  expect(s.things.map(runs)).toEqual(["mining", "mining", "mining", "mining", null, null, null]);
  expect(runs(thing("s", { kind: "ship", also: { tools: ["shopping"], claims: [] } }))).toBeNull();
  expect(runs(thing("r", { kind: "refined" }))).toBe("refinery");
  expect(runs(thing("o", { kind: "ore", place: "Area18" })), "Quarry has what's in a ship").toBeNull();
  const gem = thing("g", { kind: "item", what: "Glimmerite", piece: true, quality: 640, n: 3 });
  expect([kindSaid(gem), pick([gem], "", "material", [gem]).length, pick([gem], "", "item", [gem]).length]).toEqual(["Commodity · Hand-mined", 1, 0]);
  expect(byWhat([gem, { ...gem, id: "h" }, { ...gem, id: "i", quality: 700 }]).map((x) => [x.first.quality, x.n])).toEqual([[700, 3], [640, 6]]);
  expect([amount({ unit: "SCU" }, 0.004), amount({ unit: "SCU" }, 1.5), amount({ unit: "count" }, 1200)]).toEqual(["0.004 SCU", "1.50 SCU", "1,200"]);
});

describe("what's in a ship that moves or goes", () => {
  it("is asked about when it's yours to say, one level down", () => {
    const all = [thing("hull", { kind: "ship" }), thing("bars", { kind: "refined", unit: "SCU", in: "hull" }), thing("raw", { kind: "ore", unit: "SCU", in: "hull" }), thing("rack", { kind: "bag", in: "hull", how: "attached" }), thing("pod", { kind: "bag", in: "hull", how: "stowed" }), thing("pen", { in: "hull" }), thing("rover", { kind: "ship", in: "hull" }), thing("deep", { in: "rover" }), thing("gold", { kind: "ore", in: "hull", free: false }), thing("gun", { in: "hull", how: "fitted" })];
    expect(aboard(all[0], all).map((t) => t.id)).toEqual(["bars", "pod", "pen", "rover"]); // no station takes raw ore
  });
  it("has empty pods in one place as so many of a thing, and one with ore on its own", () => {
    const pod = (id: string, o: Partial<Thing> = {}) => thing(id, { kind: "bag", in: "hull", ...o });
    const three = [pod("a"), pod("b"), pod("c")];
    const ore = thing("ore", { kind: "ore", unit: "SCU", in: "a" });
    expect(emptyPods(three, three)).toMatchObject({ id: "a", n: 3 });
    expect(emptyPods(three, [...three, ore])).toMatchObject({ id: "b", n: 2 });
    expect(emptyPods([...three, pod("d", { in: null, place: "Area18" })], three)).toBeNull();
    expect(emptyPods([pod("a")], three)).toBeNull();
  });
  it("isn't asked about when it's fitted to the ship", () => {
    expect([isFitted(thing("gun", { how: "fitted" })), isFitted(thing("pen", { how: "stowed" }))]).toEqual([true, false]);
  });
  it("is all of it when the ship goes, at any depth", () => {
    const scu = { unit: "SCU", free: false };
    const all = [thing("hull", { kind: "ship" }), thing("bag", { kind: "bag", in: "hull", free: false }), thing("ore", { kind: "ore", in: "bag", n: 6, ...scu }), thing("pen", { in: "hull", name: null, what: "Medpen" }), thing("away")];
    const load = inside(all[0], all);
    expect(load.map((t) => t.id)).toEqual(["bag", "ore", "pen"]);
    expect(holds(load)).toBe("1 pod, Medpen and 6.00 SCU");
    expect(holds([])).toBe("");
  });
});

it("finds a ship by any words of its name, one that starts with them first", () => {
  const all = ["Test Barge", "Test Skite", "Yard Kite Mk II", "Yard Kite"].map((name) => ({ cls: name, name, have: 0 }));
  const names = (q: string) => findShips(all, q).map((m) => m.name);
  expect(names("kite")).toEqual(["Yard Kite Mk II", "Yard Kite", "Test Skite"]);
  expect(names(" MK kite")).toEqual(["Yard Kite Mk II"]);
  expect(names("")).toHaveLength(4);
  expect(names("nothing")).toEqual([]);
});

describe("the words for what a thing is", () => {
  it("are there for every kind, and one this page doesn't know is said by its id", () => {
    const said = (kind: string, state = "stored") => kindSaid(thing("x", { kind, state }));
    expect(["ore", "refined", "inert", "item", "ship", "bag", "crate", "job"].map((k) => said(k))).toEqual(["Commodity · Ore", "Commodity · Refined", "Inert", "Item", "Ship", "Pod", "Crate", "Job"]);
    expect([said("job", "refining"), said("widget")]).toEqual(["Being refined", "widget"]);
    expect(["item", "bag", "crate", "job", "widget"].map((kind) => tileWord(thing("x", { kind })))).toEqual(["ITEM", "POD", "CRATE", "JOB", "WIDGET"]);
  });
  it("are there for every way it left, every ring and every filter", () => {
    expect(["used", "sold", "handed in", "lost", "eaten"].map(goneSaid)).toEqual(["Used", "Sold", "Handed in", "Lost", "Eaten"]);
    expect([0, 1, 2, 3, null, 9].map(nearSaid)).toEqual(["Where you are", "Around the same planet", "In this system", "Elsewhere", "", ""]);
    expect(SORTS.map((x) => sortName(x.id))).toEqual(["All kinds", "Items", "Ships", "Commodities", "Pods and crates", "Blueprints", "Reputation"]);
  });
  it("says where something is from the inside out, however deep", () => {
    const all = [thing("hull", { kind: "ship", name: "Carrier" }), thing("rover", { kind: "ship", name: "Rover", in: "hull" }), thing("box", { kind: "crate", name: "Box", in: "rover" }), thing("pen", { in: "box" })];
    expect(whereSaid(all[3], new Map(all.map((x) => [x.id, x])))).toBe("Box, in Rover, in Carrier");
  });
});

describe("the app's own names for things, by what the agent says they are (decision 375.1)", () => {
  afterEach(showDefault);
  const job = thing("j", { what: "Refinery job", name: "Refinery job", kind: "job", state: "refining" });
  const inert = thing("i", { what: "Inert material", kind: "inert", unit: "SCU" });
  const odd = thing("o", { what: "Unknown ore (read Jheph)", kind: "ore", unit: "SCU", unknown: true, read: "Jheph" });
  const older = thing("o2", { what: "Unknown ore (read Jheph)", kind: "ore", unit: "SCU" });
  const bag = thing("b3", { what: "MOLE bag", name: "Bag 3", kind: "bag" });
  const french = () =>
    showWords("fr", [{ "ledger.name.job": "Tâche de raffinage", "tools.inert": "Matière inerte", "tools.ore.unknown_read": "Minerai inconnu (lu {read})", "quarry.bag.one": "Sac {n}" }]);

  it("reads in English as the records have them", () => {
    expect([job, inert, odd, older, bag].map(title)).toEqual(["Refinery job", "Inert material", "Unknown ore (read Jheph)", "Unknown ore (read Jheph)", "Bag 3"]);
  });
  it("is said in the page's language, and what an older agent sent stays as it came", () => {
    french();
    expect([job, inert, odd].map(title)).toEqual(["Tâche de raffinage", "Matière inerte", "Minerai inconnu (lu Jheph)"]);
    expect(title(older)).toBe("Unknown ore (read Jheph)");
    expect(title(thing("j2", { what: "Refinery job", name: "Gold for Rook", kind: "job" }))).toBe("Gold for Rook");
    expect(called({ key: "k", first: inert, n: 2, parts: [inert, inert] })).toBe("Matière inerte");
  });
  it("numbers Quarry's bags from Quarry's own part, and leaves the names alone without it", () => {
    const state: CargoState = { ...s, things: [bag, job], gone: [thing("b9", { name: "Bag 9", kind: "bag", state: "lost" })] };
    french();
    expect(numbered(state, undefined).things.map(title)).toEqual(["Bag 3", "Tâche de raffinage"]);
    const with3 = numbered(state, { bags: [{ id: "b3", n: 3 }, { id: "b9", n: 9 }] });
    expect([...with3.things, ...with3.gone].map(title)).toEqual(["Sac 3", "Tâche de raffinage", "Sac 9"]);
    // A name of its own stays, numbered or not.
    expect(title({ ...bag, name: "Spare", bag: 3 })).toBe("Spare");
  });
  it("says what you carry in the page's words, and keeps the records' name for it", () => {
    showWords("fr", [{ "ledger.me": "Sur moi" }]);
    const mine = thing("mine", { place: "On me" });
    const w = wheres({ ...s, things: [mine] }, "||");
    expect(w.map((x) => [x.name, x.place])).toEqual([["Sur moi", "On me"]]);
    expect(whereSaid(mine, new Map([[mine.id, mine]]))).toBe("Sur moi");
  });
});

describe("the filter's kinds", () => {
  it("say how many rows each gives, an empty one too", () => {
    expect(thingKinds(s.things).map((x) => [x.label, x.n])).toEqual([["Items", 2], ["Ships", 1], ["Commodities", 1], ["Pods and crates", 1]]);
    expect(thingKinds([]).every((x) => x.n === 0 && !x.off)).toBe(true);
  });
  it("know what can be somewhere", () => {
    expect(SORTS.filter((x) => !placed(x.id)).map((x) => x.id)).toEqual(["blueprints", "reputation"]);
    expect(pick(s.things, "", "blueprints", s.things), "none of them is a thing").toEqual([]);
  });
  it("keep the picked place in view when there are many", () => {
    const rows = ["a", "b", "c", "d"].map((key) => ({ key }));
    expect(firstFew(rows, 2, "").map((x) => x.key)).toEqual(["a", "b"]);
    expect(firstFew(rows, 2, "d").map((x) => x.key)).toEqual(["a", "b", "d"]);
  });
});

describe("one place, however it's spelled", () => {
  it("doesn't mind case, spaces and hyphens, and nothing else", () => {
    expect(placeKey("Big-Town ")).toBe(placeKey("big town"));
    expect(samePlace("Big Town", "BIGTOWN")).toBe(true);
    expect(samePlace("Big Town", "Big Town Station")).toBe(false);
    expect(samePlace("Пост Один", "Пост Два")).toBe(false);
    expect(samePlace("-", "")).toBe(false);
    expect(samePlace(null, undefined)).toBe(true);
  });
  it("knows a gateway with its system left out, as the game says it", () => {
    expect(samePlace("Far Gateway (Nyx)", "far gateway")).toBe(true);
    expect(samePlace("Far Gateway (Nyx)", "Far Gateway (Pyro)")).toBe(false);
    expect(samePlace("Bay (Nyx)", "Bay")).toBe(false);
  });
});
