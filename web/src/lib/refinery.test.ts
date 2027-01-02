import { afterEach, describe, expect, it } from "vitest";
import { showDefault, showWords } from "./lang/lang.svelte";
import type { MLine } from "./mining";
import type { Materials } from "./tools.svelte";
import { byPlace, cscu, expected, left, lineName, materialSlots, matrix, namedIn, names, parseCscu, parseTime, startable, withLines, withSetup, type NewJobForm, type RefineryState, type RJob, type RLine, type RShip, type RStock, type SetupRead } from "./refinery";

const H = 3600000;
const line = (what: string, amount: number, exp: number | null, quality: number | null = 600): RLine => ({ id: what, what, quality, amount, expected: exp, got: null });
const job = (id: string, place: string, ready_at: number, lines: RLine[] = [line("Gold", 10, 4.5)]): RJob => ({
  id, place, ship: "Prospector", process: "XCR Reaction", cost: null, started: 0, ready_at, collected: null, early: false, to: null, lines, runs: [],
});
const stock = (what: string, amount: number, place: string | null, ship: string | null = null, quality: number | null = 600): RStock => ({
  id: what + place, what, quality, amount, ship, ship_name: ship && "Liberator", place, since: 0, runs: [],
});
const state = (jobs: RJob[], st: RStock[] = [], here: string | null = null): RefineryState => ({ processes: [], places: [], here, ships: [], jobs, done: [], stock: st, sales: [], result: null });
const BANDS = [{ id: "lt500", label: "<500", from: 0 }, { id: "500", label: "500–699", from: 500 }] as Materials["bands"];

describe("what's copied from the terminal", () => {
  it("reads its times", () => {
    expect(["9h 20m", "1d 4h", "45m", "9:20", "1h2m30s", "0:59:10", "2H"].map(parseTime)).toEqual([560, 1680, 45, 560, 63, 60, 120]);
    for (const bad of ["", "560", "soon", "9:75", "20m 9h"]) expect(parseTime(bad), bad).toBeNaN();
  });
  it("reads cSCU as SCU", () => {
    expect(["2151", "1,853", " 7 ", ""].map(parseCscu)).toEqual([21.51, 18.53, 0.07, null]);
    for (const bad of ["21.51", "-3", "x"]) expect(parseCscu(bad), bad).toBeNaN();
    expect(cscu(21.509)).toBe(2151);
  });
});

it("says how long is left", () => {
  expect([0, -5, 30000, 12 * 60000, 3.5 * H, 28 * H].map((t) => left(t, 0))).toEqual(["Ready", "Ready", "<1m", "12m", "3h 30m", "1d 4h"]);
});

it("puts where you are first, then what's ready, then what's next", () => {
  const r = state([job("a", "ARC-L1", 9 * H), job("b", "CRU-L1", 2 * H), job("c", "MIC-L1", H), job("d", "arc-l1 ", 3 * H), job("e", "HUR-L1", 5 * H)], [stock("Gold", 2, "HUR-L2"), stock("Tin", 1, null, "s1")], "hur-l1");
  const { places, ships } = byPlace(r, 2 * H - 1);
  expect(places.map((p) => p.name)).toEqual(["HUR-L1", "MIC-L1", "CRU-L1", "ARC-L1", "HUR-L2"]);
  expect(places[1].ready).toBe(1);
  expect(places[3].jobs.map((j) => j.id)).toEqual(["d", "a"]);
  expect(ships).toHaveLength(1);
});

it("has a card where you are, if you've refined there", () => {
  const r = { ...state([], [], "HUR-L1"), places: ["hur-l1"] };
  expect(byPlace(r, 0).places.map((p) => [p.name, p.here])).toEqual([["HUR-L1", true]]);
  expect(byPlace({ ...r, places: ["ARC-L1"] }, 0).places).toEqual([]);
});

it("gives a material Mining's colour, and never takes one of Mining's", () => {
  const aboard = (ores: string[]) => [{ id: "s", name: "Prospector", aboard: false, lines: ores.map((what) => ({ what, kind: "ore" }) as MLine) }];
  const r = { ...state([job("a", "X", 1, [line("Gold", 1, 1), line("Agricium", 1, 1)])]), ships: aboard(["Gold", "Tin"]) };
  const s = materialSlots(r, { Gold: 5 });
  expect(s.Gold).toBe(5);
  expect(new Set([s.Gold, s.Tin, s.Agricium]).size).toBe(3);
  expect(materialSlots({ ...r, ships: aboard(["A", "B", "C", "D", "E", "F", "G", "H"]) }, {}).Agricium).toBeUndefined();
});

it("adds up what's coming and what's back, and says when a yield isn't known", () => {
  const r = state([job("a", "X", 1, [line("Gold", 10, 4.5), line("Tin", 5, null)])], [stock("Gold", 2, "X", null, 400), stock("Gold", 1, "Y", null, null)]);
  expect(matrix(r, BANDS)).toEqual([
    { what: "Gold", cells: [2, 4.5, 1], unknown: [false, false, false], refining: 4.5, short: false, collected: 3 },
    { what: "Tin", cells: [0, 0, 0], unknown: [false, true, false], refining: 0, short: true, collected: 0 },
  ]);
  expect(expected(r.jobs[0].lines)).toEqual({ scu: 4.5, all: false });
});

describe("an ore that couldn't be named (decision 375.1)", () => {
  afterEach(showDefault);
  const odd = "Unknown ore (read Jheph)";
  const aboard = (lines: Partial<MLine>[]) => [{ id: "s", name: "Prospector", aboard: false, lines: lines.map((l) => ({ kind: "ore", quality: null, amount: 1, ...l }) as MLine) }];
  it("has no colour of its own, by the agent's mark or (an older agent) by its name", () => {
    const r = state([]);
    expect(materialSlots({ ...r, ships: aboard([{ what: "Gold" }, { what: odd, unknown: true, read: "Jheph" }]) }, {})).toEqual({ Gold: 1 });
    expect(materialSlots({ ...r, ships: aboard([{ what: "Gold" }, { what: odd }]) }, {})).toEqual({ Gold: 1 });
    // The agent's word is final: a line it doesn't mark is an ore like any other.
    expect(Object.keys(materialSlots({ ...r, ships: aboard([{ what: odd, unknown: false }]) }, {}))).toEqual([odd]);
  });
  it("is named in the page's words, and as it came from an older agent", () => {
    const marked = { ...line(odd, 1, null, 510), unknown: true, read: "Jheph" };
    const r = state([job("a", "X", 1, [marked, line("Gold", 1, 1)])]);
    expect([lineName(marked), names(r.jobs[0].lines)]).toEqual([`${odd} 510`, `${odd}, Gold`]);
    showWords("fr", [{ "tools.ore.unknown_read": "Minerai inconnu (lu {read})" }]);
    expect([lineName(marked), names(r.jobs[0].lines)]).toEqual(["Minerai inconnu (lu Jheph) 510", "Minerai inconnu (lu Jheph), Gold"]);
    expect(namedIn(r).get(odd)).toMatchObject({ unknown: true, read: "Jheph" });
    expect(lineName(line(odd, 1, null, 510))).toBe(`${odd} 510`);
  });
});

describe("what was read on the terminal, in a new job", () => {
  const ore = (what: string, quality: number | null, amount: number, kind = "ore"): MLine => ({ what, kind, quality, amount });
  const ship = { id: "s1", lines: [ore("Gold", 553, 2.163), ore("Gold", 892, 5), ore("Tin", 363, 2.63), ore("Inert material", null, 9, "inert")] };
  const typed: NewJobForm = { ship: "s2", place: "Typed", process: "Typed Process", time: "1h", cost: "5", lines: { "ore|Iron|1": { on: false } } };
  const read = (o: Partial<SetupRead>): SetupRead => ({ ship: "s1", place: "Example Point", process: "Dinyx Solventation", time: "2h 35m", cost: 363, lines: [], complete: true, notes: [], taken: 0, ...o });
  const gold = [{ what: "Gold", kind: "ore", quality: 553, on: true, amount: null, out: 105 }, { what: "Gold", kind: "ore", quality: 892, on: true, amount: 137, out: 67 }];
  it("fills in everything, and what isn't on the list doesn't go in", () => {
    const f = withSetup(typed, read({ lines: gold }), ship);
    expect({ ...f, lines: 0 }).toEqual({ ship: "s1", place: "Example Point", process: "Dinyx Solventation", time: "2h 35m", cost: "363", lines: 0 });
    expect(f.lines).toEqual({ "ore|Gold|553": { on: true, out: "105" }, "ore|Gold|892": { on: true, amount: "137", out: "67" }, "ore|Tin|363": { on: false } });
  });
  it("leaves alone what wasn't read", () => {
    const f = withSetup(typed, read({ place: null, process: null, time: null, cost: null, ship: null }), undefined);
    expect(f).toEqual(typed);
    const some = withSetup(typed, read({ lines: gold, complete: false }), ship);
    expect(some.lines["ore|Tin|363"], "the list goes on, and it may be there").toBeUndefined();
  });
  it("changes only the lines when it's read against a ship again", () => {
    const f = withLines({ ...typed, place: "Typed", cost: "9" }, read({ lines: gold }), ship);
    expect({ ...f, lines: 0 }).toEqual({ ...typed, ship: "s1", place: "Typed", cost: "9", lines: 0 });
    expect(Object.keys(f.lines).sort()).toEqual(["ore|Gold|553", "ore|Gold|892", "ore|Tin|363"]);
    expect(withLines(f, read({ ship: "s2", lines: [], complete: false }), undefined).lines, "another ship's lines aren't kept").toEqual({});
  });
});

it("offers the ships with ore first, then those that ore can be in, the last seen first", () => {
  const some = (id: string, more: Partial<RShip> = {}, ore = 0): RShip => ({ id, name: id, aboard: false, lines: ore ? [{ what: "Gold", kind: "ore", quality: 500, amount: ore }] : [], ...more });
  const ships = [some("freighter"), some("old", { quarry: true, seen: 1 }), some("new", { quarry: true, seen: 9 }), some("ore", {}, 3), some("in", { aboard: true }, 1), some("dust", { quarry: true, seen: 5 }, 0.001)];
  expect(startable({ ...state([]), ships }).map((s) => s.ship.id)).toEqual(["in", "ore", "new", "dust", "old"]);
  expect(startable({ ...state([]), ships: [some("freighter")] })).toEqual([]);
});
