import { describe, expect, it } from "vitest";
import { fleetContracts } from "./contracts";
import type { Session } from "./types";

const session = (contracts: number, done?: [string | null, boolean][]): Session => ({
  kills: 0,
  ships_lost: 0,
  deaths: 0,
  incaps: 0,
  contracts,
  failed: 0,
  earned: 0,
  quantum_trips: 0,
  system_jumps: 0,
  done: done?.map(([title, shared]) => ({ title, shared })),
});

describe("the fleet's contracts", () => {
  it("counts a contract shared in a group once", () => {
    const rook = session(1, [["Defend Operative", false]]); // who shared it
    const ace = session(1, [["Defend Operative", true]]);
    const kestrel = session(1, [["Defend Operative", true]]);
    expect(fleetContracts([rook, ace, kestrel])).toBe(1);
  });

  it("counts a shared contract done twice, twice", () => {
    const rook = session(2, [["Defend Operative", false], ["Defend Operative", false]]);
    const ace = session(2, [["Defend Operative", true], ["Defend Operative", true]]);
    expect(fleetContracts([rook, ace])).toBe(2);
  });

  it("counts everyone's own contracts for each of them", () => {
    const rook = session(2, [["Deliver cargo", false], ["Defend Operative", true]]);
    const vale = session(1, [["Deliver cargo", false]]);
    const ace = session(1, [["Defend Operative", true]]);
    expect(fleetContracts([rook, vale, ace])).toBe(3);
  });

  it("counts players whose agent doesn't name its contracts as before", () => {
    expect(fleetContracts([session(3), session(2, [["Defend Operative", true]])])).toBe(5);
    expect(fleetContracts([session(1, [[null, true]]), session(1, [[null, true]])])).toBe(2);
  });
});
