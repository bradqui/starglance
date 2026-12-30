import { afterEach, describe, expect, it, vi } from "vitest";
import { showDefault, showWords } from "./lang/lang.svelte";
import { aboardSaid, addUp, andList, assignSlots, auec, bagNames, bagRows, bagsFor, bandOf, freePods, inertShare, loadSlots, marks, misfit, podKind, podShort, oreColour, sameBag, ownedTwin, parseQuality, rateOf, roomOf, saveSlots, scu, segments, shipChanges, spelled, thingsSaid, type MBag } from "./mining";
import { alsoSaid } from "./tools.svelte";

const bag = (n: number, fill: number, extra: Partial<MBag> = {}): MBag => ({
  id: `b${n}`,
  name: `Bag ${n}`,
  n,
  type: "mole",
  type_name: "MOLE bag",
  capacity: 12,
  in: "s1",
  how: "attached",
  place: null,
  last_known: null,
  fill,
  lines: fill ? [{ what: "Quantainium", kind: "ore", quality: 720, amount: fill, basis: "assumed" }] : [],
  mates: [],
  entered: null,
  ...extra,
});

describe("an ore's name, however it's typed", () => {
  it("is the game's when it's one of its ores", () => {
    expect(spelled(" gold", ["Tin", "Gold"])).toBe("Gold");
    expect(spelled(" Newstone ", ["Tin", "Gold"])).toBe("Newstone");
  });
  it("finds its rate", () => {
    expect(rateOf({ Gold: 100, newstone: 0 }, "Gold")).toBe(100);
    expect(rateOf({ Gold: 100, newstone: 0 }, "Newstone")).toBe(0);
    expect(rateOf({ Gold: 100 }, "Tin")).toBeUndefined();
  });
});

describe("bagRows", () => {
  it("shows bags sharing an assumed split as one row, empties folded by type", () => {
    const mates = (n: number) => [1, 2, 3].filter((x) => x !== n).map((x) => `b${x}`);
    const rows = bagRows([
      bag(1, 3, { mates: mates(1) }),
      bag(2, 3, { mates: mates(2) }),
      bag(3, 3, { mates: mates(3) }),
      bag(4, 0, { how: "stowed" }),
      bag(5, 0, { how: "stowed" }),
    ]);
    expect(rows.map((r) => r.kind)).toEqual(["group", "empty"]);
    expect(rows[0].kind === "group" && bagNames(rows[0].bags)).toBe("Pods 1–3");
  });
  it("puts a bag entered exactly on its own", () => {
    const rows = bagRows([bag(1, 3, { mates: ["b2"], entered: 1 }), bag(2, 3, { mates: ["b1"] })]);
    expect(rows.map((r) => r.kind)).toEqual(["one", "one"]);
  });
});

it("has an ore the app once spelled its own way as the one it is, with its color", () => {
  expect(spelled(" quantanium", ["Gold", "Quantainium"])).toBe("Quantainium");
  expect(rateOf({ Quantainium: 100 }, "Quantanium")).toBe(100);
  const kept = { v: "" };
  vi.stubGlobal("localStorage", { getItem: () => kept.v, setItem: (_: string, v: string) => (kept.v = v) });
  saveSlots({ Quantanium: 3, Gold: 1 });
  expect(loadSlots()).toEqual({ Quantainium: 3, Gold: 1 });
  saveSlots({ Quantanium: 3, Quantainium: 5 });
  expect(loadSlots()).toEqual({ Quantainium: 5 });
  vi.unstubAllGlobals();
});

it("has the empty pods of a kind that are on no ship", () => {
  const all = [bag(1, 0, { in: null }), bag(2, 3, { in: null }), bag(3, 0, { in: "s" }), bag(4, 0, { in: null, type: "other" })];
  expect(freePods(all, { id: all[0].type }).map((b) => b.id)).toEqual(["b1"]);
  expect(freePods(all, undefined)).toEqual([]);
});

describe("numbers", () => {
  it("adds lines up by what and quality", () => {
    const l = (what: string, q: number | null, amount: number) => ({ what, kind: "ore", quality: q, amount });
    const sum = addUp([[l("Gold", 553, 1), l("Gold", 720, 2)], [l("Gold", 553, 0.5)]]);
    expect(sum.map((x) => [x.quality, x.amount])).toEqual([[553, 1.5], [720, 2]]);
  });
  it("shows a quality in its band, and reads a typed one", () => {
    const bands = [
      { id: "lt500", label: "<500", from: 0 },
      { id: "500", label: "500–699", from: 500 },
      { id: "700", label: "700–899", from: 700 },
      { id: "900", label: "900+", from: 900 },
    ];
    expect([382, 500, 597, 899, 1000, null].map((q) => bandOf(q, bands))).toEqual(["lt500", "500", "500", "700", "900", "na"]);
    expect(["382", " 0 ", "", "1000", "1001", "5.5", "high"].map(parseQuality)).toEqual([382, 0, null, 1000, NaN, NaN, NaN]);
  });
  it("formats", () => {
    expect([scu(0), scu(0.001), scu(0.5), scu(4.567), scu(23.45)]).toEqual(["0", "0.001", "0.5", "4.57", "23.4"]);
    expect([auec(940), auec(160_400), auec(1_240_000)]).toEqual(["940", "160k", "1.24M"]);
    expect(bagNames([bag(3, 0), bag(5, 0), bag(8, 0)])).toBe("Pods 3, 5 and 8");
  });
});

describe("ore colours (decision 289.1)", () => {
  it("keep each ore's slot, give new ones free slots, and fold past eight into other", () => {
    let s = assignSlots(["Quantainium", "Laranite"], {});
    expect(s).toEqual({ Laranite: 1, Quantainium: 2 });
    s = assignSlots(["Quantainium", "Laranite", "Agricium"], s);
    expect([s.Laranite, s.Quantainium, s.Agricium]).toEqual([1, 2, 3]); // a new ore never repaints the others
    s = assignSlots(["Agricium", "Bexalite"], s);
    expect(s.Agricium).toBe(3);
    expect(s.Bexalite).toBe(4); // a slot no ore has had, before one that's free again
    const nine = ["A", "B", "C", "D", "E", "F", "G", "H", "I"];
    const n = assignSlots(nine, {});
    expect(Object.keys(n)).toHaveLength(8);
    expect(oreColour({ what: "I", kind: "ore" }, n)).toBe("var(--ore-other)");
    expect(oreColour({ what: "Inert material", kind: "inert" }, n)).toBe("var(--text-3)");
  });
  it("split a bar by what's in it", () => {
    const lines = [
      { what: "Gold", kind: "ore", quality: 553, amount: 3 },
      { what: "Inert material", kind: "inert", quality: null, amount: 3 },
    ];
    const seg = segments(lines, 12, { Gold: 1 });
    expect(seg.map((x) => [x.pct, x.colour])).toEqual([[25, "var(--ore-1)"], [25, "var(--text-3)"]]);
    expect(inertShare(lines)).toBe(50);
  });
});

describe("changing a ship (decision 347.1)", () => {
  const was = { name: "Prospector", role: "mining" as const, rack: 4, bag_type: "mole" };
  const same = { ...was, bag_type: "mole" };
  it("sends only what was changed", () => {
    expect(shipChanges(was, same)).toEqual({});
    expect(shipChanges(was, { ...same, name: " Prospector " })).toEqual({});
    expect(shipChanges(was, { ...same, name: "Digger", rack: 5, bag_type: "" })).toEqual({ name: "Digger", rack: 5, bag_type: "" });
  });
  it("leaves a carrier's slots alone, and slots that aren't set", () => {
    expect(shipChanges(was, { ...same, role: "carrier", rack: 9, bag_type: "" })).toEqual({ role: "carrier" });
    expect(shipChanges({ ...was, rack: null }, { ...same, name: "Digger", rack: null })).toEqual({ name: "Digger" });
    expect(shipChanges({ ...was, role: "carrier", rack: 0, bag_type: null }, { ...same, bag_type: "", rack: 4 })).toEqual({ role: "mining", rack: 4 });
  });
});

describe("a ship you own already", () => {
  const owned = [{ id: "p", name: "Digger", type: "MISC Prospector", place: "Area18" }];
  it("is found when it's typed as another one", () => {
    expect([" misc prospector ", "digger", "Prospector", ""].map((t) => ownedTwin(owned, t)?.id)).toEqual(["p", "p", undefined, undefined]);
  });
  it("says what else uses it, in the tools' names", () => {
    expect(alsoSaid({ tools: [], claims: [] })).toBe("");
    expect(alsoSaid(undefined)).toBe("");
    expect(alsoSaid({ tools: ["shopping"], claims: ["need"] })).toBe("Requisitions uses it too.");
    expect(alsoSaid({ tools: ["refinery"], claims: ["need"] })).toBe("Refinery and Requisitions use it too.");
    expect(alsoSaid({ tools: ["newer"], claims: [] })).toBe("Something else here uses it too.");
  });
  it("says what's aboard", () => {
    expect([undefined, [], [{ name: "Example Shield", amount: 1 }], [{ name: "Medpen", amount: 2 }, { name: "Crate", amount: 1 }]].map(thingsSaid)).toEqual(["", "", "Example Shield", "3 items"]);
    expect([[], ["a"], ["a", "b"], ["a", "b", "c"]].map(andList)).toEqual(["", "a", "a and b", "a, b and c"]);
  });
});

describe("what the game's files say of a ship", () => {
  const room = { slots: 2, bags: ["big", "bigger"] };
  const m = {
    bag_types: [
      { id: "t1", name: "MOLE bag", capacity: 12, cls: "mole" },
      { id: "t2", name: "Mine", capacity: 9, cls: null },
      { id: "t3", name: "Bigger Pod", capacity: 20, cls: "bigger" },
    ],
    bag_presets: [{ id: "game:big", name: "Big Pod", capacity: 16, cls: "big" }],
    mining_ships: [
      { name: "Test Digger", room },
      { name: "Test Digger XL", room: { slots: 4, bags: ["big"] } },
      { name: "Other Twin", room },
      { name: "Test Twin", room },
    ],
  };
  it("finds a typed ship with or without its maker, never a guess", () => {
    expect(["Test Digger", " digger ", "Digger XL"].map((t) => roomOf(m, t)?.slots)).toEqual([2, 2, 4]);
    expect(["Dig", "", "Twin", "Freighter"].map((t) => roomOf(m, t))).toEqual([null, null, null, null]);
    expect(roomOf({}, "Test Digger")).toBeNull();
  });
  it("offers the bags that go on it, the one it comes with first", () => {
    expect(bagsFor(m, room).map((k) => k.id)).toEqual(["game:big", "t3", "t2"]);
    expect(bagsFor(m, room, "t1").map((k) => k.id)).toEqual(["game:big", "t3", "t2", "t1"]);
    expect(bagsFor(m, null).map((k) => k.id)).toEqual(["t1", "t2", "t3", "game:big"]);
    expect(bagsFor({ ...m, bag_presets: [{ name: "Prospector bag", capacity: 8 }] }, null)).toHaveLength(3);
  });
  it("says when a bag doesn't go on it, and nothing when nobody knows", () => {
    expect(misfit(m.bag_types[0], room, "Digger")).toBe("The game doesn't let a MOLE bag go on Digger.");
    expect(misfit(m.bag_types[0], { slots: 0, bags: [] }, "Hauler")).toBe("Hauler has no room for pods on a rack.");
    expect([misfit(m.bag_types[1], room, "x"), misfit(m.bag_types[2], room, "x"), misfit(m.bag_types[0], null, "x"), misfit(undefined, room, "x")]).toEqual(["", "", "", ""]);
  });
});

describe("what the agent says beside a name (decision 375.1)", () => {
  afterEach(showDefault);
  const odd = { what: "Unknown ore (read Jheph)", kind: "ore", quality: 510, amount: 2, unknown: true, read: "Jheph" };
  it("stays with a line that's added up or made from another", () => {
    const [sum] = addUp([[odd], [{ ...odd, amount: 1 }]]);
    expect(sum).toMatchObject({ amount: 3, unknown: true, read: "Jheph" });
    expect(marks(odd)).toEqual({ unknown: true, read: "Jheph" });
    // Any other line, and every line of an older agent, is as it always was.
    expect(marks({ what: "Gold" })).toEqual({});
    expect(addUp([[{ what: "Gold", kind: "ore", quality: 640, amount: 1 }]])[0]).toEqual({ what: "Gold", kind: "ore", quality: 640, amount: 1, basis: undefined });
  });
  it("names a bar's parts in the page's words, and in English as before", () => {
    const lines = [odd, { what: "Inert material", kind: "inert", quality: null, amount: 1 }];
    expect(segments(lines, 12, {}).map((x) => x.label)).toEqual(["Unknown ore (read Jheph) 510 2.00", "Inert material 1.00"]);
    showWords("fr", [{ "tools.inert": "Matière inerte", "tools.ore.unknown_read": "Minerai inconnu (lu {read})" }]);
    expect(segments(lines, 12, {}).map((x) => x.label)).toEqual(["Minerai inconnu (lu Jheph) 510 2,00", "Matière inerte 1,00"]);
  });
  it("knows a ready-made bag from one of yours by the game's class, and by name from an older agent", () => {
    const yours = { name: "Sac MOLE", cls: "cargo_shipmining_pod_mole" };
    expect(sameBag(yours, { name: "MOLE bag", cls: "cargo_shipmining_pod_mole" })).toBe(true);
    expect(sameBag(yours, { name: "MOLE bag", cls: "cargo_shipmining_pod_prospector" })).toBe(false);
    expect(sameBag({ name: "MOLE bag" }, { name: "MOLE bag" })).toBe(true);
    expect(sameBag({ name: "MOLE bag", cls: null }, { name: "Prospector bag" })).toBe(false);
  });
});

describe("what's aboard a ship, from the agent's figures (decision 375.1)", () => {
  afterEach(showDefault);
  const told = { bags: 4, things: [{ name: "Medpen", amount: 1 }], scu: 6 };
  it("reads in English exactly as the agent's own phrase", () => {
    expect(aboardSaid("4 pods, Medpen and 6.00 SCU", told)).toBe("4 pods, Medpen and 6.00 SCU");
    expect(aboardSaid("1 pod and 3 items", { bags: 1, things: [{ name: "Medpen", amount: 2 }, { name: "Cola", amount: 1 }], scu: 0 })).toBe("1 pod and 3 items");
    expect(aboardSaid("12.50 SCU", { bags: 0, things: [], scu: 12.5 })).toBe("12.50 SCU");
    expect(aboardSaid("", { bags: 0, things: [], scu: 0 })).toBe("");
  });
  it("is said in the page's language, and what an older agent sent stays as it came", () => {
    showWords("fr", [{ "ledger.holds.bags": "{n, plural, one {# nacelle} other {# nacelles}}", "ledger.holds.scu": "{amount}\u00a0SCU", "quarry.list.and": "{rest} et {last}" }]);
    expect(aboardSaid("4 pods, Medpen and 6.00 SCU", told)).toBe("4 nacelles, Medpen et 6,00\u00a0SCU");
    expect(aboardSaid("4 bags, Medpen and 6.00 SCU", undefined)).toBe("4 bags, Medpen and 6.00 SCU");
    expect(aboardSaid(undefined, undefined)).toBe("");
  });
});

it("names a kind of pod with its size once, and shortly", () => {
  expect([podKind({ name: "Kite Ore Pod", capacity: 16 }), podKind({ name: "Ore pod, 12 SCU", capacity: 12 })]).toEqual(["Kite Ore Pod · 16 SCU", "Ore pod, 12 SCU"]);
  // A name the app made up comes with its code, and is said in the page's language.
  const plain = { name: "Ore pod, 12 SCU", capacity: 12, name_told: [{ code: "mining.pod_plain", values: { size: 12 } }] };
  expect(podKind(plain)).toBe("Ore pod, 12 SCU");
  showWords("fr", [{ "error.mining.pod_plain": "Nacelle de minerai, {size}\u00a0SCU" }]);
  expect(podKind(plain)).toBe("Nacelle de minerai, 12\u00a0SCU");
  showDefault();
  expect(["Kite Ore Pod", "Kite pod", "My bag", "Ore pod, 12 SCU", "Mine"].map(podShort)).toEqual([" · Kite", " · Kite", " · My", "", " · Mine"]);
});
