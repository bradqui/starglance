// What the flight dials point at: their scale, words and colours, from a ship's readings.
// The Flight panel and the placeable parts (lib/parts) draw the same dials from these, so
// a dial reads the same wherever it is.
import { DASH, niceMax, num, speedIn } from "./format";
import { fixed, t } from "./lang/lang.svelte";
import { modeOf, type Mode } from "./mode";
import { driveFrom } from "./quantum";
import type { Flight, Ship } from "./types";

export interface DialLook {
  /** Where the needle points; null when the game doesn't say. */
  value: number | null;
  min?: number;
  max: number;
  /** The arc fills from here instead of from `min`. */
  zero?: number;
  /** Labelled steps on the scale. */
  labels: number;
  tick: (v: number) => string;
  display: string;
  unit: string;
  mode?: string;
  sub?: string;
  peak?: number | null;
  alarm?: number;
  boost?: number | null;
  /** The token that colours it. */
  tone: "accent" | "data" | "good" | "warn" | "bad" | "nav";
}

// The scales' words: the same functions every time, so a dial's face isn't worked out again.
const climbTick = (v: number) => (v === 0 ? "0" : v > 0 ? "500" : "−500");
export const whole = (v: number) => String(Math.round(v));
/** 1.5k, 2k: thousands to one decimal, with no ".0". */
const short = (v: number) => {
  if (v < 1000) return String(Math.round(v));
  const k = +(v / 1000).toFixed(1);
  return t("gauge.thousands", { n: fixed(k, Number.isInteger(k) ? 0 : 1) });
};
/** The word under the speed for a master mode: the game's own for NAV and SCM. */
export const modeWord = (mode: Mode) => (mode === "NAV" ? t("mode.nav") : mode === "SCM" ? t("mode.scm") : t("flight.dial.stealth"));

/** As many labelled steps (3 to 6) as give round numbers. */
export function roundSteps(max: number): number {
  for (const n of [4, 3, 5, 6]) {
    const s = max / n;
    const m = s / 10 ** Math.floor(Math.log10(s));
    if ([1, 2, 2.5, 5].some((x) => Math.abs(m - x) < 1e-9)) return n;
  }
  return 4;
}

/** Speed, on a scale that fits the fastest of the last few minutes; a jump's countdown. */
export function speedDial(ship: Ship, peakSpeed: number, speedUnit: "ms" | "kmh"): DialLook {
  const f = ship.flight;
  const quantum = f.quantum === true;
  const kmh = speedUnit === "kmh";
  const factor = kmh ? 3.6 : 1;
  const sp = speedIn(f.speed, speedUnit);
  const max = niceMax(Math.max(peakSpeed, f.speed ?? 0) * factor * 1.04, kmh ? 400 : 100);
  const mode = modeOf(ship);
  const eta = driveFrom(f)?.eta ?? null;
  return {
    value: quantum ? max : f.speed == null ? null : f.speed * factor,
    max,
    labels: roundSteps(max),
    tick: short,
    display: quantum ? (eta ?? t("mode.qt")) : sp.value,
    unit: quantum ? (eta ? t("flight.dial.eta") : t("flight.dial.jump")) : sp.unit.toUpperCase(),
    mode: quantum ? t("flight.dial.quantum") : mode ? modeWord(mode) : ship.powered === false ? t("flight.dial.off") : "",
    tone: quantum ? "nav" : f.boost_engaged ? "warn" : mode === "NAV" ? "nav" : "accent",
    peak: quantum || !peakSpeed ? null : peakSpeed * factor,
    boost: f.boost_reserve,
  };
}

/** Vertical speed either side of zero, on a log-ish scale (±500 m/s at the ends). */
export function climbDial(f: Flight): DialLook {
  const quantum = f.quantum === true;
  const at = f.vsi == null ? 0 : Math.sign(f.vsi) * Math.min(1, Math.log10(1 + Math.abs(f.vsi)) / Math.log10(501));
  return {
    value: quantum ? null : at,
    min: -1,
    max: 1,
    zero: 0,
    labels: 2,
    tick: climbTick,
    display: quantum ? DASH : num(f.vsi, 0),
    unit: t("unit.ms"),
    sub: f.vsi == null || quantum ? "" : Math.abs(f.vsi) < 0.5 ? t("flight.vsi.level") : f.vsi > 0 ? t("flight.vsi.climbing") : t("flight.vsi.descending"),
    tone: f.vsi != null && f.vsi < -20 ? "warn" : "data",
  };
}

/** G: 0 to 12 (red from 9), in fours of a wider round scale if someone pulls more. */
export function gDial(f: Flight): DialLook {
  return {
    value: f.g ?? null,
    max: Math.max(12, Math.ceil(Math.max(f.g_max ?? 0, f.g ?? 0) / 12) * 12),
    labels: 4,
    tick: whole,
    display: num(f.g, 1),
    unit: t("unit.g"),
    sub: f.g_max ? t("flight.g.peak", { g: num(f.g_max, 1) }) : "",
    peak: f.g_max || null,
    alarm: 9,
    tone: f.g == null ? "good" : f.g > 9 ? "bad" : f.g > 5 ? "warn" : "good",
  };
}
