// Every reading that can be placed on its own (issue 249): what it's called, what sort of
// thing it is, and how it reads right now. How it's drawn is lib/parts/displays.ts's; a
// part is one reading in one display (components/parts/Part.svelte).
//
// The ids are written into people's saved and shared layouts: never rename or reuse one.
import { myOp } from "../command";
import type { PanelCtx } from "../context";
import { climbDial, gDial, modeWord, roundSteps, speedDial, whole, type DialLook } from "../dials";
import { altitude, auec, DASH, heading, niceMax, num, pct, placeText, shardLabel, temp, timeLeft } from "../format";
import { fixed, t, when, whole as grouped, type Key } from "../lang/lang.svelte";
import { currentObjective, objectiveCount } from "../missions";
import { modeOf } from "../mode";
import { driveFrom } from "../quantum";
import { faceList } from "../shields";
import type { Sample } from "../trends.svelte";
import type { Flight, Level, Ship, Vitals } from "../types";
import type { DisplayId } from "./displays";

/** What sort of thing a reading is; it decides which displays can draw it. */
export type Kind =
  | "level" // 0 to 1: hull, fuel, oxygen
  | "scale" // a number on a scale: speed, G
  | "climb" // either side of zero
  | "altitude"
  | "height" // over the ground
  | "heading"
  | "heart"
  | "count" // a whole number: guns ready, kills
  | "figure" // a number read more often than watched: pressure, gravity
  | "temperature"
  | "time" // counting down
  | "clock" // the time of day
  | "state" // on, off or a warning: gear, armistice
  | "text"
  | "faces" // the shield faces
  | "lights"; // the ten warning lights

export type GroupId = "flight" | "ship" | "weapons" | "foot" | "place" | "contracts" | "fleet" | "performance" | "clock";
/** The library's groups, in order. Their names are `part.group.<id>` (`groupName`); `name` is
 *  for the pages not moved to keys yet, and a test should hold the two alike until they are. */
export const GROUPS: { id: GroupId; name: string }[] = [
  { id: "flight", name: "Flight" },
  { id: "ship", name: "Ship" },
  { id: "weapons", name: "Weapons" },
  { id: "foot", name: "On foot" },
  { id: "place", name: "Location & server" },
  { id: "contracts", name: "Contracts & session" },
  { id: "fleet", name: "Fleet" },
  { id: "performance", name: "Performance" },
  { id: "clock", name: "Clock" },
];
/** A group's name in the language on show. */
export const groupName = (id: GroupId): string => t(`part.group.${id}`);

/** A lamp: dark, lit because the thing is on, or a warning light's levels. */
export type Lamp = Level | "lit";

export type Tone = "" | "accent" | "data" | "good" | "warn" | "bad" | "nav" | "muted";

/** How a reading reads right now: everything a display needs to draw it. */
export interface Look {
  /** Where an instrument points; null when the game doesn't say. */
  value: number | null;
  /** As a person reads it. */
  text: string;
  /** Where the text is a number: the number by itself as it's written ("1,399", "37.0",
   * "12:59"), and what's written after it ("%", "°C", "k", a clock's "PM"). Displays made of
   * digits draw these. Nothing looks for a number in `text`: another language writes its
   * thousands and its decimals its own way. Left out where the text is words. */
  digits?: string;
  after?: string;
  /** The number with no thousands marks ("1399"), where it has any: for digits that roll. */
  plain?: string;
  unit?: string;
  tone?: Tone;
  /** A plain line under it ("Descending"). */
  sub?: string;
  /** The scale and words of a dial, and of anything else drawn along a scale. */
  dial?: DialLook;
  /** Out of how many it is, where that's a few. */
  of?: number;
  /** A state's lamp. */
  level?: Lamp;
}

/** What a reading says, in the forms a display may need. */
export type Said = Pick<Look, "text" | "digits" | "after" | "plain">;

export interface Reading {
  /** Its name in English, for the pages not moved to keys yet (a test should hold it to
   * `reading.<id>.name` until they are): new code uses `readingName`. */
  name: string;
  group: GroupId;
  kind: Kind;
  /** What it can't be read without: a ship, or the game's telemetry (not its log alone). */
  needs?: "ship" | "stream";
  /** Its words say what it is by themselves ("Landed", "Flying"). */
  speaks?: true;
  /** Displays that suit this one and not every reading of its kind. */
  also?: DisplayId[];
  /** The longest it usually reads, in the language on show: displays keep this much room,
   * so nothing resizes. */
  longest: () => Said;
  read: (ctx: PanelCtx) => Look;
  /** Its history (lib/trends), where one is kept. */
  history?: { pick: (s: Sample, ctx: PanelCtx) => number | null; format: (v: number) => string; zero?: boolean };
}

const NOTHING: Look = { value: null, text: DASH };

type Def = Omit<Reading, "read" | "needs">;
const ofShip = (d: Def, read: (s: Ship, f: Flight, ctx: PanelCtx) => Look): Reading => ({
  ...d,
  needs: "ship",
  read: (ctx) => (ctx.ship ? read(ctx.ship, ctx.ship.flight, ctx) : NOTHING),
});
const ofBody = (d: Def, read: (v: Vitals, ctx: PanelCtx) => Look): Reading => ({
  ...d,
  needs: "stream",
  read: (ctx) => (ctx.snap.vitals ? read(ctx.snap.vitals, ctx) : NOTHING),
});

const dialed = (d: DialLook): Look => ({ value: d.value, text: d.display, unit: d.unit, tone: d.tone, sub: d.sub, dial: d });
/** A look just made whose text is a number with no thousands marks (`num`, a time): its
 * digits are its text. */
const figures = (l: Look): Look => {
  if (l.text !== DASH) l.digits = l.text;
  return l;
};
/** A whole number as it's written, and without its thousands marks. */
const counted = (n: number): Said => {
  const text = grouped(n);
  return { text, digits: text, plain: String(n) };
};

const DIALS = ["accent", "data", "good", "warn", "bad", "nav"] as const;
const dialTone = (tone: Tone | undefined): DialLook["tone"] => DIALS.find((x) => x === tone) ?? "accent";
/** A scale's number: two decimals at most, and none it doesn't need. */
const trim = (v: number) => {
  const n = +v.toFixed(2);
  return fixed(n, String(n).split(".")[1]?.length ?? 0).replace("-", "\u2212");
};
/** The same look with a scale to draw it along. */
const along = (l: Look, max: number, o: { min?: number; labels?: number; alarm?: number; unit?: string; display?: string; value?: number | null } = {}): Look => ({
  ...l,
  dial: {
    value: o.value !== undefined ? o.value : l.value, min: o.min, max, labels: o.labels ?? roundSteps(max - (o.min ?? 0)), tick: trim, alarm: o.alarm,
    display: o.display ?? l.text, unit: o.unit ?? l.unit ?? "", tone: dialTone(l.tone),
  },
});
/** A temperature's number as `temp` writes it, by itself: a gauge and a row of digits have
 * a place of their own for its sign. */
const degreesOf = (v: number) => fixed(v, v <= -100 || v >= 100 ? 0 : 1);
const hot = (v: number | null | undefined, tone: Tone = ""): Look => (v == null ? { value: null, text: temp(v), tone } : { value: v, text: temp(v), digits: degreesOf(v), after: "°C", tone });
const degrees = (v: number | null | undefined, min: number, max: number, tone: Tone = ""): Look => {
  const said = hot(v, tone);
  const l = along(said, max, { min, labels: 4, display: said.digits ?? said.text, unit: v == null ? "" : "°C" });
  return tone ? l : { ...l, dial: { ...l.dial!, tone: "data" } };
};
/** The last hour before something: full until then, empty when it's here. `unit`: the word
 * after the time while it still counts down. */
const lastHour = (l: Look, ms: number, unit: string): Look => along(l, 60, { labels: 4, value: Math.max(0, Math.min(60, ms / 60_000)), unit });

/** What a gauge draws for a reading: its own scale, or a level's hundred. Null for one with
 * none (a name, an on or off). */
export function gaugeOf(kind: Kind, l: Look): DialLook | null {
  if (l.dial) return l.dial;
  if (kind !== "level") return null;
  const v = l.value;
  return { value: v == null ? null : v * 100, max: 100, labels: 4, tick: whole, display: l.digits ?? l.text, unit: v == null ? "" : t("unit.percent"), tone: dialTone(l.tone) };
}
/** How far along its scale a reading is, 0 to 1. */
export const along01 = (d: DialLook, v = d.value): number | null => (v == null ? null : Math.max(0, Math.min(1, (v - (d.min ?? 0)) / (d.max - (d.min ?? 0) || 1))));

/** A level, colored as every health meter on the page: amber under half, red under a
 * quarter; fuel lasts longer (`low`): amber under a quarter, red under a tenth. */
export function levelLook(v: number | null | undefined, how: "health" | "fuel" | "plain" = "health"): Look {
  if (v == null || !Number.isFinite(v)) return { value: null, text: DASH, tone: "muted" };
  const x = Math.max(0, Math.min(1, v));
  const [warn, bad] = how === "fuel" ? [0.25, 0.1] : [0.5, 0.25];
  return { value: x, text: pct(x), digits: String(Math.round(x * 100)), after: "%", tone: how === "plain" ? "accent" : x < bad ? "bad" : x < warn ? "warn" : "good" };
}

const figure = (v: number | null | undefined, digits: number, unit: string, warn = false): Look =>
  figures({
    value: v ?? null,
    text: num(v, digits),
    unit: v == null ? "" : unit,
    tone: warn ? "warn" : "",
  });

/** A number with a dial of its own. */
function scaled(v: number | null | undefined, max: number, o: { digits?: number; unit?: string; tone?: DialLook["tone"]; alarm?: number; labels?: number }): Look {
  return figures(
    dialed({
      value: v ?? null,
      max,
      labels: o.labels ?? roundSteps(max),
      tick: whole,
      display: num(v, o.digits ?? 0),
      unit: o.unit ?? "",
      tone: o.tone ?? "accent",
      alarm: o.alarm,
    }),
  );
}

const count = (n: number | null | undefined, tone: Tone = ""): Look => (n == null ? { value: null, text: DASH, tone } : { value: n, ...counted(n), tone });

const words = (s: string | null | undefined, tone: Tone = ""): Look => ({ value: null, text: s || DASH, tone: s ? tone : "muted" });

/** A yes-or-no: what it says each way, and its lamp when on. Unknown is dark, and says so. */
function state(on: boolean | null | undefined, yes: Key, no: Key, lit: Lamp = "lit", unlit: Lamp = "off"): Look {
  const level: Lamp = on == null ? "off" : on ? lit : unlit;
  return { value: on == null ? null : Number(on), text: on == null ? DASH : t(on ? yes : no), level, tone: toneOf(level) };
}
export const toneOf = (l: Lamp): Tone => (l === "off" ? "muted" : l === "lit" || l === "nominal" ? "good" : l.startsWith("major") ? "bad" : "warn");

/** "20:45" or "8:45 PM", as the language writes it (this device, while nobody has chosen one). */
const CLOCK = { hour: "numeric", minute: "2-digit" } as const;
const CLOCK_UTC = { ...CLOCK, timeZone: "UTC" } as const;
function timeOfDay(now: number, zone?: "UTC"): Look {
  const d = new Date(now);
  const [h, m, s] = zone ? [d.getUTCHours(), d.getUTCMinutes(), d.getUTCSeconds()] : [d.getHours(), d.getMinutes(), d.getSeconds()];
  const text = when(d, zone ? CLOCK_UTC : CLOCK);
  return { value: h * 3600 + m * 60 + s, text, ...timeDigits(text, h, m) };
}
/** A time's digits where they are in its text ("8:45" of "8:45 PM"), and what's left of it.
 * The hour and the minute are written out from the time itself, each way a clock writes
 * them, and looked for whole, so no number is ever read out of the text. A language that
 * writes a time some other way gets none, and its clock is drawn as words. */
function timeDigits(text: string, h: number, m: number): Pick<Look, "digits" | "after"> {
  const mm = String(m).padStart(2, "0");
  for (const hour of [h, h % 12 || 12]) {
    for (const hh of [String(hour).padStart(2, "0"), String(hour)]) {
      for (const mark of [":", "."]) {
        const digits = hh + mark + mm;
        const at = text.indexOf(digits);
        if (at < 0) continue;
        const after = (text.slice(0, at) + text.slice(at + digits.length)).trim();
        return after ? { digits, after } : { digits };
      }
    }
  }
  return {};
}

/** aUEC as `auec` writes it, with its number apart: 9,850 · 45.2k · 1.24M. */
function earned(n: number): Said {
  const text = auec(n);
  const a = Math.abs(n);
  if (a < 10_000) return { text, digits: text, plain: String(n) };
  return a < 1_000_000 ? { text, digits: fixed(n / 1000, a < 100_000 ? 1 : 0), after: "k" } : { text, digits: fixed(n / 1_000_000, a < 10_000_000 ? 2 : 1), after: "M" };
}

// -- the room a reading keeps (`longest`), from the language's own words and numbers
const asCount = (n: number) => (): Said => counted(n);
const asFigure = (v: number, digits: number) => (): Said => figures({ value: v, text: fixed(v, digits) });
const asWords = (key: Key) => (): Said => ({ text: t(key) });
/** Digits that are the same in every language: "10/10", "0:00:00". */
const asIs = (text: string) => (): Said => ({ text, digits: text });
const FULL = (): Said => levelLook(1);
/** The longest of a state's words. */
const longer =
  (...keys: Key[]) =>
  (): Said => ({ text: keys.map((k) => t(k)).reduce((a, b) => (b.length > a.length ? b : a)) });
const ON: Key = "power.on";
const OFF: Key = "power.off";
const YES: Key = "part.yes";
const NO: Key = "part.no";

const speedText = (v: number) => grouped(Math.round(v));
export const speedUnit = (ctx: PanelCtx) => t(`unit.${ctx.prefs.speedUnit}`);
const kmhOf = (ctx: PanelCtx) => (ctx.prefs.speedUnit === "kmh" ? 3.6 : 1);
const cm = (ctx: PanelCtx, type: string) => ctx.snap.weapons?.countermeasures.find((c) => c.type === type)?.count;
const loc = (ctx: PanelCtx) => ctx.snap.location ?? null;
const tracked = (ctx: PanelCtx) => ctx.snap.missions?.[0] ?? null;
const roster = (ctx: PanelCtx) => (ctx.wing ? Object.values(ctx.wing.roster) : null);
const nextOp = (ctx: PanelCtx) => (ctx.wing?.me ? (myOp(ctx.wing.ops, ctx.wing.me.id, ctx.now) ?? null) : null);

/** A wide time of day: 12:59 in the afternoon, here and in UTC. */
const WIDE_TIME = new Date(2000, 0, 1, 12, 59).getTime();
const WIDE_TIME_UTC = Date.UTC(2000, 0, 1, 12, 59);

const READINGS_ = {
  // -- Flight
  speed: {
    ...ofShip({ name: "Speed", group: "flight", kind: "scale", longest: asCount(1399) }, (s, f, ctx) => {
      const l = dialed(speedDial(s, ctx.trends.peakSpeed, ctx.prefs.speedUnit));
      // In a jump: the time left, which is digits, or the letters QT.
      if (f.quantum) return f.qt_eta == null ? l : figures(l);
      // The dial prints its unit in capitals, as an instrument does; a number doesn't.
      l.unit = speedUnit(ctx);
      if (f.speed == null) return l;
      // (Rounded as `speedIn` rounds it.)
      const v = f.speed * kmhOf(ctx);
      l.digits = l.text;
      l.plain = String(Math.round(Math.abs(v) < 0.5 ? 0 : v));
      return l;
    }),
    history: { pick: (s, ctx) => (s.speed == null ? null : s.speed * kmhOf(ctx)), format: speedText },
  },
  altitude: {
    ...ofShip({ name: "Altitude", group: "flight", kind: "altitude", longest: asCount(9999) }, (_, f) => {
      const a = altitude(f.alt);
      if (f.alt == null) return { value: f.alt, text: a.value, unit: a.unit };
      // (Kilometers from 10 km up, as `altitude` writes them, have no thousands.)
      return Math.abs(f.alt) >= 10_000 ? { value: f.alt, text: a.value, digits: a.value, unit: a.unit } : { value: f.alt, text: a.value, digits: a.value, plain: String(Math.round(f.alt)), unit: a.unit };
    }),
    history: { pick: (s) => s.alt, format: (v) => (Math.abs(v) >= 10_000 ? t("gauge.thousands", { n: fixed(v / 1000, 1) }) : speedText(v)), zero: false },
  },
  agl: ofShip({ name: "Height above ground", group: "flight", kind: "height", longest: asCount(9999) }, (_, f) =>
    along(f.radar_alt == null ? NOTHING : { value: f.radar_alt, ...counted(Math.round(f.radar_alt)), unit: t("unit.m"), tone: f.radar_alt < 50 ? "warn" : "" }, niceMax(f.radar_alt ?? 0, 1000)),
  ),
  climb: ofShip({ name: "Climb rate", group: "flight", kind: "climb", longest: asIs("−500") }, (_, f) => figures(dialed(climbDial(f)))),
  g: {
    ...ofShip({ name: "G-force", group: "flight", kind: "scale", longest: asFigure(12, 1) }, (_, f) => figures(dialed(gDial(f)))),
    history: { pick: (s) => s.g, format: (v) => fixed(v, 1) },
  },
  heading: ofShip({ name: "Heading", group: "flight", kind: "heading", longest: () => ({ text: "000°", digits: "000", after: "°" }) }, (_, f) => {
    if (f.heading == null) return { value: null, text: DASH, sub: f.alt == null ? t("heading.deep_space") : t("heading.none") };
    const digits = heading(f.heading);
    return { value: f.heading, text: `${digits}°`, digits, after: "°" };
  }),
  mode: ofShip({ name: "Master mode", group: "flight", kind: "text", also: ["badge"], longest: longer("flight.dial.quantum", "flight.dial.stealth") }, (s, f) => {
    // (Its color goes by the mode, not by the word shown for it.)
    const m = modeOf(s);
    const text = f.quantum ? t("flight.dial.quantum") : m ? modeWord(m) : s.powered === false ? t("flight.dial.off") : null;
    return words(text, f.quantum || m === "NAV" ? "nav" : m ? "accent" : "muted");
  }),
  quantum: ofShip(
    {
      name: "Quantum drive",
      group: "flight",
      kind: "text",
      longest: () => {
        const calibrating = t("quantum.text.calibrating", { percent: pct(1) });
        const spooling = t("quantum.text.spooling", { percent: pct(1) });
        return { text: spooling.length > calibrating.length ? spooling : calibrating };
      },
    },
    (s, f) => {
      // Sitting ready says nothing of itself: 5.0's spool is full, or the drive's light is lit.
      const ready = f.qt_spool === 1 || s.lights.qdrv === "nominal";
      return words(driveFrom(f)?.text ?? (ready ? t("reading.quantum.ready") : null), "nav");
    },
  ),
  atmosphere: ofShip({ name: "Atmosphere", group: "flight", kind: "figure", longest: asFigure(0, 2) }, (_, f) =>
    along(f.atmo_density != null && f.atmo_density < 0.005 ? { value: 0, text: t("flight.atmo.vacuum") } : figure(f.atmo_density, 2, t("unit.kgm3")), niceMax(f.atmo_density ?? 0, 2)),
  ),
  coupled: ofShip({ name: "Coupled flight", group: "flight", kind: "state", speaks: true, longest: longer("flight.chip.coupled", "flight.chip.decoupled") }, (_, f) =>
    state(f.coupled, "flight.chip.coupled", "flight.chip.decoupled", "lit", "minor"),
  ),
  gsafe: ofShip({ name: "G-safe", group: "flight", kind: "state", longest: longer(ON, OFF) }, (_, f) => state(f.g_safe, ON, OFF, "lit", "minor")),
  cruise: ofShip({ name: "Cruise", group: "flight", kind: "state", longest: longer(ON, OFF) }, (_, f) => state(f.cruise, ON, OFF)),
  landed: ofShip({ name: "Landed or flying", group: "flight", kind: "state", speaks: true, longest: longer("ship.flight.landed", "ship.flight.flying") }, (s) =>
    state(s.landed, "ship.flight.landed", "ship.flight.flying"),
  ),

  // -- Ship
  ship: ofShip({ name: "Ship", group: "ship", kind: "text", longest: asWords("part.sample.ship") }, (s) => words(s.model)),
  hull: ofShip({ name: "Hull", group: "ship", kind: "level", longest: FULL }, (s) => levelLook(s.hull)),
  // Where the game says each face and no total, their average, as a pilot would judge it.
  shields: ofShip({ name: "Shields", group: "ship", kind: "level", longest: FULL }, (s) => {
    const faces = faceList(s.shields.faces);
    const all = s.shields.level ?? (faces.length ? faces.reduce((n, f) => n + f.level, 0) / faces.length : null);
    if (all != null) return levelLook(all);
    // 4.x says only whether they're up.
    return { value: null, text: s.shields.powered ? t("reading.shields.up") : s.shields.powered === false ? t("reading.shields.down") : DASH, tone: s.shields.powered ? "good" : "muted" };
  }),
  "shield-faces": ofShip({ name: "Shield faces", group: "ship", kind: "faces", longest: FULL }, () => ({ value: null, text: "" })),
  lights: ofShip({ name: "Warning lights", group: "ship", kind: "lights", longest: asWords("warn.code.qdrv") }, () => ({ value: null, text: "" })),
  hydrogen: ofShip({ name: "Hydrogen fuel", group: "ship", kind: "level", longest: FULL }, (_, f) => levelLook(f.h2_fuel, "fuel")),
  "quantum-fuel": ofShip({ name: "Quantum fuel", group: "ship", kind: "level", longest: FULL }, (_, f) => levelLook(f.qt_fuel, "fuel")),
  boost: ofShip({ name: "Boost", group: "ship", kind: "level", longest: FULL }, (_, f) => {
    const l = levelLook(f.boost_reserve, "plain");
    return f.boost_critical ? { ...l, tone: "bad" } : l;
  }),
  power: ofShip({ name: "Power", group: "ship", kind: "state", longest: longer(ON, OFF) }, (s) => state(s.powered, ON, OFF)),
  engines: ofShip({ name: "Engines", group: "ship", kind: "state", longest: longer(ON, OFF) }, (s) => state(s.power.engines, ON, OFF)),
  gear: ofShip({ name: "Landing gear", group: "ship", kind: "state", longest: longer("reading.gear.deployed", "reading.gear.deploying", "reading.gear.retracted", "reading.gear.retracting") }, (s) => {
    if (!s.gear) return state(null, ON, OFF);
    const moving = s.gear === "deploying" || s.gear === "retracting";
    const level: Lamp = moving ? "minor" : s.gear === "deployed" ? "lit" : "off";
    // Down, Lowering, Up, Raising.
    return { value: s.gear === "deployed" ? 1 : 0, text: t(`reading.gear.${s.gear}`), level, tone: toneOf(level) };
  }),
  headlights: ofShip({ name: "Headlights", group: "ship", kind: "state", longest: longer(ON, OFF) }, (s) => state(s.exterior_lights, ON, OFF)),
  doors: ofShip({ name: "Doors", group: "ship", kind: "state", longest: longer("reading.doors.open", "reading.doors.closed") }, (s) => state(s.doors_open, "reading.doors.open", "reading.doors.closed", "minor")),

  // -- Weapons
  guns: ofShip({ name: "Guns ready", group: "weapons", kind: "count", also: ["pips"], longest: asIs("10/10") }, (_s, _f, ctx) => {
    const guns = ctx.snap.weapons?.guns;
    if (!guns) return NOTHING;
    const ready = guns.filter((g) => g.ready).length;
    const text = `${ready}/${guns.length}`;
    return { value: ready, of: guns.length, text, digits: text, tone: guns.length && ready < guns.length ? "warn" : "" };
  }),
  "weapon-group": ofShip({ name: "Weapon group", group: "weapons", kind: "text", also: ["badge"], longest: () => ({ text: t("weapons.group", { n: 2 }) }) }, (_s, _f, ctx) => {
    const w = ctx.snap.weapons;
    return words(w?.group == null ? null : (w.group_name ?? t("weapons.group", { n: w.group + 1 })));
  }),
  gimbals: ofShip({ name: "Gimbals", group: "weapons", kind: "state", longest: longer("reading.gimbals.locked", "reading.gimbals.free") }, (_s, _f, ctx) =>
    state(ctx.snap.weapons?.gimbals_locked, "reading.gimbals.locked", "reading.gimbals.free"),
  ),
  decoys: ofShip({ name: "Decoys", group: "weapons", kind: "count", longest: asCount(99) }, (_s, _f, ctx) => count(cm(ctx, "decoy"), cm(ctx, "decoy") === 0 ? "bad" : "")),
  noise: ofShip({ name: "Noise", group: "weapons", kind: "count", longest: asCount(99) }, (_s, _f, ctx) => count(cm(ctx, "noise"), cm(ctx, "noise") === 0 ? "bad" : "")),

  // -- On foot
  health: ofBody({ name: "Health", group: "foot", kind: "level", longest: FULL }, (v) => levelLook(v.health)),
  oxygen: ofBody({ name: "Oxygen", group: "foot", kind: "level", longest: FULL }, (v) => levelLook(v.oxygen)),
  hunger: ofBody({ name: "Hunger", group: "foot", kind: "level", longest: FULL }, (v) => levelLook(v.hunger)),
  thirst: ofBody({ name: "Thirst", group: "foot", kind: "level", longest: FULL }, (v) => levelLook(v.thirst)),
  heart: ofBody({ name: "Heart rate", group: "foot", kind: "heart", longest: asCount(188) }, (v) =>
    scaled(v.heart_rate, 200, { unit: t("unit.bpm"), tone: (v.heart_rate ?? 0) > 150 ? "warn" : "good", alarm: 150 }),
  ),
  "body-temperature": ofBody({ name: "Body temperature", group: "foot", kind: "temperature", longest: () => hot(37) }, (v) => degrees(v.body_temp, 25, 45)),
  injuries: ofBody({ name: "Injuries", group: "foot", kind: "count", longest: asCount(9) }, (v) => count(v.injuries?.length, v.injuries?.length ? "warn" : "")),
  "outside-temperature": ofBody({ name: "Outside temperature", group: "foot", kind: "temperature", longest: () => hot(-100) }, (v) => {
    const out = v.environment.temperature;
    const far = out != null && Math.abs(out) > 100 ? niceMax(Math.abs(out), 200) : 100;
    return degrees(out, -far, far, out != null && (out < -40 || out > 60) ? "warn" : "");
  }),
  gravity: ofBody({ name: "Gravity", group: "foot", kind: "figure", longest: asFigure(1, 2) }, (v) => along(figure(v.gravity, 2, t("unit.g")), niceMax(v.gravity ?? 0, 2))),
  pressure: ofBody({ name: "Pressure", group: "foot", kind: "figure", longest: asFigure(0, 2) }, (v) =>
    along(v.pressure != null && v.pressure < 0.01 ? { value: 0, text: t("env.vacuum"), tone: "warn" } : figure(v.pressure, 2, t("unit.atm")), niceMax(v.pressure ?? 0, 2)),
  ),
  radiation: ofBody({ name: "Radiation", group: "foot", kind: "figure", longest: asFigure(0, 2) }, (v) => along(figure(v.environment.radiation, 2, "", !!v.environment.radiation), niceMax(v.environment.radiation ?? 0, 10))),
  air: ofBody({ name: "Air", group: "foot", kind: "state", longest: longer("reading.air.yes", "reading.air.no") }, (v) => state(v.environment.breathable, "reading.air.yes", "reading.air.no", "lit", "major")),

  // -- Location & server (Game.log)
  place: {
    name: "Where you are",
    group: "place",
    kind: "text",
    longest: () => ({ text: t("place.landing.flying", { place: t("part.sample.place") }) }),
    read: (ctx) =>
      words(
        placeText(loc(ctx), {
          locomotion: ctx.snap.status?.locomotion,
          landed: ctx.ship?.landed,
          quantum: ctx.ship?.flight.quantum,
        }),
      ),
  },
  system: { name: "Star system", group: "place", kind: "text", also: ["badge"], longest: asWords("part.sample.system"), read: (ctx) => words(loc(ctx)?.system) },
  jurisdiction: { name: "Jurisdiction", group: "place", kind: "text", also: ["badge"], longest: asWords("part.sample.jurisdiction"), read: (ctx) => words(loc(ctx)?.jurisdiction) },
  route: {
    name: "Quantum route",
    group: "place",
    kind: "text",
    longest: () => ({ text: t("reading.route.named", { destination: t("part.sample.place"), state: "en_route" }) }),
    read: (ctx) => {
      const r = loc(ctx)?.route;
      if (!r) return words(t("reading.route.none"), "muted");
      // "Everus Harbor · en route", "Not named yet · plotted".
      return words(r.destination == null ? t("reading.route.unnamed", { state: r.state }) : t("reading.route.named", { destination: r.destination, state: r.state }), r.state === "blocked" ? "bad" : "nav");
    },
  },
  server: { name: "Server", group: "place", kind: "text", longest: () => ({ text: "use1b · 150" }), read: (ctx) => words(shardLabel(loc(ctx)?.shard)) },
  armistice: { name: "Armistice", group: "place", kind: "state", longest: longer("reading.armistice.yes", "reading.armistice.no"), read: (ctx) => state(loc(ctx)?.armistice, "reading.armistice.yes", "reading.armistice.no") },
  crimestat: {
    name: "CrimeStat",
    group: "place",
    kind: "count",
    also: ["stars"],
    longest: asCount(5),
    read: (ctx) => ({ ...count(loc(ctx)?.crime_stat, loc(ctx)?.crime_stat ? "bad" : ""), of: 5 }),
  },
  monitored: { name: "Monitored space", group: "place", kind: "state", longest: longer(YES, NO), read: (ctx) => state(loc(ctx)?.monitored, YES, NO, "lit", "minor") },
  comms: { name: "Comm array", group: "place", kind: "state", longest: longer("reading.comms.up", "reading.comms.down"), read: (ctx) => state(loc(ctx)?.comms, "reading.comms.up", "reading.comms.down", "lit", "minor") },
  restricted: { name: "Restricted area", group: "place", kind: "state", longest: longer(YES, NO), read: (ctx) => state(loc(ctx)?.restricted, YES, NO, "major") },

  // -- Contracts & session (Game.log)
  contract: {
    name: "Contract",
    group: "contracts",
    kind: "text",
    longest: asWords("part.sample.contract"),
    read: (ctx) => words(tracked(ctx)?.title ?? (tracked(ctx) ? t("reading.contract.unnamed") : t("reading.contract.none")), tracked(ctx) ? "" : "muted"),
  },
  objective: {
    name: "Objective",
    group: "contracts",
    kind: "text",
    longest: asWords("part.sample.contract"),
    read: (ctx) => {
      const m = tracked(ctx);
      return words(m ? currentObjective(m)?.text : null);
    },
  },
  "objectives-done": {
    name: "Objectives done",
    group: "contracts",
    kind: "count",
    also: ["pips"],
    longest: asIs("10/10"),
    read: (ctx) => {
      const m = tracked(ctx);
      const c = m ? objectiveCount(m) : null;
      if (!c) return NOTHING;
      const text = `${c.done}/${c.total}`;
      return { value: c.done, of: c.total, text, digits: text };
    },
  },
  "contract-time": {
    name: "Contract time left",
    group: "contracts",
    kind: "time",
    longest: asIs("0:00:00"),
    read: (ctx) => {
      const at = tracked(ctx)?.ends_at;
      if (at == null) return NOTHING;
      const left = at - ctx.now;
      const l: Look = { value: left / 1000, text: timeLeft(at, ctx.now), tone: left < 60_000 ? "bad" : left < 300_000 ? "warn" : "" };
      // (Past its end it says so in words.)
      return left > 0 ? lastHour(figures(l), left, t("reading.contract_time.unit")) : lastHour(l, left, "");
    },
  },
  earned: {
    name: "Earned this session",
    group: "contracts",
    kind: "count",
    longest: () => earned(1_240_000),
    read: (ctx) => (ctx.snap.session ? { value: ctx.snap.session.earned, ...earned(ctx.snap.session.earned), unit: "aUEC" } : NOTHING),
  },
  "contracts-done": { name: "Contracts done", group: "contracts", kind: "count", longest: asCount(99), read: (ctx) => count(ctx.snap.session?.contracts) },
  kills: { name: "Kills", group: "contracts", kind: "count", longest: asCount(99), read: (ctx) => count(ctx.snap.session?.kills) },
  deaths: { name: "Deaths", group: "contracts", kind: "count", longest: asCount(99), read: (ctx) => count(ctx.snap.session?.deaths) },

  // -- Fleet (relayed from the hub)
  "fleet-playing": {
    name: "Members playing",
    group: "fleet",
    kind: "count",
    longest: asCount(99),
    read: (ctx) => count(roster(ctx)?.filter((m) => m.presence === "live").length),
  },
  "next-op": {
    name: "Your next op",
    group: "fleet",
    kind: "text",
    longest: asWords("part.sample.op"),
    read: (ctx) => words(nextOp(ctx)?.title ?? (ctx.wing ? t("reading.next_op.none") : null), nextOp(ctx) ? "" : "muted"),
  },
  "next-op-time": {
    name: "Your next op starts",
    group: "fleet",
    kind: "time",
    longest: asIs("00:00:00"),
    read: (ctx) => {
      const o = nextOp(ctx);
      if (!o || o.state === "ended") return NOTHING;
      if (o.state === "live") return lastHour({ value: 0, text: t("reading.next_op_time.live"), tone: "good" }, 0, "");
      const left = o.starts_at - ctx.now;
      if (left <= 0) return lastHour({ value: left / 1000, text: t("reading.next_op_time.due") }, left, "");
      return lastHour(figures({ value: left / 1000, text: timeLeft(o.starts_at, ctx.now) }), left, t("reading.next_op_time.unit"));
    },
  },

  // -- Performance (5.0, with Game Telemetry Debug Info on)
  fps: { name: "FPS", group: "performance", kind: "scale", needs: "stream", longest: asCount(144), read: (ctx) => scaled(ctx.snap.performance?.fps, niceMax(ctx.snap.performance?.fps ?? 0, 120), {}) },
  ping: {
    name: "Ping",
    group: "performance",
    kind: "scale",
    needs: "stream",
    longest: asCount(250),
    read: (ctx) => scaled(ctx.snap.performance?.ping, niceMax(ctx.snap.performance?.ping ?? 0, 200), { unit: t("unit.millis"), tone: (ctx.snap.performance?.ping ?? 0) > 200 ? "warn" : "accent" }),
  },
  "server-fps": {
    name: "Server FPS",
    group: "performance",
    kind: "scale",
    needs: "stream",
    longest: asCount(30),
    read: (ctx) => scaled(ctx.snap.performance?.server_fps, niceMax(ctx.snap.performance?.server_fps ?? 0, 30), { labels: 3, tone: (ctx.snap.performance?.server_fps ?? 99) < 10 ? "warn" : "accent" }),
  },
  "packet-loss": { name: "Packet loss", group: "performance", kind: "figure", needs: "stream", longest: asFigure(10, 1), read: (ctx) => along(figure(ctx.snap.performance?.loss, 1, t("unit.percent"), !!ctx.snap.performance?.loss), niceMax(ctx.snap.performance?.loss ?? 0, 10)) },
  "cpu-time": { name: "CPU time", group: "performance", kind: "figure", needs: "stream", longest: asFigure(99.9, 1), read: (ctx) => along(figure(ctx.snap.performance?.main_ms, 1, t("unit.millis")), niceMax(ctx.snap.performance?.main_ms ?? 0, 40)) },
  "gpu-time": { name: "GPU time", group: "performance", kind: "figure", needs: "stream", longest: asFigure(99.9, 1), read: (ctx) => along(figure(ctx.snap.performance?.gpu_ms, 1, t("unit.millis")), niceMax(ctx.snap.performance?.gpu_ms ?? 0, 40)) },
  "video-memory": {
    name: "Video memory",
    group: "performance",
    kind: "level",
    needs: "stream",
    longest: FULL,
    read: (ctx) => {
      const p = ctx.snap.performance;
      const used = p?.vram_used != null && p.vram_budget ? p.vram_used / p.vram_budget : null;
      const l = levelLook(used, "plain");
      return used != null && used > 0.95 ? { ...l, tone: "warn" } : l;
    },
  },

  // -- Clock: this device's time, in its own 12 or 24 hours. `value`: seconds into the day.
  clock: { name: "Time", group: "clock", kind: "clock", longest: () => timeOfDay(WIDE_TIME), read: (ctx) => timeOfDay(ctx.now) },
  "clock-utc": { name: "Time, UTC", group: "clock", kind: "clock", longest: () => timeOfDay(WIDE_TIME_UTC, "UTC"), read: (ctx) => ({ ...timeOfDay(ctx.now, "UTC"), sub: "UTC" }) },
} satisfies Record<string, Reading>;

export type ReadingId = keyof typeof READINGS_;
export const READINGS: Record<ReadingId, Reading> = READINGS_;
export const READING_IDS = Object.keys(READINGS_) as ReadingId[];
export const isReading = (id: unknown): id is ReadingId => typeof id === "string" && Object.hasOwn(READINGS_, id);

type Under<S extends string> = S extends `${infer A}-${infer B}` ? `${A}_${Under<B>}` : S;
/** An id as it is in a key, which has no hyphens: "quantum-fuel" is `reading.quantum_fuel.name`. */
export const keyOf = <S extends string>(id: S): Under<S> => id.replaceAll("-", "_") as Under<S>;
/** A reading's name in the language on show. */
export const readingName = (id: ReadingId): string => t(`reading.${keyOf(id)}.name`);

/** Why a reading has nothing to show right now; null when it does. */
export type Missing = "not_shared" | "no_telemetry" | "no_ship" | "their_screen" | "no_fleet" | "their_pc" | "your_pc" | "not_sent";

const SHARED_AS: Partial<Record<GroupId, string>> = { flight: "ship", ship: "ship", weapons: "weapons", foot: "vitals", place: "location", contracts: "mission" };
/** What a member has to share for this to say anything. */
const shareOf = (r: Reading): string | undefined => (r === READINGS.earned ? "uec" : r === READINGS.kills || r === READINGS.deaths || r === READINGS["contracts-done"] ? "combat" : SHARED_AS[r.group]);
export function missingWhy(r: Reading, ctx: PanelCtx): Missing | null {
  const share = ctx.shares && shareOf(r);
  if (share && !ctx.shares!.includes(share)) return "not_shared";
  if (r.needs && ctx.snap.status?.log_only) return "no_telemetry";
  if (r.needs === "ship" && !ctx.ship) return "no_ship";
  if (r.group === "fleet" && !ctx.wing) return ctx.who ? "their_screen" : "no_fleet";
  if (r.group === "performance" && !ctx.snap.performance) return ctx.who ? "their_pc" : ctx.shares ? "your_pc" : "not_sent";
  return null;
}

/** The same, as a person would say it. Code that needs to know which asks `missingWhy`. */
export function missing(r: Reading, ctx: PanelCtx): string | null {
  const why = missingWhy(r, ctx);
  return why && t(`missing.${why}`);
}
