// The ways a reading can be drawn, and which suit which sort of reading. A display is an
// instrument that fills the box it's given (components/parts/Part.svelte draws each).
//
// The ids are written into people's saved and shared layouts: never rename or reuse one.
import { READINGS, type Kind, type ReadingId } from "./readings";

export interface Display {
  name: string;
  /** The size it starts at, in cells of a 48 by 27 screen, and the least it reads well at. */
  size: [w: number, h: number];
  least: [w: number, h: number];
}

const DISPLAYS_ = {
  number: { name: "Number", size: [5, 3], least: [3, 1] },
  words: { name: "Words", size: [8, 2], least: [4, 1] },
  counter: { name: "Rolling counter", size: [6, 3], least: [3, 2] },
  dial: { name: "Dial", size: [8, 8], least: [4, 4] },
  ring: { name: "Ring", size: [4, 4], least: [3, 3] },
  bar: { name: "Bar", size: [7, 2], least: [3, 1] },
  tank: { name: "Tank", size: [3, 6], least: [2, 4] },
  lamp: { name: "Lamp", size: [4, 2], least: [3, 1] },
  trend: { name: "Trend line", size: [10, 4], least: [5, 3] },
  altimeter: { name: "Altimeter", size: [8, 8], least: [5, 5] },
  "altitude-tape": { name: "Altitude tape", size: [2, 8], least: [2, 6] },
  "heading-tape": { name: "Heading tape", size: [16, 2], least: [8, 2] },
  compass: { name: "Compass", size: [7, 7], least: [5, 5] },
  "compass-needle": { name: "Compass with a needle", size: [7, 7], least: [5, 5] },
  "heart-trace": { name: "Heart monitor", size: [9, 4], least: [5, 2] },
  "face-bars": { name: "Bar for each face", size: [8, 5], least: [5, 4] },
  "lamp-grid": { name: "Lamp grid", size: [12, 4], least: [8, 3] },
  "clock-face": { name: "Clock face", size: [6, 6], least: [4, 4] },
} satisfies Record<string, Display>;

export type DisplayId = keyof typeof DISPLAYS_;
export const DISPLAYS: Record<DisplayId, Display> = DISPLAYS_;
export const isDisplay = (id: unknown): id is DisplayId => typeof id === "string" && Object.hasOwn(DISPLAYS_, id);

/** By the sort of reading, the usual one first. */
const FOR: Record<Kind, DisplayId[]> = {
  level: ["bar", "ring", "tank", "dial", "number"],
  scale: ["dial", "number"],
  altitude: ["altimeter", "altitude-tape", "number", "counter"],
  heading: ["compass", "compass-needle", "heading-tape", "number"],
  heart: ["heart-trace", "dial", "number"],
  count: ["number", "counter"],
  figure: ["number"],
  time: ["number"],
  clock: ["number", "clock-face"],
  state: ["lamp", "words"],
  text: ["words"],
  faces: ["face-bars"],
  lights: ["lamp-grid"],
};

/** The displays that can draw this reading, the usual one first. */
export function displaysFor(id: ReadingId): DisplayId[] {
  const r = READINGS[id];
  const out = FOR[r.kind];
  return r.history ? [...out, "trend"] : out;
}
