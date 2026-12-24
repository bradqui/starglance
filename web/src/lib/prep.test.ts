import { describe, expect, it } from "vitest";
import { needsYou } from "./command";
import { prepGroups, prepItemsFor, prepLine, prepLines, prepRule, prepTallies, reading, tally } from "./prep";
import type { MemberSummary, Op, PrepAnswer } from "./types";

// Convoy escort: Cargo (a hauler) and Escort (fighter pilots); Ace commands with no slot.
const op = (answers: Partial<PrepAnswer>[] = [], over: Partial<Op> = {}): Op =>
  ({
    id: 1,
    title: "Convoy escort",
    state: "live",
    phase: "forming",
    commander: "ace",
    deputy: null,
    reserve: true,
    meeting: null,
    wings: [
      { id: 10, name: "Cargo", tag: "CGO", colour: "green", lead: "kes", standing: null },
      { id: 20, name: "Escort", tag: "ESC", colour: "violet", lead: null, standing: null },
    ],
    slots: [
      { id: 100, wing: 10, parent: null, role: "Hauler pilot", ship_kind: "any", ship: null, count: 1 },
      { id: 200, wing: 20, parent: null, role: "Fighter pilot", ship_kind: "any", ship: null, count: 3 },
    ],
    signups: [
      { member: "kes", name: "Kestrel", slot: 100, answer: "going", ship: null, note: null, waitlist: false, at: 1 },
      { member: "vale", name: "Vale", slot: 200, answer: "going", ship: null, note: null, waitlist: false, at: 2 },
      { member: "wren", name: "Wren", slot: 200, answer: "going", ship: null, note: null, waitlist: false, at: 3 },
      { member: "pike", name: "Pike", slot: 200, answer: "going", ship: null, note: null, waitlist: true, at: 4 },
    ],
    names: { ace: "Ace" },
    prep: [
      { id: 1, wing: null, slot: null, text: "Armor on" },
      { id: 2, wing: 10, slot: null, text: "Cargo grid clear" },
      { id: 3, wing: 20, slot: 200, text: "Quantum drive" },
      { id: 4, wing: 20, slot: 200, text: "Countermeasures full", auto: { kind: "decoys", value: 40 } },
    ],
    prep_answers: answers.map((a) => ({ item: 1, member: "vale", state: "done", reason: null, at: 10, ack_by: null, ack_at: null, ...a })),
    ...over,
  }) as unknown as Op;

const pilot = (decoys: number | null, over: Partial<MemberSummary> = {}): MemberSummary =>
  ({ id: "vale", name: "Vale", presence: "live", ship: { countermeasures: decoys === null ? null : { decoy: decoys }, h2_fuel: 0.62 }, ...over }) as unknown as MemberSummary;

describe("who prep asks", () => {
  it("everyone's for the crew and the commander, a team's for its people, a slot's for that slot", () => {
    const o = op();
    expect(prepItemsFor(o, "ace").map((p) => p.id)).toEqual([1]);
    expect(prepItemsFor(o, "kes").map((p) => p.id)).toEqual([1, 2]);
    expect(prepItemsFor(o, "vale").map((p) => p.id)).toEqual([1, 3, 4]);
    expect(prepItemsFor(o, "pike")).toEqual([]); // waiting for a place
  });
  it("groups by who it's for", () => {
    const o = op();
    expect(prepGroups(o, prepLines(o, "vale", {})).map((g) => [g.title, g.lines.length])).toEqual([
      ["Everyone", 1],
      ["Fighter pilot · Escort", 2],
    ]);
  });
  it("keeps everyone's group apart from a team somebody named Everyone", () => {
    const o = op();
    const named = { ...o, wings: o.wings.map((w) => ({ ...w, name: "Everyone" })), slots: o.slots.map((x) => ({ ...x, role: "" })) };
    const groups = prepGroups(named, prepLines(named, "vale", {}));
    expect(groups.map((g) => g.id)[0]).toBe("everyone");
    expect(new Set(groups.map((g) => g.id)).size).toBe(groups.length);
    expect(groups.length).toBeGreaterThan(1);
  });
});

describe("the game's reading", () => {
  it("can't tell when not in game, not shared or no ship", () => {
    const rule = { kind: "decoys" as const, value: 40 };
    expect(reading(rule, undefined)).toBeNull();
    expect(reading(rule, pilot(48, { presence: "offline" } as Partial<MemberSummary>))).toBeNull();
    expect(reading(rule, pilot(48, { shares: ["ship"] } as Partial<MemberSummary>))).toBeNull();
    expect(reading(rule, pilot(null))).toBeNull();
    expect(reading(rule, pilot(48))).toEqual({ ok: true, text: "48 decoys" });
    expect(reading({ kind: "fuel", value: 90 }, pilot(0))).toEqual({ ok: false, text: "fuel 62%" });
  });
  it("wins where it can tell; their own answer counts where it can't", () => {
    const item = op().prep![3];
    const said = (state: "done" | "cant") => op([{ item: 4, state, reason: state === "cant" ? "none for sale" : null }]);
    expect(prepLine(said("done"), item, "vale", { vale: pilot(12) }).state).toBe("not_yet");
    expect(prepLine(said("cant"), item, "vale", { vale: pilot(12) }).state).toBe("cant");
    const ok = prepLine(op(), item, "vale", { vale: pilot(48) });
    expect([ok.state, ok.byGame]).toEqual(["done", true]);
    expect(prepLine(said("done"), item, "vale", {}).state).toBe("done");
  });
});

describe("tallies", () => {
  it("counts done, can't and not acknowledged, and when all was done", () => {
    const o = op([
      { item: 1, at: 5 },
      { item: 3, state: "cant", reason: "none in stock", at: 7 },
    ]);
    const t = tally(prepLines(o, "vale", { vale: pilot(48) }));
    expect([t.done, t.of, t.cant.length, t.unacked.length, t.doneAt]).toEqual([2, 3, 1, 1, null]);
    const all = tally(prepLines(op([{ item: 1, at: 5 }, { item: 3, at: 9 }]), "vale", { vale: pilot(48) }));
    expect(all.doneAt).toBe(9);
    expect([...prepTallies(o, {}).keys()]).toEqual(["kes", "vale", "wren", "ace"]);
    expect(prepTallies(op([], { prep: [] }), {}).size).toBe(0);
  });
});

describe("Needs you", () => {
  const needs = (o: Op) => needsYou(o, {}, null, { on: false }, () => undefined).filter((n) => n.key.startsWith("prep"));
  it("a can't with Acknowledge until someone does; what's left while forming", () => {
    const o = op([{ item: 3, state: "cant", reason: "none in stock" }]);
    const n = needs(o);
    const cant = n.find((x) => x.key === "prep-cant:vale:3")!;
    expect(cant.text).toBe(`Vale can't: Quantum drive ("none in stock")`);
    expect([cant.tone, cant.team, cant.fixes]).toEqual(["bad", 20, [{ label: "Acknowledge", kind: "ack", member: "vale", item: 3 }]]);
    expect(n.find((x) => x.key === "prep:wren")?.text).toBe("Wren has 3 prep items left");
    expect(n.find((x) => x.key === "prep:ace")?.text).toBe("Ace has 1 prep item left");
    const acked = op([{ item: 3, state: "cant", reason: "none in stock", ack_by: "ace", ack_at: 20 }]);
    expect(needs(acked).some((x) => x.key.startsWith("prep-cant"))).toBe(false);
    const running = needs(op([{ item: 3, state: "cant", reason: "x" }], { phase: "running" }));
    expect(running.map((x) => x.key)).toEqual(["prep-cant:vale:3"]);
  });
});

describe("the planner's rule", () => {
  it("takes a reading with a value in range, else by hand", () => {
    expect(prepRule("decoys", "40")).toEqual({ kind: "decoys", value: 40 });
    expect(prepRule("fuel", 120)).toBeNull();
    expect(prepRule("decoys", "")).toBeNull();
    expect(prepRule("", "4")).toBeNull();
  });
});
