import { describe, expect, it } from "vitest";
import { climbDial, gDial, roundSteps, speedDial } from "./dials";
import type { Flight, Ship } from "./types";

const flight = (x: Partial<Flight>) => ({ speed: null, vsi: null, g: null, g_max: null, quantum: null, boost_reserve: null, ...x }) as Flight;
const ship = (f: Partial<Flight>, x: object = {}) => ({ master_mode: "SCM", powered: true, flight: flight(f), ...x }) as unknown as Ship;

describe("the flight dials", () => {
  it("speed: a round scale that fits the fastest lately, in the unit chosen", () => {
    expect(speedDial(ship({ speed: 109 }), 120, "ms")).toMatchObject({ value: 109, max: 150, labels: 3, display: "109", unit: "M/S", mode: "SCM", peak: 120 });
    const kmh = speedDial(ship({ speed: 100 }), 100, "kmh");
    expect(kmh).toMatchObject({ value: 360, max: 400, display: "360", unit: "KM/H", peak: 360 });
    expect(kmh.tick(1200)).toBe("1.2k");
  });
  it("speed: a jump fills the dial and counts down, where the game says", () => {
    expect(speedDial(ship({ speed: 5, quantum: true, qt_eta: 228 }), 900, "ms")).toMatchObject({ value: 1000, display: "3:48", unit: "ETA", mode: "QUANTUM", tone: "nav", peak: null });
    expect(speedDial(ship({ speed: 5, quantum: true }), 0, "ms")).toMatchObject({ display: "QT", unit: "JUMP" });
  });
  it("speed: unknown is unknown, and a ship that's off says so", () => {
    expect(speedDial(ship({}, { master_mode: null, powered: false }), 0, "ms")).toMatchObject({ value: null, display: "—", mode: "OFF", max: 100 });
  });
  it("climb: either side of zero, words for the way it goes", () => {
    expect(climbDial(flight({ vsi: 0.2 }))).toMatchObject({ sub: "Level", tone: "data" });
    const down = climbDial(flight({ vsi: -500 }));
    expect(down).toMatchObject({ sub: "Descending", tone: "warn", display: "-500" });
    expect(down.value).toBeCloseTo(-1);
    expect(climbDial(flight({ vsi: 30, quantum: true }))).toMatchObject({ value: null, display: "—", sub: "" });
  });
  it("g: a wider round scale for someone who pulls more, amber past 5, red past 9", () => {
    expect(gDial(flight({ g: 1, g_max: 4.3 }))).toMatchObject({ max: 12, tone: "good", sub: "Peak 4.3" });
    expect(gDial(flight({ g: 6 })).tone).toBe("warn");
    expect(gDial(flight({ g: 9.5, g_max: 22.4 }))).toMatchObject({ max: 24, tone: "bad" });
  });
  it("labels land on round numbers", () => {
    expect([100, 150, 200, 1000, 1500].map(roundSteps)).toEqual([4, 3, 4, 4, 3]);
  });
});
