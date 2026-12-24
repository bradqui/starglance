import { describe, expect, it } from "vitest";
import type { PanelCtx } from "../context";
import { defaultPrefs } from "../prefs.svelte";
import type { Trends } from "../trends.svelte";
import type { Ship, Snapshot } from "../types";
import { ABOUT } from "./about";
import { sample, SAMPLES } from "../custom/sample";
import { DISPLAYS, displaysFor, GAUGES, INNER_IDS, isDisplay } from "./displays";
import { nearest } from "./glide.svelte";
import { along01, gaugeOf, GROUPS, isReading, levelLook, missing, missingWhy, READING_IDS, READINGS, type ReadingId } from "./readings";

const NOW = 1_800_000_000_000;
const SHIP = {
  id: "a", class: "a", model: "Gladius", manufacturer: "AEGS", type: "spaceship", hull: null, master_mode: null, powered: null,
  shields: { powered: null, level: null, faces: null }, power: {}, lights: {}, gear: null, landed: null, flight: {},
} as unknown as Ship;
const snap = (x: object) => ({ type: "snapshot", v: 1, t: NOW, status: null, ship: null, weapons: null, vitals: null, uec: null, ...x }) as Snapshot;
function ctx(s: object = {}, more: Partial<PanelCtx> = {}): PanelCtx {
  const v = snap(s);
  return { snap: v, ship: v.ship, events: [], trends: { samples: [], peakSpeed: 0 } as unknown as Trends, prefs: defaultPrefs(), compact: false, now: NOW, ...more };
}
const read = (id: ReadingId, s: object, more: Partial<PanelCtx> = {}) => READINGS[id].read(ctx(s, more));
const inShip = (x: object) => ({ ship: { ...SHIP, ...x } });

describe("readings", () => {
  // Saved and shared layouts hold these: a name that goes, or means something else, breaks
  // people's layouts. Add to the lists; never take away.
  it("keep their ids", () => {
    expect(READING_IDS).toMatchSnapshot();
    expect(Object.keys(DISPLAYS)).toMatchSnapshot();
  });
  it("each has a group, a display, and a name of its own", () => {
    for (const id of READING_IDS) {
      expect(GROUPS.some((g) => g.id === READINGS[id].group), id).toBe(true);
      expect(displaysFor(id).length, id).toBeGreaterThan(0);
      for (const d of displaysFor(id)) expect(isDisplay(d)).toBe(true);
    }
    expect(new Set(READING_IDS.map((id) => READINGS[id].name)).size).toBe(READING_IDS.length);
  });
  it("each says in the library what it is, in a sentence or two", () => {
    for (const id of READING_IDS) {
      expect(ABOUT[id], id).toMatch(/^[A-Z].*[.]$/);
      expect(ABOUT[id].length, id).toBeLessThan(140);
      expect(ABOUT[id], id).not.toMatch(/[\u2013\u2014]/);
    }
  });
  it("read without an error, and without inventing anything, when the game says nothing", () => {
    // The game can leave out any field in any build (docs/FIELDS.md).
    const nothing = [
      {},
      { ship: SHIP, weapons: { gimbals_locked: null, guns: [], countermeasures: [] } },
      { vitals: { environment: {} } },
      { location: {}, missions: [], session: null, performance: {} },
      { status: { log_only: true, in_game: true, locomotion: "unknown", seat: null, role: null } },
    ];
    for (const id of READING_IDS) {
      for (const s of nothing) {
        const l = read(id, s);
        expect(l.text, id).not.toMatch(/undefined|NaN|null|Infinity/);
        expect(l.value == null || Number.isFinite(l.value), id).toBe(true);
        if (l.level) expect(l.level, `${id}: unknown is dark`).toBe("off");
      }
    }
  });
  it("whatever is drawn along a scale has one, with the reading on it", () => {
    const along = ["bar", "lights", "steps", "chevrons", "slider", "middle", "tape", "orb", "honeycomb", "dots", "thermometer", "arrow", "ground"];
    for (const id of READING_IDS) {
      if (!displaysFor(id).some((d) => d in GAUGES || along.includes(d))) continue;
      for (const s of SAMPLES) {
        const v = sample(s.id, NOW);
        const l = READINGS[id].read({ ...ctx(), snap: v, ship: v.ship });
        const g = gaugeOf(READINGS[id].kind, l);
        if (!g) {
          expect(l.value, `${id}, ${s.id}: a value and no scale`).toBeNull();
          continue;
        }
        expect(g.max > (g.min ?? 0) && Number.isFinite(g.max) && g.labels > 0, id).toBe(true);
        const at = along01(g);
        expect(at == null || (at >= 0 && at <= 1), id).toBe(true);
        for (const n of [g.min ?? 0, g.max]) expect(g.tick(n), id).not.toMatch(/undefined|NaN/);
      }
    }
  });
  it("what goes inside a gauge is a level", () => {
    for (const id of INNER_IDS) expect(READINGS[id].kind, id).toBe("level");
  });
  it("say why there's nothing to show", () => {
    expect(missing(READINGS.speed, ctx())).toBe("Not in a ship");
    expect(missingWhy(READINGS.speed, ctx())).toBe("no_ship"); // what code asks, whatever the words are
    expect(missing(READINGS.speed, ctx(inShip({})))).toBeNull();
    expect(missing(READINGS.health, ctx({ status: { log_only: true } }))).toBe("No telemetry");
    expect(missing(READINGS.place, ctx({ status: { log_only: true } }))).toBeNull();
    expect(missing(READINGS["next-op"], ctx())).toBe("Not in a fleet");
    expect(missing(READINGS.fps, ctx())).toBe("Not sent by the game");
  });
  it("shields: the game's own figure, else the faces' average, else whether they're up", () => {
    expect(read("shields", inShip({ shields: { powered: true, level: 0.8, faces: [0, 0, 0, 0] } })).text).toBe("80%");
    expect(read("shields", inShip({ shields: { powered: true, level: null, faces: [1, 0.5, 0.5, 0] } }))).toMatchObject({ value: 0.5, text: "50%" });
    expect(read("shields", inShip({ shields: { powered: true, level: null, faces: null } }))).toMatchObject({ value: null, text: "Up" });
  });
  it("lamps: lit when on, dark when off or unknown, a warning where off is one", () => {
    expect(read("gear", inShip({ gear: "deployed" }))).toMatchObject({ level: "lit", text: "Down" });
    expect(read("gear", inShip({ gear: "deploying" })).level).toBe("minor");
    expect(read("coupled", inShip({ flight: { coupled: false } }))).toMatchObject({ level: "minor", text: "Decoupled" });
    expect(read("restricted", { location: { restricted: true } }).level).toBe("major");
    expect(read("comms", { location: { comms: null } })).toMatchObject({ level: "off", text: "—" });
  });
  it("the contract's time runs down to the end", () => {
    const at = (ms: number) => read("contract-time", { missions: [{ title: "x", objectives: [], ends_at: NOW + ms }] });
    expect(at(38 * 60_000)).toMatchObject({ text: "38:00", tone: "" });
    expect(at(30_000).tone).toBe("bad");
    expect(at(-1).text).toBe("Time's up");
  });
  it("speed in the player's unit", () => {
    const prefs = { ...defaultPrefs(), speedUnit: "kmh" as const };
    expect(read("speed", inShip({ flight: { speed: 100 } }), { prefs })).toMatchObject({ text: "360", unit: "km/h" });
  });
  it("fuel is low later than health", () => {
    expect([levelLook(0.3).tone, levelLook(0.3, "fuel").tone, levelLook(0.05, "fuel").tone]).toEqual(["warn", "good", "bad"]);
    expect(levelLook(7).value).toBe(1);
  });
  it("knows its own ids, and nothing a file could smuggle in", () => {
    expect(isReading("speed")).toBe(true);
    for (const x of ["constructor", "__proto__", "toString", "", 3, null]) {
      expect(isReading(x)).toBe(false);
      expect(isDisplay(x)).toBe(false);
    }
  });
});

describe("a compass's hand", () => {
  it("goes the short way round", () => {
    expect(nearest(350, 10)).toBe(370);
    expect(nearest(370, 350)).toBe(350);
    expect(nearest(725, 0)).toBe(720);
  });
});
