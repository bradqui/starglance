// The ways a reading can be drawn, and which suit which sort of reading. A display is an
// instrument that fills the box it's given (components/parts/Part.svelte draws each).
//
// The ids are written into people's saved and shared layouts: never rename or reuse one.
import { t } from "../lang/lang.svelte";
import type { Pieces, Shape } from "./gauge";
import { keyOf, READINGS, type Kind, type ReadingId } from "./readings";

export interface Display {
  /** Its name in English, for the pages not moved to keys yet (a test should hold it to
   * `shown.<id>.name` until they are): new code uses `displayName`. */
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
  "face-bars": { name: "Bar for each face", size: [8, 5], least: [4, 3] },
  "lamp-grid": { name: "Lamp grid", size: [12, 4], least: [6, 2] },
  "clock-face": { name: "Clock face", size: [6, 6], least: [4, 4] },
  arc: { name: "Arc", size: [7, 6], least: [4, 4] },
  "half-dial": { name: "Half dial", size: [8, 6], least: [5, 4] },
  "quarter-dial": { name: "Quarter dial", size: [5, 5], least: [4, 4] },
  lights: { name: "Light row", size: [8, 2], least: [2, 2] },
  steps: { name: "Steps", size: [6, 3], least: [3, 2] },
  chevrons: { name: "Chevrons", size: [8, 2], least: [4, 2] },
  slider: { name: "Sliding pointer", size: [8, 3], least: [3, 3] },
  middle: { name: "From the middle", size: [8, 3], least: [4, 2] },
  tape: { name: "Tape", size: [2, 7], least: [2, 4] },
  orb: { name: "Orb", size: [4, 4], least: [2, 2] },
  honeycomb: { name: "Honeycomb", size: [8, 3], least: [4, 2] },
  dots: { name: "Hundred dots", size: [5, 5], least: [3, 3] },
  thermometer: { name: "Thermometer", size: [3, 7], least: [3, 3] },
  digital: { name: "Digital", size: [6, 2], least: [3, 1] },
  "flip-board": { name: "Flip board", size: [8, 3], least: [4, 2] },
  badge: { name: "Badge", size: [5, 2], least: [3, 1] },
  pips: { name: "One for each", size: [6, 2], least: [4, 1] },
  stars: { name: "Stars", size: [6, 2], least: [4, 1] },
  arrow: { name: "Arrow", size: [6, 3], least: [4, 2] },
  ground: { name: "Over the ground", size: [3, 7], least: [3, 5] },
  "compass-wide": { name: "Wide compass", size: [9, 4], least: [6, 3] },
  letters: { name: "Letters", size: [5, 3], least: [3, 2] },
  "face-ring": { name: "Shield ring", size: [6, 6], least: [4, 4] },
  "face-numbers": { name: "Shield numbers", size: [5, 5], least: [3, 3] },
  light: { name: "Small light", size: [6, 1], least: [4, 1] },
  block: { name: "Color block", size: [5, 2], least: [3, 1] },
  "trend-bars": { name: "Trend bars", size: [8, 3], least: [5, 2] },
} satisfies Record<string, Display>;

export type DisplayId = keyof typeof DISPLAYS_;
export const DISPLAYS: Record<DisplayId, Display> = DISPLAYS_;
export const isDisplay = (id: unknown): id is DisplayId => typeof id === "string" && Object.hasOwn(DISPLAYS_, id);
/** A display's name in the language on show. */
export const displayName = (id: DisplayId): string => t(`shown.${keyOf(id)}.name`);

/** By the sort of reading, the usual one first. */
const FOR: Record<Kind, DisplayId[]> = {
  level: ["bar", "ring", "tank", "dial", "arc", "half-dial", "quarter-dial", "lights", "steps", "honeycomb", "dots", "orb", "slider", "number", "digital"],
  scale: ["dial", "arc", "half-dial", "quarter-dial", "ring", "bar", "lights", "steps", "chevrons", "slider", "tape", "number", "counter", "digital"],
  climb: ["dial", "arc", "half-dial", "middle", "slider", "arrow", "number", "digital"],
  altitude: ["altimeter", "altitude-tape", "number", "counter", "digital"],
  height: ["number", "ground", "tape", "slider", "digital"],
  heading: ["compass", "compass-needle", "compass-wide", "heading-tape", "letters", "number", "digital"],
  heart: ["heart-trace", "dial", "arc", "half-dial", "quarter-dial", "ring", "number", "digital"],
  temperature: ["number", "thermometer", "dial", "arc", "half-dial", "slider", "digital"],
  count: ["number", "counter", "digital"],
  figure: ["number", "dial", "arc", "half-dial", "quarter-dial", "ring", "bar", "slider", "digital"],
  time: ["number", "digital", "flip-board", "ring"],
  clock: ["number", "clock-face", "digital", "flip-board"],
  state: ["lamp", "light", "block", "words"],
  text: ["words", "flip-board"],
  faces: ["face-bars", "face-ring", "face-numbers"],
  lights: ["lamp-grid"],
};

/** The displays that can draw this reading, the usual one first. */
export function displaysFor(id: ReadingId): DisplayId[] {
  const r = READINGS[id];
  return [...FOR[r.kind], ...(r.also ?? []), ...(r.history ? (["trend", "trend-bars"] as const) : [])];
}

/** The round gauges, which are put together from pieces (gauge.ts), and their shapes. */
export const GAUGES: Partial<Record<DisplayId, Shape>> = { dial: "dial", arc: "arc", "half-dial": "half", "quarter-dial": "quarter", ring: "ring" };
/** A gauge's pieces: the player's own over what suits the reading. */
export const piecesFor = (id: ReadingId, own: Pieces = {}): Pieces => (READINGS[id].kind === "time" ? { marks: "lines", ...own } : own);

/** The ones the player can color. The rest say something with their colors, or have none. */
const COLORED: DisplayId[] = ["number", "words", "counter", "trend", "bar", "tank", "dial", "arc", "half-dial", "quarter-dial", "ring", "lights", "steps", "chevrons", "slider", "middle", "tape", "orb", "honeycomb", "dots", "thermometer", "digital", "flip-board", "badge", "pips", "stars", "arrow", "ground", "letters", "trend-bars"];
export const colored = (d: DisplayId): boolean => COLORED.includes(d);

/** What fits small inside a round gauge. */
const INNER = ["boost", "hydrogen", "quantum-fuel", "hull", "shields", "health", "oxygen", "hunger", "thirst", "video-memory"] as const satisfies readonly ReadingId[];
export type InnerId = (typeof INNER)[number];
export const INNER_IDS: InnerId[] = [...INNER];
/** The word one has room for there: Boost, H2, QT, Hull. */
export const innerName = (id: InnerId): string => t(`part.inner.${keyOf(id)}`);
/** Which gauges have room for one. */
export const holdsInner = (d: DisplayId): boolean => d === "dial" || d === "ring";
/** The one it has until the player picks: the speed dial's boost, as on the Flight panel. */
export const innerFor = (id: ReadingId, d: DisplayId): InnerId | null => (id === "speed" && d === "dial" ? "boost" : null);
