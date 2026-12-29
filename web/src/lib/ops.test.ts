import { describe, expect, it } from "vitest";
import { autoRule, autoText, distinctShips, planProblems, reportText, shipsFlown, shipsText, slotForHub } from "./ops";

describe("objective rules (decision 49)", () => {
  it("by hand unless a rule's chosen", () => {
    expect(autoRule("", "")).toBeNull();
    expect(autoRule("quantum", "Area18")).toBeNull(); // not offered yet
  });

  it("each rule with its value, as the hub takes it", () => {
    expect(autoRule("in_ships", "")).toEqual({ kind: "in_ships" });
    expect(autoRule("fuel", 95)).toEqual({ kind: "fuel", value: 95 });
    expect(autoRule("fuel", "")).toEqual({ kind: "fuel", value: 50 });
    expect(autoRule("kills", "3")).toEqual({ kind: "kills", value: 3 });
    expect(autoRule("contract", "  cargo ")).toEqual({ kind: "contract", value: "cargo" });
    expect(autoRule("contract", "")).toEqual({ kind: "contract", value: null });
  });

  it("reads back the way it's shown", () => {
    expect(autoText(autoRule("fuel", 90))).toBe("Everyone's fuel at least 90%");
  });
});

describe("slots sent to the hub", () => {
  const base = { key: "s1", wing: "w1", role: "Pilot", count: "4" };
  it("sends what a kind of ship asks for (it used to be dropped)", () => {
    const s = slotForHub({ ...base, ship_kind: "kind", ship: "combat//", parent: "" });
    expect(s.ship).toBe("combat//");
    expect(s.count).toBe(4);
    expect(s.parent).toBeNull();
  });
  it("sends a named model, and nothing for any ship", () => {
    expect(slotForHub({ ...base, ship_kind: "model", ship: "Cutlass Black" }).ship).toBe("Cutlass Black");
    expect(slotForHub({ ...base, ship_kind: "any", ship: "leftover" }).ship).toBeNull();
  });
  it("keeps a crew slot's ship slot", () => {
    expect(slotForHub({ ...base, ship_kind: "crew", parent: "s0" }).parent).toBe("s0");
  });
});

describe("an op plan's problems, by where they are", () => {
  const ok = {
    title: "Cargo night",
    starts: "2026-12-04T20:00",
    wings: [{ key: "w1", name: "Main", tag: "OP" }],
    slots: [{ key: "s1", role: "Pilot", ship_kind: "kind", ship: "combat//", count: 4 }],
  };
  it("finds nothing in a good plan", () => {
    expect(planProblems(ok).size).toBe(0);
  });
  it("names the field: title, start, a team, a slot", () => {
    const p = planProblems({
      title: " ",
      starts: "",
      wings: [{ key: "w1", name: "Main", tag: "O" }],
      slots: [
        { key: "s1", role: "Pilot", ship_kind: "kind", ship: "//", count: 4 },
        { key: "s2", role: "", ship_kind: "any", ship: "", count: 1 },
        { key: "s3", role: "Hauler", ship_kind: "model", ship: "", count: 1 },
      ],
    });
    expect([...p.keys()]).toEqual(["title", "starts", "team:w1", "slot:s1", "slot:s2", "slot:s3"]);
  });
});

describe("a report's ships (decision 95)", () => {
  it("lists each ship once, by its fuller name, in the order first used", () => {
    const written = ["Hornet F7A Mk2", "Anvil F7A Hornet Mk II", "Hornet F7A Mk2", "Anvil Liberator", "Hornet F7A Mk2", "Anvil Liberator"];
    expect(distinctShips(written)).toEqual(["Anvil F7A Hornet Mk II", "Anvil Liberator"]);
    expect(distinctShips(["Liberator", "Anvil Liberator", "Prospector", "MISC Prospector", "Liberator"])).toEqual([
      "Anvil Liberator",
      "MISC Prospector",
    ]);
    expect(distinctShips(["Cutlass Black", "Cutlass Red", ""])).toEqual(["Cutlass Black", "Cutlass Red"]);
  });
});

describe("a report's time per ship (decision 95)", () => {
  it("uses the hub's minutes, and names alone for older reports", () => {
    const now = { ships: ["Anvil F7A Hornet Mk II", "Anvil Liberator"], ship_time: [{ ship: "Anvil F7A Hornet Mk II", minutes: 80 }, { ship: "Anvil Liberator", minutes: 21 }] };
    expect(shipsText(now)).toBe("Anvil F7A Hornet Mk II (1h 20m), Anvil Liberator (21m)");
    const before = { ships: ["Liberator", "Anvil Liberator", "M80"] };
    expect(shipsFlown(before)).toEqual([
      { ship: "Anvil Liberator", minutes: null },
      { ship: "M80", minutes: null },
    ]);
    expect(shipsText(before)).toBe("Anvil Liberator, M80");
    // One ship: its minutes are about what Flew says, so they're not repeated.
    expect(shipsText({ ships: ["M80"], ship_time: [{ ship: "M80", minutes: 40 }] })).toBe("M80");
  });
});

describe("the after-action report as text", () => {
  const report = {
    started_at: 0,
    ended_at: 3_600_000,
    minutes: 60,
    commander: "Rook",
    totals: { flew: 2, earned: null, contracts: 1, quantum: 3, kills: 0, lost: 0, downed: 0 },
    people: [{ member: "1", name: "Rook", role: "Commander", wing: null, colour: null, minutes: 60, ships: [], earned: null, kills: 0, lost: 0, downed: 0 }],
    timeline: [{ t: 60_000, kind: "quantum", text: "Rook arrived at Area18" }],
  };
  const op = { id: 7, title: "Night run", commander: "1" };
  it("lists the commander even if they never flew, by who they are and not by the word for it", () => {
    type Person = Parameters<typeof reportText>[1]["people"][number];
    const person: Person = { ...report.people[0], minutes: 0 };
    const list = (people: Person[]) => reportText(op, { ...report, people }, null);
    expect(list([person])).toContain("- **Rook** (Commander)");
    // With no slot of their own the role is the hub's word, which the page says itself, by
    // who they are (decision 374.1; lang-report.test.ts has the rest).
    expect(list([{ ...person, role: "Commandant" }])).toContain("- **Rook** (Commander)");
    // Somebody else whose slot happens to be called Commander, and who never flew, isn't listed.
    expect(list([{ ...person, member: "2", name: "Ace", wing: "Alpha" }])).not.toContain("Ace");
  });
  it("links to the op on the hub's page", () => {
    expect(reportText(op, report, "https://fleet.example.org").endsWith("\n\nhttps://fleet.example.org/#op=7")).toBe(true);
  });
  it("has no link in the app, whose address is only this PC's (#310)", () => {
    const text = reportText(op, report, null);
    expect(text).toContain("**Night run**");
    expect(text).not.toMatch(/http|#op=/);
    expect(text.endsWith("Rook arrived at Area18")).toBe(true);
  });
});
