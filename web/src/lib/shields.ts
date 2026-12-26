// Shield faces as the game sends them (Star Citizen 5.0; CIG's definitions): each face's
// level from 0 to 1, in the game's order, as many as the ship's shield layout has. One is a
// bubble, two are front and back, four are Front, Back, Left, Right. Pages draw them
// clockwise from the nose, so the order is turned here and nowhere else.

import type { Face } from "./holo/engine";
import { t } from "./lang/lang.svelte";

/** The faces in the order pages draw them: clockwise from the nose. */
export const CLOCKWISE: Face[] = ["front", "right", "rear", "left"];

/** A face's name in the language on show (`shield.face.front`). */
export function faceName(face: Face | "all"): string {
  return t(`shield.face.${face}`);
}

/** The faces' names in English, for the pages not moved to keys yet (lang-files.test.ts
 *  holds them to the keys): new code uses `faceName`. */
export const FACE_LABEL: Record<Face | "all", string> = {
  front: "Front",
  right: "Right",
  rear: "Back",
  left: "Left",
  all: "All",
};

/** Which face each of the game's values is, by how many it sends. */
const GAME_ORDER: Record<number, (Face | "all")[]> = {
  1: ["all"],
  2: ["front", "rear"],
  4: ["front", "rear", "left", "right"],
};

type Levels = (number | null | undefined)[] | null | undefined;

/** The faces the game sent, named, in drawing order (clockwise from the nose). Empty when
 *  it sent none, a layout no ship has, or a face without a number. */
export function faceList(faces: Levels): { face: Face | "all"; level: number }[] {
  const names = faces ? GAME_ORDER[faces.length] : undefined;
  if (!faces || !names || faces.some((f) => typeof f !== "number")) return [];
  const named = names.map((face, i) => ({ face, level: faces[i] as number }));
  const at = (f: Face | "all") => (f === "all" ? 0 : CLOCKWISE.indexOf(f));
  return named.sort((a, b) => at(a.face) - at(b.face));
}

/** One piece of the shield ring around the ship, in degrees clockwise from the nose. Both
 *  the hologram and the drawing are made from these, so they show the same thing: as many
 *  pieces as the ship has faces (four, front and back halves, or one ring for a bubble),
 *  each a faint track for full strength and a bar as long as its level. */
export interface RingArc {
  face: Face | "all";
  /** Where the track starts and ends (``to`` > ``from``; a whole ring is 0 to 360). */
  from: number;
  to: number;
  /** 0 to 1; null when the game doesn't say (4.x: only whether shields are up). */
  level: number | null;
}

/** The gap between two faces' tracks, in degrees. */
const GAP = 14;

export function ringArcs(faces: Levels): RingArc[] {
  const list = faceList(faces);
  if (list.length === 4) {
    return list.map(({ face, level }, i) => ({ face, level, from: i * 90 - 45 + GAP / 2, to: i * 90 + 45 - GAP / 2 }));
  }
  if (list.length === 2) {
    return list.map(({ face, level }, i) => ({ face, level, from: i * 180 - 90 + GAP / 2, to: i * 180 + 90 - GAP / 2 }));
  }
  // A bubble, or no faces at all: one ring, which says nothing about faces it doesn't know.
  return [{ face: "all", level: list[0]?.level ?? null, from: 0, to: 360 }];
}

/** The part of a track its bar covers. A face's bar shrinks to its middle, so it stays on its
 *  side of the ship; a whole ring empties like a gauge, clockwise from the nose. */
export function filled(arc: RingArc): [number, number] {
  const v = arc.level == null ? 1 : Math.max(0, Math.min(1, arc.level));
  const span = (arc.to - arc.from) * v;
  if (arc.to - arc.from >= 360) return [arc.from, arc.from + span];
  const mid = (arc.from + arc.to) / 2;
  return [mid - span / 2, mid + span / 2];
}

/** A level's colour, as every health meter on the page: good, under half, under a quarter. */
export function shieldTone(level: number | null): "good" | "warn" | "bad" | "unknown" {
  return level == null ? "unknown" : level < 0.25 ? "bad" : level < 0.5 ? "warn" : "good";
}
