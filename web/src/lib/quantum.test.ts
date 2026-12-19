import { describe, expect, it } from "vitest";
import { driveFrom, driveOfMember } from "./quantum";
import type { Flight, MemberSummary } from "./types";

const flight = (x: Partial<Flight>) => x as Flight;
const ship = (x: object) => x as NonNullable<MemberSummary["ship"]>;

describe("the quantum drive", () => {
  it("counts a jump down, and says only that it's a jump where the game doesn't (4.x)", () => {
    expect(driveFrom(flight({ quantum: true, qt_eta: 228, qt_remaining: 4.08e10 }))).toMatchObject({
      phase: "jump",
      text: "Jump 3:48",
      eta: "3:48",
      remaining: 4.08e10,
    });
    expect(driveFrom(flight({ quantum: true }))).toMatchObject({ text: "Quantum", eta: null });
    expect(driveOfMember(ship({ quantum: true }))).toMatchObject({ text: "Quantum", reading: "QT", unit: "JUMP" });
  });
  it("calibrates after it spools, and says nothing while it sits ready", () => {
    expect(driveFrom(flight({ quantum: false, qt_spool: 0.7, qt_calibration: 0 }))?.text).toBe("Spooling 70%");
    expect(driveFrom(flight({ quantum: false, qt_spool: 1, qt_calibration: 0.4 }))).toMatchObject({ reading: "40%", unit: "CAL" });
    expect(driveFrom(flight({ quantum: false, qt_spool: 1, qt_calibration: 0 }))).toBeNull();
    expect(driveOfMember(ship({ quantum: false, qt: { calibration: 0.4 } }))?.progress).toBe(0.4);
    expect(driveOfMember(null)).toBeNull();
  });
});
