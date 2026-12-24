// Every reading that can be placed on its own (issue 249): what it's called, what sort of
// thing it is, and how it reads right now. How it's drawn is lib/parts/displays.ts's; a
// part is one reading in one display (components/parts/Part.svelte).
//
// The ids are written into people's saved and shared layouts: never rename or reuse one.
import { myOp } from "../command";
import type { PanelCtx } from "../context";
import { climbDial, gDial, roundSteps, speedDial, whole, type DialLook } from "../dials";
import {
  altitude,
  auec,
  DASH,
  heading,
  niceMax,
  num,
  pct,
  placeText,
  shardLabel,
  temp,
  timeLeft,
} from "../format";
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

/** A lamp: dark, lit because the thing is on, or a warning light's levels. */
export type Lamp = Level | "lit";

export type Tone = "" | "accent" | "data" | "good" | "warn" | "bad" | "nav" | "muted";

/** How a reading reads right now: everything a display needs to draw it. */
export interface Look {
  /** Where an instrument points; null when the game doesn't say. */
  value: number | null;
  /** As a person reads it. */
  text: string;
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

export interface Reading {
  name: string;
  group: GroupId;
  kind: Kind;
  /** What it can't be read without: a ship, or the game's telemetry (not its log alone). */
  needs?: "ship" | "stream";
  /** Its words say what it is by themselves ("Landed", "Flying"). */
  speaks?: true;
  /** Displays that suit this one and not every reading of its kind. */
  also?: DisplayId[];
  /** The longest it usually reads: displays keep this much room, so nothing resizes. */
  longest: string;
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

const DIALS = ["accent", "data", "good", "warn", "bad", "nav"] as const;
const dialTone = (t: Tone | undefined): DialLook["tone"] => DIALS.find((x) => x === t) ?? "accent";
const trim = (v: number) => String(+v.toFixed(2)).replace("-", "\u2212");
/** The same look with a scale to draw it along. */
const along = (l: Look, max: number, o: { min?: number; labels?: number; alarm?: number; unit?: string; display?: string; value?: number | null } = {}): Look => ({
  ...l,
  dial: {
    value: o.value !== undefined ? o.value : l.value, min: o.min, max, labels: o.labels ?? roundSteps(max - (o.min ?? 0)), tick: trim, alarm: o.alarm,
    display: o.display ?? l.text, unit: o.unit ?? l.unit ?? "", tone: dialTone(l.tone),
  },
});
const degrees = (v: number | null | undefined, min: number, max: number, tone: Tone = ""): Look => {
  const text = temp(v);
  const l = along({ value: v ?? null, text, tone }, max, { min, labels: 4, display: text.replace("°C", ""), unit: v == null ? "" : "°C" });
  return tone ? l : { ...l, dial: { ...l.dial!, tone: "data" } };
};
/** The last hour before something: full until then, empty when it's here. */
const lastHour = (l: Look, ms: number, unit: string): Look =>
  along(l, 60, { labels: 4, value: Math.max(0, Math.min(60, ms / 60_000)), unit: /\d/.test(l.text) ? unit : "" });

/** What a gauge draws for a reading: its own scale, or a level's hundred. Null for one with
 * none (a name, an on or off). */
export function gaugeOf(kind: Kind, l: Look): DialLook | null {
  if (l.dial) return l.dial;
  if (kind !== "level") return null;
  const v = l.value;
  return { value: v == null ? null : v * 100, max: 100, labels: 4, tick: whole, display: l.text.replace("%", ""), unit: v == null ? "" : "%", tone: dialTone(l.tone) };
}
/** How far along its scale a reading is, 0 to 1. */
export const along01 = (d: DialLook, v = d.value): number | null => (v == null ? null : Math.max(0, Math.min(1, (v - (d.min ?? 0)) / (d.max - (d.min ?? 0) || 1))));

/** A level, colored as every health meter on the page: amber under half, red under a
 * quarter; fuel lasts longer (`low`): amber under a quarter, red under a tenth. */
export function levelLook(v: number | null | undefined, how: "health" | "fuel" | "plain" = "health"): Look {
  if (v == null || !Number.isFinite(v)) return { value: null, text: DASH, tone: "muted" };
  const x = Math.max(0, Math.min(1, v));
  const [warn, bad] = how === "fuel" ? [0.25, 0.1] : [0.5, 0.25];
  return { value: x, text: pct(x), tone: how === "plain" ? "accent" : x < bad ? "bad" : x < warn ? "warn" : "good" };
}

const figure = (v: number | null | undefined, digits: number, unit: string, warn = false): Look => ({
  value: v ?? null,
  text: num(v, digits),
  unit: v == null ? "" : unit,
  tone: warn ? "warn" : "",
});

/** A number with a dial of its own. */
function scaled(v: number | null | undefined, max: number, o: { digits?: number; unit?: string; tone?: DialLook["tone"]; alarm?: number; labels?: number }): Look {
  return dialed({
    value: v ?? null,
    max,
    labels: o.labels ?? roundSteps(max),
    tick: whole,
    display: num(v, o.digits ?? 0),
    unit: o.unit ?? "",
    tone: o.tone ?? "accent",
    alarm: o.alarm,
  });
}

const count = (n: number | null | undefined, tone: Tone = ""): Look => ({ value: n ?? null, text: n == null ? DASH : n.toLocaleString(), tone });

const words = (s: string | null | undefined, tone: Tone = ""): Look => ({ value: null, text: s || DASH, tone: s ? tone : "muted" });

/** A yes-or-no: what it says each way, and its lamp when on. Unknown is dark, and says so. */
function state(on: boolean | null | undefined, yes: string, no: string, lit: Lamp = "lit", unlit: Lamp = "off"): Look {
  const level: Lamp = on == null ? "off" : on ? lit : unlit;
  return { value: on == null ? null : Number(on), text: on == null ? DASH : on ? yes : no, level, tone: toneOf(level) };
}
export const toneOf = (l: Lamp): Tone => (l === "off" ? "muted" : l === "lit" || l === "nominal" ? "good" : l.startsWith("major") ? "bad" : "warn");

/** "20:45" or "8:45 PM", as this device writes it. */
const CLOCKS = [undefined, "UTC"].map((timeZone) => new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit", timeZone }));
function timeOfDay(now: number, zone?: "UTC"): Look {
  const d = new Date(now);
  const s = zone ? [d.getUTCHours(), d.getUTCMinutes(), d.getUTCSeconds()] : [d.getHours(), d.getMinutes(), d.getSeconds()];
  return { value: s[0] * 3600 + s[1] * 60 + s[2], text: CLOCKS[zone ? 1 : 0].format(d) };
}

const MOVING: Record<string, string> = { deployed: "Down", deploying: "Lowering", retracted: "Up", retracting: "Raising" };

const speedText = (v: number) => Math.round(v).toLocaleString();
export const speedUnit = (ctx: PanelCtx) => (ctx.prefs.speedUnit === "kmh" ? "km/h" : "m/s");
const kmhOf = (ctx: PanelCtx) => (ctx.prefs.speedUnit === "kmh" ? 3.6 : 1);
const cm = (ctx: PanelCtx, type: string) => ctx.snap.weapons?.countermeasures.find((c) => c.type === type)?.count;
const loc = (ctx: PanelCtx) => ctx.snap.location ?? null;
const tracked = (ctx: PanelCtx) => ctx.snap.missions?.[0] ?? null;
const roster = (ctx: PanelCtx) => (ctx.wing ? Object.values(ctx.wing.roster) : null);
const nextOp = (ctx: PanelCtx) => (ctx.wing?.me ? (myOp(ctx.wing.ops, ctx.wing.me.id, ctx.now) ?? null) : null);
const ROUTE = { plotted: "plotted", en_route: "en route", arrived: "arrived", blocked: "obstructed" };

const READINGS_ = {
  // -- Flight
  speed: {
    ...ofShip({ name: "Speed", group: "flight", kind: "scale", longest: "1,399" }, (s, _, ctx) =>
      // The dial prints its unit in capitals, as an instrument does; a number doesn't.
      ({ ...dialed(speedDial(s, ctx.trends.peakSpeed, ctx.prefs.speedUnit)), ...(s.flight.quantum ? {} : { unit: speedUnit(ctx) }) }),
    ),
    history: { pick: (s, ctx) => (s.speed == null ? null : s.speed * kmhOf(ctx)), format: speedText },
  },
  altitude: {
    ...ofShip({ name: "Altitude", group: "flight", kind: "altitude", longest: "9,999" }, (_, f) => {
      const a = altitude(f.alt);
      return { value: f.alt, text: a.value, unit: a.unit };
    }),
    history: { pick: (s) => s.alt, format: (v) => (Math.abs(v) >= 10_000 ? `${(v / 1000).toFixed(1)}k` : speedText(v)), zero: false },
  },
  agl: ofShip({ name: "Height above ground", group: "flight", kind: "height", longest: "9,999" }, (_, f) =>
    along(f.radar_alt == null ? NOTHING : { value: f.radar_alt, text: speedText(f.radar_alt), unit: "m", tone: f.radar_alt < 50 ? "warn" : "" }, niceMax(f.radar_alt ?? 0, 1000)),
  ),
  climb: ofShip({ name: "Climb rate", group: "flight", kind: "climb", longest: "−500" }, (_, f) => dialed(climbDial(f))),
  g: {
    ...ofShip({ name: "G-force", group: "flight", kind: "scale", longest: "12.0" }, (_, f) => dialed(gDial(f))),
    history: { pick: (s) => s.g, format: (v) => v.toFixed(1) },
  },
  heading: ofShip({ name: "Heading", group: "flight", kind: "heading", longest: "000°" }, (_, f) =>
    f.heading == null ? { value: null, text: DASH, sub: f.alt == null ? "No heading in deep space" : "No heading" } : { value: f.heading, text: `${heading(f.heading)}°` },
  ),
  mode: ofShip({ name: "Master mode", group: "flight", kind: "text", also: ["badge"], longest: "QUANTUM" }, (s, f) => {
    // (Its color goes by the mode, not by the word shown for it.)
    const m = modeOf(s);
    const text = f.quantum ? "QUANTUM" : (m ?? (s.powered === false ? "OFF" : null));
    return words(text, f.quantum || m === "NAV" ? "nav" : m ? "accent" : "muted");
  }),
  quantum: ofShip({ name: "Quantum drive", group: "flight", kind: "text", longest: "Calibrating 100%" }, (s, f) => {
    // Sitting ready says nothing of itself: 5.0's spool is full, or the drive's light is lit.
    const ready = f.qt_spool === 1 || s.lights.qdrv === "nominal";
    return words(driveFrom(f)?.text ?? (ready ? "Ready" : null), "nav");
  }),
  atmosphere: ofShip({ name: "Atmosphere", group: "flight", kind: "figure", longest: "0.00" }, (_, f) =>
    along(f.atmo_density != null && f.atmo_density < 0.005 ? { value: 0, text: "Vacuum" } : figure(f.atmo_density, 2, "kg/m³"), niceMax(f.atmo_density ?? 0, 2)),
  ),
  coupled: ofShip({ name: "Coupled flight", group: "flight", kind: "state", speaks: true, longest: "Decoupled" }, (_, f) => state(f.coupled, "Coupled", "Decoupled", "lit", "minor")),
  gsafe: ofShip({ name: "G-safe", group: "flight", kind: "state", longest: "Off" }, (_, f) => state(f.g_safe, "On", "Off", "lit", "minor")),
  cruise: ofShip({ name: "Cruise", group: "flight", kind: "state", longest: "Off" }, (_, f) => state(f.cruise, "On", "Off")),
  landed: ofShip({ name: "Landed or flying", group: "flight", kind: "state", speaks: true, longest: "Landed" }, (s) => state(s.landed, "Landed", "Flying")),

  // -- Ship
  ship: ofShip({ name: "Ship", group: "ship", kind: "text", longest: "Constellation Andromeda" }, (s) => words(s.model)),
  hull: ofShip({ name: "Hull", group: "ship", kind: "level", longest: "100%" }, (s) => levelLook(s.hull)),
  // Where the game says each face and no total, their average, as a pilot would judge it.
  shields: ofShip({ name: "Shields", group: "ship", kind: "level", longest: "100%" }, (s) => {
    const faces = faceList(s.shields.faces);
    const all = s.shields.level ?? (faces.length ? faces.reduce((n, f) => n + f.level, 0) / faces.length : null);
    if (all != null) return levelLook(all);
    // 4.x says only whether they're up.
    return { value: null, text: s.shields.powered ? "Up" : s.shields.powered === false ? "Down" : DASH, tone: s.shields.powered ? "good" : "muted" };
  }),
  "shield-faces": ofShip({ name: "Shield faces", group: "ship", kind: "faces", longest: "100%" }, () => ({ value: null, text: "" })),
  lights: ofShip({ name: "Warning lights", group: "ship", kind: "lights", longest: "QDRV" }, () => ({ value: null, text: "" })),
  hydrogen: ofShip({ name: "Hydrogen fuel", group: "ship", kind: "level", longest: "100%" }, (_, f) => levelLook(f.h2_fuel, "fuel")),
  "quantum-fuel": ofShip({ name: "Quantum fuel", group: "ship", kind: "level", longest: "100%" }, (_, f) => levelLook(f.qt_fuel, "fuel")),
  boost: ofShip({ name: "Boost", group: "ship", kind: "level", longest: "100%" }, (_, f) => {
    const l = levelLook(f.boost_reserve, "plain");
    return f.boost_critical ? { ...l, tone: "bad" } : l;
  }),
  power: ofShip({ name: "Power", group: "ship", kind: "state", longest: "Off" }, (s) => state(s.powered, "On", "Off")),
  engines: ofShip({ name: "Engines", group: "ship", kind: "state", longest: "Off" }, (s) => state(s.power.engines, "On", "Off")),
  gear: ofShip({ name: "Landing gear", group: "ship", kind: "state", longest: "Lowering" }, (s) => {
    if (!s.gear) return state(null, "", "");
    const moving = s.gear === "deploying" || s.gear === "retracting";
    const level: Lamp = moving ? "minor" : s.gear === "deployed" ? "lit" : "off";
    return { value: s.gear === "deployed" ? 1 : 0, text: MOVING[s.gear], level, tone: toneOf(level) };
  }),
  headlights: ofShip({ name: "Headlights", group: "ship", kind: "state", longest: "Off" }, (s) => state(s.exterior_lights, "On", "Off")),
  doors: ofShip({ name: "Doors", group: "ship", kind: "state", longest: "Closed" }, (s) => state(s.doors_open, "Open", "Closed", "minor")),

  // -- Weapons
  guns: ofShip({ name: "Guns ready", group: "weapons", kind: "count", also: ["pips"], longest: "10/10" }, (_s, _f, ctx) => {
    const guns = ctx.snap.weapons?.guns;
    if (!guns) return NOTHING;
    const ready = guns.filter((g) => g.ready).length;
    return { value: ready, of: guns.length, text: `${ready}/${guns.length}`, tone: guns.length && ready < guns.length ? "warn" : "" };
  }),
  "weapon-group": ofShip({ name: "Weapon group", group: "weapons", kind: "text", also: ["badge"], longest: "Group 2" }, (_s, _f, ctx) => {
    const w = ctx.snap.weapons;
    return words(w?.group == null ? null : (w.group_name ?? `Group ${w.group + 1}`));
  }),
  gimbals: ofShip({ name: "Gimbals", group: "weapons", kind: "state", longest: "Locked" }, (_s, _f, ctx) => state(ctx.snap.weapons?.gimbals_locked, "Locked", "Free")),
  decoys: ofShip({ name: "Decoys", group: "weapons", kind: "count", longest: "99" }, (_s, _f, ctx) => count(cm(ctx, "decoy"), cm(ctx, "decoy") === 0 ? "bad" : "")),
  noise: ofShip({ name: "Noise", group: "weapons", kind: "count", longest: "99" }, (_s, _f, ctx) => count(cm(ctx, "noise"), cm(ctx, "noise") === 0 ? "bad" : "")),

  // -- On foot
  health: ofBody({ name: "Health", group: "foot", kind: "level", longest: "100%" }, (v) => levelLook(v.health)),
  oxygen: ofBody({ name: "Oxygen", group: "foot", kind: "level", longest: "100%" }, (v) => levelLook(v.oxygen)),
  hunger: ofBody({ name: "Hunger", group: "foot", kind: "level", longest: "100%" }, (v) => levelLook(v.hunger)),
  thirst: ofBody({ name: "Thirst", group: "foot", kind: "level", longest: "100%" }, (v) => levelLook(v.thirst)),
  heart: ofBody({ name: "Heart rate", group: "foot", kind: "heart", longest: "188" }, (v) =>
    scaled(v.heart_rate, 200, { unit: "bpm", tone: (v.heart_rate ?? 0) > 150 ? "warn" : "good", alarm: 150 }),
  ),
  "body-temperature": ofBody({ name: "Body temperature", group: "foot", kind: "temperature", longest: "37.0°C" }, (v) => degrees(v.body_temp, 25, 45)),
  injuries: ofBody({ name: "Injuries", group: "foot", kind: "count", longest: "9" }, (v) => count(v.injuries?.length, v.injuries?.length ? "warn" : "")),
  "outside-temperature": ofBody({ name: "Outside temperature", group: "foot", kind: "temperature", longest: "-100°C" }, (v) => {
    const t = v.environment.temperature;
    const far = t != null && Math.abs(t) > 100 ? niceMax(Math.abs(t), 200) : 100;
    return degrees(t, -far, far, t != null && (t < -40 || t > 60) ? "warn" : "");
  }),
  gravity: ofBody({ name: "Gravity", group: "foot", kind: "figure", longest: "1.00" }, (v) => along(figure(v.gravity, 2, "g"), niceMax(v.gravity ?? 0, 2))),
  pressure: ofBody({ name: "Pressure", group: "foot", kind: "figure", longest: "0.00" }, (v) =>
    along(v.pressure != null && v.pressure < 0.01 ? { value: 0, text: "Vacuum", tone: "warn" } : figure(v.pressure, 2, "atm"), niceMax(v.pressure ?? 0, 2)),
  ),
  radiation: ofBody({ name: "Radiation", group: "foot", kind: "figure", longest: "0.00" }, (v) => along(figure(v.environment.radiation, 2, "", !!v.environment.radiation), niceMax(v.environment.radiation ?? 0, 10))),
  air: ofBody({ name: "Air", group: "foot", kind: "state", longest: "Not breathable" }, (v) => state(v.environment.breathable, "Breathable", "Not breathable", "lit", "major")),

  // -- Location & server (Game.log)
  place: {
    name: "Where you are",
    group: "place",
    kind: "text",
    longest: "Flying at Everus Harbor",
    read: (ctx) =>
      words(
        placeText(loc(ctx), {
          locomotion: ctx.snap.status?.locomotion,
          landed: ctx.ship?.landed,
          quantum: ctx.ship?.flight.quantum,
        }),
      ),
  },
  system: { name: "Star system", group: "place", kind: "text", also: ["badge"], longest: "Stanton", read: (ctx) => words(loc(ctx)?.system) },
  jurisdiction: { name: "Jurisdiction", group: "place", kind: "text", also: ["badge"], longest: "Hurston Dynamics", read: (ctx) => words(loc(ctx)?.jurisdiction) },
  route: {
    name: "Quantum route",
    group: "place",
    kind: "text",
    longest: "Everus Harbor · en route",
    read: (ctx) => {
      const r = loc(ctx)?.route;
      return r ? words(`${r.destination ?? "Not named yet"}\u00a0· ${ROUTE[r.state]}`, r.state === "blocked" ? "bad" : "nav") : words("No route", "muted");
    },
  },
  server: { name: "Server", group: "place", kind: "text", longest: "use1b · 150", read: (ctx) => words(shardLabel(loc(ctx)?.shard)) },
  armistice: { name: "Armistice", group: "place", kind: "state", longest: "In effect", read: (ctx) => state(loc(ctx)?.armistice, "In effect", "None") },
  crimestat: {
    name: "CrimeStat",
    group: "place",
    kind: "count",
    also: ["stars"],
    longest: "5",
    read: (ctx) => ({ ...count(loc(ctx)?.crime_stat, loc(ctx)?.crime_stat ? "bad" : ""), of: 5 }),
  },
  monitored: { name: "Monitored space", group: "place", kind: "state", longest: "Yes", read: (ctx) => state(loc(ctx)?.monitored, "Yes", "No", "lit", "minor") },
  comms: { name: "Comm array", group: "place", kind: "state", longest: "Down", read: (ctx) => state(loc(ctx)?.comms, "Up", "Down", "lit", "minor") },
  restricted: { name: "Restricted area", group: "place", kind: "state", longest: "Yes", read: (ctx) => state(loc(ctx)?.restricted, "Yes", "No", "major") },

  // -- Contracts & session (Game.log)
  contract: { name: "Contract", group: "contracts", kind: "text", longest: "Deliver cargo to Everus Harbor", read: (ctx) => words(tracked(ctx)?.title ?? (tracked(ctx) ? "Unnamed contract" : "No contract"), tracked(ctx) ? "" : "muted") },
  objective: {
    name: "Objective",
    group: "contracts",
    kind: "text",
    longest: "Deliver cargo to Everus Harbor",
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
    longest: "10/10",
    read: (ctx) => {
      const m = tracked(ctx);
      const c = m ? objectiveCount(m) : null;
      return c ? { value: c.done, of: c.total, text: `${c.done}/${c.total}` } : NOTHING;
    },
  },
  "contract-time": {
    name: "Contract time left",
    group: "contracts",
    kind: "time",
    longest: "0:00:00",
    read: (ctx) => {
      const at = tracked(ctx)?.ends_at;
      if (at == null) return NOTHING;
      const left = at - ctx.now;
      return lastHour({ value: left / 1000, text: timeLeft(at, ctx.now), tone: left < 60_000 ? "bad" : left < 300_000 ? "warn" : "" }, left, "left");
    },
  },
  earned: {
    name: "Earned this session",
    group: "contracts",
    kind: "count",
    longest: "1.24M",
    read: (ctx) => (ctx.snap.session ? { value: ctx.snap.session.earned, text: auec(ctx.snap.session.earned), unit: "aUEC" } : NOTHING),
  },
  "contracts-done": { name: "Contracts done", group: "contracts", kind: "count", longest: "99", read: (ctx) => count(ctx.snap.session?.contracts) },
  kills: { name: "Kills", group: "contracts", kind: "count", longest: "99", read: (ctx) => count(ctx.snap.session?.kills) },
  deaths: { name: "Deaths", group: "contracts", kind: "count", longest: "99", read: (ctx) => count(ctx.snap.session?.deaths) },

  // -- Fleet (relayed from the hub)
  "fleet-playing": {
    name: "Members playing",
    group: "fleet",
    kind: "count",
    longest: "99",
    read: (ctx) => count(roster(ctx)?.filter((m) => m.presence === "live").length),
  },
  "next-op": { name: "Your next op", group: "fleet", kind: "text", longest: "Friday cargo run", read: (ctx) => words(nextOp(ctx)?.title ?? (ctx.wing ? "No op" : null), nextOp(ctx) ? "" : "muted") },
  "next-op-time": {
    name: "Your next op starts",
    group: "fleet",
    kind: "time",
    longest: "00:00:00",
    read: (ctx) => {
      const o = nextOp(ctx);
      if (!o || o.state === "ended") return NOTHING;
      if (o.state === "live") return lastHour({ value: 0, text: "Live", tone: "good" }, 0, "");
      const left = o.starts_at - ctx.now;
      return lastHour({ value: left / 1000, text: left <= 0 ? "Due" : timeLeft(o.starts_at, ctx.now) }, left, "to go");
    },
  },

  // -- Performance (5.0, with Game Telemetry Debug Info on)
  fps: { name: "FPS", group: "performance", kind: "scale", needs: "stream", longest: "144", read: (ctx) => scaled(ctx.snap.performance?.fps, niceMax(ctx.snap.performance?.fps ?? 0, 120), {}) },
  ping: {
    name: "Ping",
    group: "performance",
    kind: "scale",
    needs: "stream",
    longest: "250",
    read: (ctx) => scaled(ctx.snap.performance?.ping, niceMax(ctx.snap.performance?.ping ?? 0, 200), { unit: "ms", tone: (ctx.snap.performance?.ping ?? 0) > 200 ? "warn" : "accent" }),
  },
  "server-fps": {
    name: "Server FPS",
    group: "performance",
    kind: "scale",
    needs: "stream",
    longest: "30",
    read: (ctx) => scaled(ctx.snap.performance?.server_fps, niceMax(ctx.snap.performance?.server_fps ?? 0, 30), { labels: 3, tone: (ctx.snap.performance?.server_fps ?? 99) < 10 ? "warn" : "accent" }),
  },
  "packet-loss": { name: "Packet loss", group: "performance", kind: "figure", needs: "stream", longest: "10.0", read: (ctx) => along(figure(ctx.snap.performance?.loss, 1, "%", !!ctx.snap.performance?.loss), niceMax(ctx.snap.performance?.loss ?? 0, 10)) },
  "cpu-time": { name: "CPU time", group: "performance", kind: "figure", needs: "stream", longest: "99.9", read: (ctx) => along(figure(ctx.snap.performance?.main_ms, 1, "ms"), niceMax(ctx.snap.performance?.main_ms ?? 0, 40)) },
  "gpu-time": { name: "GPU time", group: "performance", kind: "figure", needs: "stream", longest: "99.9", read: (ctx) => along(figure(ctx.snap.performance?.gpu_ms, 1, "ms"), niceMax(ctx.snap.performance?.gpu_ms ?? 0, 40)) },
  "video-memory": {
    name: "Video memory",
    group: "performance",
    kind: "level",
    needs: "stream",
    longest: "100%",
    read: (ctx) => {
      const p = ctx.snap.performance;
      const used = p?.vram_used != null && p.vram_budget ? p.vram_used / p.vram_budget : null;
      const l = levelLook(used, "plain");
      return used != null && used > 0.95 ? { ...l, tone: "warn" } : l;
    },
  },

  // -- Clock: this device's time, in its own 12 or 24 hours. `value`: seconds into the day.
  clock: { name: "Time", group: "clock", kind: "clock", longest: "12:59 PM", read: (ctx) => timeOfDay(ctx.now) },
  "clock-utc": { name: "Time, UTC", group: "clock", kind: "clock", longest: "12:59 PM", read: (ctx) => ({ ...timeOfDay(ctx.now, "UTC"), sub: "UTC" }) },
} satisfies Record<string, Reading>;

export type ReadingId = keyof typeof READINGS_;
export const READINGS: Record<ReadingId, Reading> = READINGS_;
export const READING_IDS = Object.keys(READINGS_) as ReadingId[];
export const isReading = (id: unknown): id is ReadingId => typeof id === "string" && Object.hasOwn(READINGS_, id);

/** Why a reading has nothing to show right now; null when it does. */
export type Missing = "not_shared" | "no_telemetry" | "no_ship" | "their_screen" | "no_fleet" | "their_pc" | "your_pc" | "not_sent";
const MISSING: Record<Missing, string> = {
  not_shared: "Not shared",
  no_telemetry: "No telemetry",
  no_ship: "Not in a ship",
  their_screen: "Only on their own screen",
  no_fleet: "Not in a fleet",
  their_pc: "Only on their own PC",
  your_pc: "Only on your PC",
  not_sent: "Not sent by the game",
};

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
  return why && MISSING[why];
}
