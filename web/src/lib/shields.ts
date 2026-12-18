// Shield faces as the game sends them (Star Citizen 5.0; CIG's definitions): each face's
// level from 0 to 1, in the game's order, as many as the ship's shield layout has. One is a
// bubble, two are front and back, four are Front, Back, Left, Right. Pages draw them
// clockwise from the nose, so the order is turned here and nowhere else.

import type { Face } from "./holo/engine";

/** The faces in the order pages draw them: clockwise from the nose. */
export const CLOCKWISE: Face[] = ["front", "right", "rear", "left"];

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

/** All four sides around the ship for the hologram's ring: a bubble is the same all round,
 *  and with front and back only, each side shows the weaker of the two. */
export function ringLevels(faces: Levels): Record<Face, number> | null {
  const list = faceList(faces);
  if (!list.length) return null;
  const of = (f: Face | "all") => list.find((x) => x.face === f)?.level;
  if (list.length === 1) {
    const v = list[0].level;
    return { front: v, right: v, rear: v, left: v };
  }
  const front = of("front")!;
  const rear = of("rear")!;
  const side = Math.min(front, rear);
  return { front, rear, right: of("right") ?? side, left: of("left") ?? side };
}
