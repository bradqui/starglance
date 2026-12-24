// What the quantum drive is doing (Star Citizen 5.0), for the cockpit and the fleet's views:
// spooling up (entering NAV, after each jump), calibrating to the destination before a jump,
// then the jump itself with the time left. Nothing while the drive sits ready, and nothing on
// 4.x, which sends only that you're in a jump.

import { duration, pct } from "./format";
import { t } from "./lang/lang.svelte";
import type { Flight, MemberSummary } from "./types";

export interface Drive {
  phase: "jump" | "calibrating" | "spooling";
  /** "Jump 3:48", "Calibrating 40%", "Spooling 70%". */
  text: string;
  /** For a dial: "3:48" over "ETA", "40%" over "CAL", "70%" over "SPOOL". */
  reading: string;
  unit: string;
  /** 0..1 while spooling or calibrating; null in a jump. */
  progress: number | null;
  /** "3:48": the time left of this jump, when the game says. */
  eta: string | null;
  /** Metres left of this jump. */
  remaining: number | null;
}

function driveOf(
  quantum: boolean | null | undefined,
  q: { eta?: number | null; remaining?: number | null; spool?: number | null; calibration?: number | null },
): Drive | null {
  if (quantum) {
    const eta = q.eta == null ? null : duration(q.eta);
    return {
      phase: "jump",
      text: eta ? t("quantum.text.jump", { eta }) : t("quantum.text.quantum"),
      reading: eta ?? t("quantum.dial.qt"),
      unit: eta ? t("quantum.dial.eta") : t("quantum.dial.jump"),
      progress: null,
      eta,
      remaining: q.remaining ?? null,
    };
  }
  const part = (phase: "calibrating" | "spooling", v: number | null | undefined): Drive | null =>
    v != null && v > 0 && v < 1
      ? { phase, text: t(`quantum.text.${phase}`, { percent: pct(v) }), reading: pct(v), unit: t(`quantum.dial.${phase}`), progress: v, eta: null, remaining: null }
      : null;
  return part("calibrating", q.calibration) ?? part("spooling", q.spool);
}

/** From a ship's own readings (the cockpit, a member's dashboard). */
export const driveFrom = (f: Flight): Drive | null =>
  driveOf(f.quantum, { eta: f.qt_eta, remaining: f.qt_remaining, spool: f.qt_spool, calibration: f.qt_calibration });

/** From the roster's summary (hub 1.6+; an older hub says only that they're in a jump). */
export const driveOfMember = (s: MemberSummary["ship"]): Drive | null => (s ? driveOf(s.quantum, s.qt ?? {}) : null);
