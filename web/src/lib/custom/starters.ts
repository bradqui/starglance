// Layouts to start from: the ones the New layout dialog offers beside an empty one, and the
// demo's own. Written as rows of parts; custom.test.ts checks that every one fits.
import type { ItemKind } from "../actions/model";
import type { Deck } from "../layouts";
import type { PanelId } from "../panels";
import type { DisplayId } from "../parts/displays";
import type { ReadingId } from "../parts/readings";
import { newId, parseLayout, SCREENS, type CustomLayout, type ScreenId } from "./model";

type At = [x: number, y: number, w: number, h: number];
type More = Record<string, unknown>;
type Row = Record<string, unknown>;

const at = ([x, y, w, h]: At, part: Row, more: More = {}): Row => ({ id: newId(), x, y, w, h, ...part, ...more });
const read = (reading: ReadingId, display: DisplayId, box: At, more?: More) => at(box, { kind: "reading", reading, display }, more);
const whole = (panel: PanelId, box: At, more?: More) => at(box, { kind: "panel", panel }, more);
const group = (title: string, box: At) => at(box, { kind: "group", title });
const press = (action: string, button: ItemKind, box: At, more?: More) => at(box, { kind: "action", button, action }, more);

const GEAR = "v_toggle_landing_system";
const LIGHTS = "v_lights";
const POWER = "v_power_toggle";
const QUANTUM = "v_toggle_quantum_mode";
const DECOY = "v_weapon_countermeasure_decoy_launch";
const NOISE = "v_weapon_countermeasure_noise_launch";
const EJECT = "v_eject";
const DOORS = "v_toggle_all_doors";
const MAP = "v_starmap";
const TALK = "foip_pushtotalk";

export interface Starter {
  id: "flight" | "combat" | "foot";
  /** The English of `starter.<id>.name`, which is what's shown (custom.test.ts holds them
   * alike). It is also the name a layout made from one is kept under when it's given no other
   * (`starter`), as if the player had typed it. Its one line is `starter.<id>.blurb`. */
  name: string;
  when: Deck;
}
export const STARTERS: Starter[] = [
  { id: "flight", name: "Flight", when: "flight" },
  { id: "combat", name: "Combat", when: "combat" },
  { id: "foot", name: "On foot", when: "foot" },
];

/** What's in each, by the shape of the screen. `mates`: your fleet's list, or, for someone
 * in no fleet, their contract. (The titles here are kept in the layout that's made, as if
 * the player had typed them.) */
const PARTS: Record<Starter["id"], Record<"wide" | "tablet" | "tall" | "phone" | "sideways", (mates: PanelId) => Row[]>> = {
  flight: {
    wide: (mates) => [
      group("Flight", [0, 0, 25, 15]),
      read("speed", "dial", [1, 1, 10, 10]),
      read("altitude", "altimeter", [11, 1, 8, 8]),
      read("climb", "dial", [19, 1, 5, 5]),
      read("g", "dial", [19, 6, 5, 5]),
      read("agl", "number", [11, 9, 8, 2]),
      read("heading", "heading-tape", [1, 11, 23, 3]),
      group("Ship", [25, 0, 13, 15]),
      whole("ship", [26, 1, 11, 10]),
      read("lights", "lamp-grid", [26, 11, 11, 3]),
      read("hydrogen", "tank", [38, 0, 5, 7], { title: "Hydrogen" }),
      read("quantum-fuel", "tank", [43, 0, 5, 7], { title: "Quantum" }),
      read("heading", "compass", [38, 7, 10, 8]),
      read("speed", "trend", [0, 15, 12, 5]),
      read("altitude", "trend", [0, 20, 12, 5]),
      press(GEAR, "toggle", [12, 15, 5, 3]),
      press(LIGHTS, "toggle", [17, 15, 4, 3]),
      press(QUANTUM, "button", [21, 15, 4, 3]),
      press(DOORS, "button", [12, 18, 5, 3]),
      press(POWER, "toggle", [17, 18, 4, 3]),
      press(MAP, "button", [21, 18, 4, 3]),
      read("place", "words", [12, 21, 13, 2]),
      read("route", "words", [12, 23, 13, 2]),
      whole("events", [25, 15, 13, 10]),
      whole(mates, [38, 15, 10, 10]),
    ],
    tablet: (mates) => [
      read("speed", "dial", [0, 0, 9, 9]),
      read("altitude", "altimeter", [9, 0, 8, 9]),
      read("heading", "compass", [17, 0, 7, 9]),
      read("hydrogen", "tank", [24, 0, 3, 9], { title: "Hydrogen" }),
      read("quantum-fuel", "tank", [27, 0, 3, 9], { title: "Quantum" }),
      press(GEAR, "toggle", [0, 9, 5, 4]),
      press(LIGHTS, "toggle", [5, 9, 5, 4]),
      press(DOORS, "button", [10, 9, 5, 4]),
      press(POWER, "toggle", [15, 9, 5, 4]),
      press(QUANTUM, "button", [20, 9, 5, 4]),
      press(MAP, "button", [25, 9, 5, 4]),
      whole("events", [0, 13, 15, 6]),
      whole(mates, [15, 13, 15, 6]),
    ],
    tall: (mates) => [
      read("speed", "dial", [0, 0, 10, 10]),
      read("altitude", "altimeter", [10, 0, 10, 10]),
      read("heading", "heading-tape", [0, 10, 20, 2]),
      read("hull", "bar", [0, 12, 10, 2]),
      read("shields", "bar", [10, 12, 10, 2]),
      read("hydrogen", "bar", [0, 14, 10, 2]),
      read("quantum-fuel", "bar", [10, 14, 10, 2]),
      press(GEAR, "toggle", [0, 16, 5, 3]),
      press(LIGHTS, "toggle", [5, 16, 5, 3]),
      press(QUANTUM, "button", [10, 16, 5, 3]),
      press(POWER, "toggle", [15, 16, 5, 3]),
      whole("events", [0, 19, 10, 9]),
      whole(mates, [10, 19, 10, 9]),
    ],
    phone: () => [
      read("speed", "dial", [0, 0, 7, 7]),
      read("altitude", "number", [7, 0, 5, 3]),
      read("agl", "number", [7, 3, 5, 2], { title: "Ground" }),
      read("g", "number", [7, 5, 5, 2]),
      read("heading", "heading-tape", [0, 7, 12, 2]),
      read("hydrogen", "bar", [0, 9, 6, 2]),
      read("quantum-fuel", "bar", [6, 9, 6, 2]),
      press(GEAR, "toggle", [0, 11, 4, 3]),
      press(LIGHTS, "toggle", [4, 11, 4, 3]),
      press(QUANTUM, "button", [8, 11, 4, 3]),
      whole("events", [0, 14, 12, 8]),
    ],
    sideways: () => [
      read("speed", "dial", [0, 0, 7, 7]),
      read("altitude", "altimeter", [7, 0, 7, 7]),
      read("hydrogen", "bar", [14, 0, 5, 2]),
      read("quantum-fuel", "bar", [19, 0, 5, 2]),
      read("hull", "bar", [14, 2, 5, 2]),
      read("shields", "bar", [19, 2, 5, 2]),
      press(GEAR, "toggle", [14, 4, 5, 3]),
      press(LIGHTS, "toggle", [19, 4, 5, 3]),
      read("heading", "heading-tape", [0, 7, 14, 2]),
      read("place", "words", [14, 7, 10, 2]),
    ],
  },
  combat: {
    wide: (mates) => [
      whole("weapons", [0, 0, 12, 12]),
      whole("ship", [12, 0, 14, 12]),
      group("Speed and G", [26, 0, 22, 12]),
      read("speed", "dial", [27, 1, 10, 10]),
      read("g", "dial", [37, 1, 10, 8]),
      read("boost", "bar", [37, 9, 10, 2]),
      read("decoys", "counter", [0, 12, 6, 4]),
      read("noise", "counter", [6, 12, 6, 4]),
      press(DECOY, "button", [0, 16, 4, 6]),
      press(NOISE, "button", [4, 16, 4, 6]),
      press(EJECT, "guarded", [8, 16, 4, 6]),
      read("place", "words", [0, 22, 12, 3]),
      read("lights", "lamp-grid", [12, 12, 14, 4]),
      whole("events", [12, 16, 14, 9]),
      read("heart", "heart-trace", [26, 12, 11, 4]),
      read("coupled", "lamp", [37, 12, 5, 4]),
      read("mode", "words", [42, 12, 6, 4]),
      whole(mates, [26, 16, 22, 9]),
    ],
    tablet: (mates) => [
      whole("weapons", [0, 0, 9, 9]),
      whole("ship", [9, 0, 12, 9]),
      read("speed", "dial", [21, 0, 9, 9]),
      press(DECOY, "button", [0, 9, 6, 5]),
      press(NOISE, "button", [6, 9, 6, 5]),
      press(EJECT, "guarded", [12, 9, 6, 5]),
      read("decoys", "counter", [18, 9, 6, 3]),
      read("noise", "counter", [24, 9, 6, 3]),
      read("boost", "bar", [18, 12, 12, 2]),
      whole("events", [0, 14, 15, 5]),
      whole(mates, [15, 14, 15, 5]),
    ],
    tall: (mates) => [
      whole("ship", [0, 0, 12, 10]),
      read("speed", "dial", [12, 0, 8, 8]),
      read("mode", "words", [12, 8, 8, 2]),
      whole("weapons", [0, 10, 10, 5]),
      read("decoys", "counter", [10, 10, 5, 3]),
      read("noise", "counter", [15, 10, 5, 3]),
      read("boost", "bar", [10, 13, 10, 2]),
      press(DECOY, "button", [0, 15, 7, 4]),
      press(NOISE, "button", [7, 15, 7, 4]),
      press(EJECT, "guarded", [14, 15, 6, 4]),
      whole("events", [0, 19, 10, 9]),
      whole(mates, [10, 19, 10, 9]),
    ],
    phone: () => [
      whole("ship", [0, 0, 7, 7]),
      read("speed", "number", [7, 0, 5, 3]),
      read("g", "number", [7, 3, 5, 2]),
      read("mode", "words", [7, 5, 5, 2]),
      read("boost", "bar", [0, 7, 12, 2]),
      read("decoys", "counter", [0, 9, 6, 2]),
      read("noise", "counter", [6, 9, 6, 2]),
      press(DECOY, "button", [0, 11, 4, 4]),
      press(NOISE, "button", [4, 11, 4, 4]),
      press(EJECT, "guarded", [8, 11, 4, 4]),
      whole("events", [0, 15, 12, 7]),
    ],
    sideways: () => [
      whole("ship", [0, 0, 8, 9]),
      read("speed", "dial", [8, 0, 6, 6]),
      read("hull", "bar", [14, 0, 5, 2]),
      read("shields", "bar", [19, 0, 5, 2]),
      read("decoys", "counter", [14, 2, 5, 2]),
      read("noise", "counter", [19, 2, 5, 2]),
      read("boost", "bar", [8, 6, 6, 3]),
      press(DECOY, "button", [14, 4, 4, 5]),
      press(NOISE, "button", [18, 4, 3, 5]),
      press(EJECT, "guarded", [21, 4, 3, 5]),
    ],
  },
  foot: {
    wide: (mates) => [
      group("Vitals", [0, 0, 30, 14]),
      read("health", "ring", [1, 1, 9, 9]),
      read("oxygen", "ring", [10, 1, 9, 9]),
      read("heart", "heart-trace", [19, 1, 10, 6]),
      read("body-temperature", "number", [19, 7, 10, 3]),
      read("hunger", "bar", [1, 10, 14, 3]),
      read("thirst", "bar", [15, 10, 14, 3]),
      whole("environment", [30, 0, 9, 9]),
      read("place", "words", [39, 0, 9, 3]),
      read("jurisdiction", "words", [39, 3, 9, 3]),
      read("armistice", "lamp", [39, 6, 9, 3]),
      whole("mission", [30, 9, 18, 5]),
      ...(mates === "mission" ? [whole("events", [0, 14, 30, 11])] : [whole("events", [0, 14, 17, 11]), whole(mates, [17, 14, 13, 11])]),
      read("clock", "clock-face", [30, 14, 9, 8]),
      read("earned", "counter", [39, 14, 9, 4]),
      read("injuries", "number", [39, 18, 9, 4]),
      read("server", "words", [30, 22, 18, 3]),
    ],
    tablet: () => [
      read("health", "ring", [0, 0, 8, 8]),
      read("oxygen", "ring", [8, 0, 8, 8]),
      read("heart", "dial", [16, 0, 8, 8]),
      read("hunger", "tank", [24, 0, 3, 8]),
      read("thirst", "tank", [27, 0, 3, 8]),
      read("place", "words", [0, 8, 10, 3]),
      read("armistice", "lamp", [0, 11, 5, 2]),
      read("air", "lamp", [5, 11, 5, 2]),
      whole("mission", [10, 8, 20, 5]),
      press(TALK, "button", [0, 13, 5, 6], { treatment: "hold" }),
      whole("events", [5, 13, 25, 6]),
    ],
    tall: () => [
      read("health", "ring", [0, 0, 10, 9]),
      read("oxygen", "ring", [10, 0, 10, 9]),
      read("heart", "heart-trace", [0, 9, 20, 4]),
      read("hunger", "bar", [0, 13, 10, 2]),
      read("thirst", "bar", [10, 13, 10, 2]),
      read("place", "words", [0, 15, 13, 2]),
      read("armistice", "lamp", [13, 15, 7, 2]),
      whole("mission", [0, 17, 20, 5]),
      whole("events", [0, 22, 15, 6]),
      press(TALK, "button", [15, 22, 5, 6], { treatment: "hold" }),
    ],
    phone: () => [
      read("health", "ring", [0, 0, 6, 5]),
      read("oxygen", "ring", [6, 0, 6, 5]),
      read("heart", "heart-trace", [0, 5, 12, 3]),
      read("hunger", "bar", [0, 8, 6, 2]),
      read("thirst", "bar", [6, 8, 6, 2]),
      read("place", "words", [0, 10, 7, 2]),
      read("armistice", "lamp", [7, 10, 5, 2]),
      read("contract", "words", [0, 12, 12, 2]),
      whole("events", [0, 14, 8, 8]),
      press(TALK, "button", [8, 14, 4, 8], { treatment: "hold" }),
    ],
    sideways: () => [
      read("health", "ring", [0, 0, 6, 6]),
      read("oxygen", "ring", [6, 0, 6, 6]),
      read("heart", "heart-trace", [12, 0, 12, 4]),
      read("hunger", "bar", [12, 4, 6, 2]),
      read("thirst", "bar", [18, 4, 6, 2]),
      read("place", "words", [0, 6, 12, 3]),
      read("contract", "words", [12, 6, 12, 3]),
    ],
  },
};

const SHAPE: Record<ScreenId, keyof (typeof PARTS)["flight"]> = {
  desktop: "wide",
  ultrawide: "wide",
  tablet: "tablet",
  "tablet-upright": "tall",
  phone: "phone",
  "phone-sideways": "sideways",
};

export const starterRows = (id: Starter["id"], screen: ScreenId, fleet = false): Row[] => PARTS[id][SHAPE[screen]](fleet ? "wingmates" : "mission");

/** One of the starters for a screen, as a layout of the player's own. */
export function starter(id: Starter["id"], screen: ScreenId, o: { name?: string; fleet?: boolean } = {}): CustomLayout {
  const s = STARTERS.find((x) => x.id === id)!;
  const rows = starterRows(id, screen, o.fleet);
  const { cols } = SCREENS[screen];
  // An ultrawide's has the desktop's in the middle of it, with room at both sides to add to.
  const dx = screen === "ultrawide" ? (cols - SCREENS.desktop.cols) / 2 : 0;
  return parseLayout({
    id: newId("l"),
    name: o.name ?? s.name,
    screen,
    cols,
    rows: SCREENS[screen].rows,
    when: s.when,
    parts: rows.map((r) => ({ ...r, x: (r.x as number) + dx })),
  })!;
}
