// Where a hologram is seen from (issue 263): turned by `yaw` around the ship, tilted by
// `pitch` above it, in radians. Kept apart from the engine so the preferences can check a
// saved angle without loading three.js.

export type Angle = { yaw: number; pitch: number };

/** The three-quarter view every hologram starts from. */
export const START: Angle = { yaw: 0.8, pitch: 0.42 };
/** An opened item's: the same from the front (a helmet's face), as its picture mostly is. */
export const FRONT: Angle = { yaw: START.yaw + Math.PI, pitch: 0.3 };
/** How far a drag may tilt the view: a little from below, nearly straight down. */
export const PITCH_MIN = -0.15;
export const PITCH_MAX = 1.25;

export const clampPitch = (p: number) => Math.max(PITCH_MIN, Math.min(PITCH_MAX, p));

/** An angle as kept: the turn within one circle, the tilt within its limits. */
export function tidyAngle(a: Angle): Angle {
  const turn = 2 * Math.PI;
  return { yaw: Math.round((((a.yaw % turn) + turn) % turn) * 1000) / 1000, pitch: Math.round(clampPitch(a.pitch) * 1000) / 1000 };
}

/** A saved angle, checked (anything else: none, so the start). */
export function readAngle(v: unknown): Angle | null {
  if (!v || typeof v !== "object") return null;
  const { yaw, pitch } = v as Record<string, unknown>;
  if (typeof yaw !== "number" || typeof pitch !== "number" || !Number.isFinite(yaw) || !Number.isFinite(pitch)) return null;
  return tidyAngle({ yaw, pitch });
}
