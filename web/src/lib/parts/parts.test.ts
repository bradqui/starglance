import { afterEach, describe, expect, it } from "vitest";
import en from "../../lang/en.json";
import fr from "../../lang/fr.json";
import type { PanelCtx } from "../context";
import { showDefault, showWords } from "../lang/lang.svelte";
import { defaultPrefs } from "../prefs.svelte";
import type { Trends } from "../trends.svelte";
import type { Ship, Snapshot } from "../types";
import { aboutReading } from "./about";
import { sample, SAMPLES } from "../custom/sample";
import { displayName, DISPLAYS, displaysFor, GAUGES, INNER_IDS, innerName, isDisplay, type DisplayId } from "./displays";
import { nearest } from "./glide.svelte";
import { along01, gaugeOf, groupName, GROUPS, isReading, keyOf, levelLook, missing, missingWhy, READING_IDS, readingName, READINGS, type ReadingId, type Said } from "./readings";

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
    expect(new Set(READING_IDS.map((id) => readingName(id))).size).toBe(READING_IDS.length);
  });
  it("each says in the library what it is, in a sentence or two", () => {
    for (const id of READING_IDS) {
      expect(aboutReading(id), id).toMatch(/^[A-Z].*[.]$/);
      expect(aboutReading(id).length, id).toBeLessThan(140);
      expect(aboutReading(id), id).not.toMatch(/[\u2013\u2014]/);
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

describe("readings in another language", () => {
  afterEach(showDefault);
  const english = en as Record<string, string>;
  /** Between French thousands: a no-break space, the plain one every typeface of the page
   *  has, in place of the narrow one `Intl` writes (decision 343.1). */
  const THIN = "\u00a0";
  const flying = (flight: object) => inShip({ flight });

  // No table carries words: each is looked up by id, and one without its key would show the key.
  it("have a key for every name", () => {
    const said = (key: string, shown: string) => expect(english[key] && shown, key).toBe(english[key]);
    for (const id of READING_IDS) {
      said(`reading.${keyOf(id)}.name`, readingName(id));
      said(`about.${keyOf(id)}`, aboutReading(id));
    }
    for (const id of Object.keys(DISPLAYS) as DisplayId[]) said(`shown.${keyOf(id)}.name`, displayName(id));
    for (const g of GROUPS) said(`part.group.${g.id}`, groupName(g.id));
    for (const id of INNER_IDS) expect(innerName(id).length, id).toBeLessThanOrEqual(7);
  });
  it("are named and said in the language on show", () => {
    showWords("fr", [fr]);
    expect(readingName("quantum-fuel")).toBe("Carburant quantique");
    expect(displayName("half-dial")).toBe("Demi-cadran");
    expect(missing(READINGS.speed, ctx())).toBe("Hors d’un vaisseau");
    expect(missingWhy(READINGS.speed, ctx())).toBe("no_ship");
    expect(read("gear", inShip({ gear: "deploying" })).text).toBe("En sortie");
    expect(read("route", { location: { route: { destination: "Everus Harbor", state: "blocked" } } }).text).toBe("Everus Harbor\u00a0· obstrué");
    expect(read("route", { location: { route: { destination: null, state: "plotted" } } }).text).toBe("Pas encore nommé\u00a0· tracé");
    expect(READINGS.gear.longest().text).toBe("En rentrée");
    expect(READINGS.place.longest().text).toBe("En vol à Everus Harbor");
  });

  // A row of digits and a rolling counter are given the number itself: "1,234" is
  // "1 234" in French, and "10.5" is "10,5", so neither can be found in the text.
  it("give the number apart from its text, as each language writes it", () => {
    const fast = flying({ speed: 1234.4, alt: 4321.6, radar_alt: 1234.5, g: 10.25 });
    showWords("en", []);
    expect(read("speed", fast)).toMatchObject({ text: "1,234", digits: "1,234", plain: "1234", unit: "m/s" });
    expect(read("altitude", fast)).toMatchObject({ text: "4,322", digits: "4,322", plain: "4322", unit: "m" });
    expect(read("g", fast)).toMatchObject({ text: "10.3", digits: "10.3" });
    expect(READINGS.speed.longest()).toEqual({ text: "1,399", digits: "1,399", plain: "1399" });
    showWords("fr", [fr]);
    expect(read("speed", fast)).toMatchObject({ text: `1${THIN}234`, digits: `1${THIN}234`, plain: "1234" });
    expect(read("agl", fast)).toMatchObject({ text: `1${THIN}235`, plain: "1235" });
    expect(read("g", fast)).toMatchObject({ text: "10,3", digits: "10,3" });
    expect(read("g", fast).plain).toBeUndefined();
    expect(read("altitude", flying({ alt: 123_456 }))).toMatchObject({ text: "123,5", digits: "123,5", unit: "km" });
    expect(read("body-temperature", { vitals: { environment: {}, body_temp: 36.6 } })).toMatchObject({ text: "36,6\u00a0°C", digits: "36,6", after: "°C" }); // (French puts a no-break space before the sign)
    expect(gaugeOf("temperature", read("body-temperature", { vitals: { environment: {}, body_temp: 36.6 } }))).toMatchObject({ display: "36,6", unit: "°C" });
    expect(read("earned", { session: { earned: 9850 } })).toMatchObject({ text: `9${THIN}850`, plain: "9850" });
    expect(read("earned", { session: { earned: 45_200 } })).toMatchObject({ text: "45,2k", digits: "45,2", after: "k" });
    expect(READINGS.speed.longest()).toEqual({ text: `1${THIN}399`, digits: `1${THIN}399`, plain: "1399" });
    expect(gaugeOf("figure", read("gravity", { vitals: { environment: {}, gravity: 0.5 } }))!.tick(0.5)).toBe("0,5");
  });
  it("a level's number and its percent sign", () => {
    expect(levelLook(0.8)).toMatchObject({ text: "80%", digits: "80", after: "%" });
    showWords("fr", [fr]);
    expect(levelLook(0.8)).toMatchObject({ text: "80\u00a0%", digits: "80", after: "%" });
    showDefault();
    expect(gaugeOf("level", levelLook(0.8))).toMatchObject({ value: 80, display: "80", unit: "%" });
    expect(gaugeOf("level", read("shields", inShip({ shields: { powered: true, level: null, faces: null } })))).toMatchObject({ value: null, display: "Up", unit: "" });
  });
  it("words have no digits, and a time has them while it counts", () => {
    expect(read("mode", inShip({ master_mode: "NAV" })).digits).toBeUndefined();
    expect(read("altitude", flying({ alt: null }))).toMatchObject({ text: "SPACE" });
    expect(read("altitude", flying({ alt: null })).digits).toBeUndefined();
    expect(read("speed", flying({ quantum: true, qt_eta: 228 }))).toMatchObject({ text: "3:48", digits: "3:48" });
    expect(read("speed", flying({ quantum: true })).digits).toBeUndefined();
    const left = (ms: number) => read("contract-time", { missions: [{ title: "x", objectives: [], ends_at: NOW + ms }] });
    expect(left(38 * 60_000)).toMatchObject({ digits: "38:00", dial: { unit: "left" } });
    expect(left(-1)).toMatchObject({ text: "Time's up", dial: { unit: "" } });
    expect(left(-1).digits).toBeUndefined();
  });
  it("a clock's digits and its AM or PM, in each language's own hours", () => {
    const at = (h: number, m: number) => READINGS["clock-utc"].read(ctx({}, { now: Date.UTC(2026, 5, 1, h, m) }));
    showWords("en", []);
    expect(at(18, 5)).toMatchObject({ text: "6:05 PM", digits: "6:05", after: "PM", value: 18 * 3600 + 300 });
    expect(at(0, 59)).toMatchObject({ text: "12:59 AM", digits: "12:59", after: "AM" });
    expect(READINGS["clock-utc"].longest()).toMatchObject({ text: "12:59 PM", digits: "12:59" });
    showWords("fr", [fr]);
    expect(at(18, 5)).toMatchObject({ text: "18:05", digits: "18:05" });
    expect(at(18, 5).after).toBeUndefined();
    // (With or without a zero before the nine, as the language has it.)
    expect(at(9, 5).digits).toBe(at(9, 5).text);
    expect(at(9, 5).text).toMatch(/^0?9:05$/);
  });
  it("say the same in digits as in text, whatever the reading", () => {
    // (In English a number's text is its digits with commas between the thousands.)
    showWords("en", []);
    const whole = (l: Said) => (l.plain ?? l.digits) + (l.after ?? "");
    for (const s of SAMPLES) {
      const v = sample(s.id, NOW);
      for (const id of READING_IDS) {
        const r = READINGS[id];
        for (const l of [r.read({ ...ctx(), snap: v, ship: v.ship }), r.longest()]) {
          if (l.digits == null) expect(l.plain ?? l.after, id).toBeUndefined();
          else expect(whole(l), id).toBe(l.text.replaceAll(",", "").replace(r.kind === "clock" ? " " : "", ""));
          if (l.digits != null) expect(l.digits, id).toMatch(/^[-\u2212\d.,:/]+$/);
        }
      }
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
