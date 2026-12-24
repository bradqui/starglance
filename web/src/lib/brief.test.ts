import { describe, expect, it } from "vitest";
import { brief, worstCheck } from "./brief";
import type { MemberSummary, Op } from "./types";

// Convoy escort: Cargo (Kestrel leads, hauls) and Escort (Vale, Wren); Ace commands with no
// slot, Rook is in the reserve, Pike is waiting.
const op = (over: Partial<Op> = {}): Op =>
  ({
    id: 1,
    title: "Convoy escort",
    state: "live",
    phase: "forming",
    phases: [{ t: 1000, phase: "forming", by: "ace" }],
    started_at: 1000,
    commander: "ace",
    deputy: null,
    reserve: true,
    meeting: "Port Olisar",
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
      { member: "rook", name: "Rook", slot: null, answer: "going", ship: null, note: null, waitlist: false, at: 4 },
      { member: "pike", name: "Pike", slot: 200, answer: "going", ship: null, note: null, waitlist: true, at: 5 },
    ],
    names: { ace: "Ace" },
    objectives: [
      { id: 1, wing: 20, text: "Clear the route", done_at: 2000, done_by: "vale", note: null },
      { id: 2, wing: 20, text: "Escort to the drop", done_at: null, done_by: null, note: null, auto: { kind: "kills", value: 2 } },
      { id: 3, wing: 20, text: "Hold the drop", done_at: null, done_by: null, note: null },
    ],
    ...over,
  }) as unknown as Op;

const flying = (id: string, name: string, over: Partial<MemberSummary> = {}): MemberSummary =>
  ({
    id,
    name,
    presence: "live",
    ship: { model: "Gladius", h2_fuel: 0.8 },
    location: { shard: "use1a", landing: "Port Olisar" },
    ...over,
  }) as unknown as MemberSummary;

const roster = (over: Record<string, Partial<MemberSummary>> = {}): Record<string, MemberSummary> => {
  const base: Record<string, MemberSummary> = {
    ace: flying("ace", "Ace"),
    kes: flying("kes", "Kestrel"),
    vale: flying("vale", "Vale"),
    wren: flying("wren", "Wren"),
    rook: flying("rook", "Rook"),
  };
  for (const [id, o] of Object.entries(over)) base[id] = { ...base[id], ...o } as MemberSummary;
  return base;
};

const at = { now: 5000 };

describe("who gets a brief", () => {
  it("only on a live op you're on", () => {
    expect(brief(op({ state: "posted" }), "vale", roster(), at)).toBeNull();
    expect(brief(op(), "stranger", roster(), at)).toBeNull();
    expect(brief(op(), "pike", roster(), at)).toBeNull(); // waiting for a place
    expect(brief(op(), "vale", roster(), at)?.role).toBe("member");
    expect(brief(op(), "kes", roster(), at)?.role).toBe("lead");
    expect(brief(op(), "ace", roster(), at)?.role).toBe("command");
    expect(brief(op({ deputy: "wren" }), "wren", roster(), at)?.role).toBe("command");
  });
  it("says your team, slot and lead", () => {
    const b = brief(op(), "kes", roster(), at)!;
    expect([b.team?.name, b.slot, b.team?.leadName]).toEqual(["Cargo", "Hauler pilot", "Kestrel"]);
    const r = brief(op(), "rook", roster(), at)!;
    expect([r.team, r.slot]).toEqual([null, null]); // the reserve
  });
  it("the phase and when it began", () => {
    const b = brief(op({ phase: "running", phases: [{ t: 1000, phase: "forming", by: "ace" }, { t: 3000, phase: "running", by: "ace" }] }), "vale", roster(), at)!;
    expect([b.phase, b.since]).toEqual(["running", 3000]);
  });
});

describe("the one thing to do now", () => {
  it("a ready check you haven't answered", () => {
    const o = op({ ready_check_at: 4000, ready_check_by: "ace" });
    expect(brief(o, "vale", roster(), at)!.now).toEqual({ kind: "ready", text: "Ready check from Ace" });
    const answered = op({ ready_check_at: 4000, signups: op().signups.map((s) => (s.member === "vale" ? { ...s, ready_at: 4100 } : s)) });
    expect(brief(answered, "vale", roster(), at)!.now).toBeNull();
  });
  it("not a ready check called before Go", () => {
    const o = op({ phase: "running", ready_check_at: 2000, phases: [{ t: 1000, phase: "forming", by: "ace" }, { t: 3000, phase: "running", by: "ace" }] });
    expect(brief(o, "vale", roster(), at)!.now).toBeNull();
    expect(brief({ ...o, ready_check_at: 3500 }, "vale", roster(), at)!.now?.kind).toBe("ready");
  });
  it("Go for the commander while forming, never once running", () => {
    expect(brief(op(), "ace", roster(), at)!.now?.kind).toBe("go");
    expect(brief(op({ phase: "running" }), "ace", roster(), at)!.now).toBeNull();
    expect(brief(op(), "kes", roster(), at)!.now).toBeNull(); // a lead doesn't Go
  });
});

describe("your own check", () => {
  it("the worst failing one, and unknown never counts", () => {
    expect(brief(op(), "vale", roster(), at)!.check).toBeNull();
    expect(brief(op(), "vale", roster({ vale: { presence: "offline" } as Partial<MemberSummary> }), at)!.check).toEqual({ text: "You: not in game", plain: "Not in game", tone: "bad" });
    expect(brief(op(), "vale", roster({ vale: { location: { shard: "eu1b", landing: "Port Olisar" } } as Partial<MemberSummary> }), at)!.check?.text).toBe("You: on another server");
    expect(brief(op(), "vale", roster({ vale: { shares: ["ship"] } as Partial<MemberSummary> }), at)!.check).toBeNull();
  });
  it("the meeting point while forming only", () => {
    const away = roster({ vale: { location: { shard: "use1a", landing: "Area18" } } as Partial<MemberSummary> });
    expect(brief(op(), "vale", away, at)!.check?.text).toBe("You: not at Port Olisar");
    expect(brief(op({ phase: "running" }), "vale", away, at)!.check).toBeNull();
  });
  it("fuel last", () => {
    const c = { game: "good", srv: "good", ship: "good", meet: "bad", fuel: "warn" } as const;
    expect(worstCheck(op({ phase: "running" }), undefined, c)?.text).toBe("You: low on fuel");
    expect(worstCheck(op({ phase: "running" }), undefined, c)?.plain).toBe("Low on fuel");
  });
});

describe("the team's objective", () => {
  it("the first not done, its place and what comes after", () => {
    const o = brief(op(), "vale", roster(), at)!.objective!;
    expect([o.id, o.n, o.done, o.of]).toEqual([2, 2, 1, 3]);
    expect(o.sub).toBe("Ticks itself: Kills reach 2 · then: Hold the drop");
    expect(o.tick).toBe(true);
  });
  it("not for the commander, whose teams have a line each instead", () => {
    const o = op({ signups: [...op().signups, { member: "ace", name: "Ace", slot: 200, answer: "going", ship: null, note: null, waitlist: false, at: 6 }] });
    expect(brief(o, "ace", roster(), at)!.objective).toBeNull();
  });
  it("none for a team with nothing left, and no tick on a view-only device", () => {
    expect(brief(op(), "kes", roster(), at)!.objective).toBeNull();
    expect(brief(op(), "vale", roster(), { ...at, acts: false })!.objective!.tick).toBe(false);
  });
});

describe("Needs you", () => {
  it("a member sees none", () => {
    const b = brief(op(), "vale", roster({ wren: { presence: "offline" } as Partial<MemberSummary> }), at)!;
    expect([b.needs, b.needsMore]).toEqual([[], 0]);
  });
  it("a lead sees their own team's and requests to join it", () => {
    const o = op({
      slots: [...op().slots, { id: 101, wing: 10, parent: null, role: "Gunner", ship_kind: "any", ship: null, count: 1 }],
      requests: [
        { member: "zed", name: "Zed", wing: 10, note: null, at: 4500 },
        { member: "ivy", name: "Ivy", wing: 20, note: null, at: 4600 },
      ],
    });
    const b = brief(o, "kes", roster({ wren: { presence: "offline" } as Partial<MemberSummary> }), at)!;
    expect(b.needs.map((n) => n.key)).toEqual(["ask:zed", "open:101"]);
    expect(b.needs[0].fix).toEqual({ label: "Accept", kind: "accept", member: "zed" });
    expect(b.needs[1].fix).toMatchObject({ kind: "move", member: "rook", slot: 101 }); // Send Rook
  });
  it("never your own problem twice", () => {
    const b = brief(op(), "kes", roster({ kes: { presence: "offline" } as Partial<MemberSummary> }), at)!;
    expect(b.check?.text).toBe("You: not in game");
    expect(b.needs.some((n) => n.key.endsWith(":kes"))).toBe(false);
  });
  it("the commander sees the worst two and how many more", () => {
    const b = brief(op(), "ace", roster({ wren: { presence: "offline" } as Partial<MemberSummary>, kes: { location: { shard: "eu1b", landing: "Port Olisar" } } as Partial<MemberSummary> }), at)!;
    expect(b.needs[0]).toMatchObject({ key: "game:wren", tone: "bad" });
    expect(b.needs.length).toBe(2);
    expect(b.needsMore).toBeGreaterThan(0);
    // Swaps and removals stay on the op's tab.
    expect(b.needs[0].fix?.kind).toBe("move");
  });
  it("no fixes on a view-only device", () => {
    const b = brief(op(), "ace", roster({ wren: { presence: "offline" } as Partial<MemberSummary> }), { ...at, acts: false })!;
    expect(b.needs.every((n) => n.fix === null)).toBe(true);
  });
});

describe("the commander's numbers and teams", () => {
  it("forming: the server (Go's line has ready and prep); running: objectives and in game", () => {
    const forming = brief(op({ ready_check_at: 4000 }), "ace", roster(), at)!;
    expect(forming.counts.map((c) => c.label)).toEqual(["Server"]);
    expect(forming.now).toMatchObject({ kind: "go", text: "Ready 0 of 4" });
    const running = brief(op({ phase: "running" }), "ace", roster({ wren: { presence: "offline" } as Partial<MemberSummary> }), at)!;
    expect(running.counts).toEqual([
      { label: "Objectives", value: "1/3", tone: null },
      { label: "Server", value: "3/4", tone: "warn" },
      { label: "In game", value: "3/4", tone: "warn" },
    ]);
  });
  it("a line a team, with its worst problem", () => {
    const b = brief(op({ phase: "running" }), "ace", roster({ wren: { presence: "offline" } as Partial<MemberSummary> }), at)!;
    expect(b.teams.map((t) => [t.team.name, t.done, t.of, t.current, t.problem])).toEqual([
      ["Cargo", 0, 0, null, null],
      ["Escort", 1, 3, "Escort to the drop", "bad"],
    ]);
  });
});
