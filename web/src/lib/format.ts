import { fixed, maybe, t, when, whole, type Key } from "./lang/lang.svelte";

export const DASH = "—";

export function num(v: number | null | undefined, digits = 0): string {
  // (A little under zero rounds to "-0".)
  return v == null || !Number.isFinite(v) ? DASH : fixed(v, digits).replace(/^-(0([.,]0*)?)$/, "$1");
}

/** A level from 0 to 1 as a percentage: "80%" ("80 %" in French). */
export function pct(v: number | null | undefined): string {
  return v == null ? DASH : t("amount.percent", { n: String(Math.round(v * 100)) });
}

export function speed(v: number | null | undefined): string {
  return v == null ? DASH : whole(Math.round(Math.abs(v) < 0.5 ? 0 : v));
}

/** Altitude: metres under 10 km, else km. null means "in space". */
export function altitude(v: number | null | undefined): { value: string; unit: string } {
  if (v == null) return { value: t("place.altitude.space"), unit: "" };
  if (Math.abs(v) >= 10_000) return { value: fixed(v / 1000, 1), unit: t("unit.km") };
  return { value: whole(Math.round(v)), unit: t("unit.m") };
}

export function heading(v: number | null | undefined): string {
  if (v == null) return DASH;
  const h = ((Math.round(v) % 360) + 360) % 360;
  return h.toString().padStart(3, "0");
}

export function temp(v: number | null | undefined): string {
  return v == null ? DASH : t("amount.celsius", { n: fixed(v, v <= -100 || v >= 100 ? 0 : 1) });
}

export function ago(at: number, now: number): string {
  // (The numbers go as text: they're written as they always were, with no thousands.)
  const s = Math.max(0, Math.round((now - at) / 1000));
  if (s < 60) return t("time.ago.seconds", { s: String(s) });
  const m = Math.floor(s / 60);
  if (m < 60) return t("time.ago.minutes", { m: String(m) });
  return t("time.ago.hours", { h: String(Math.floor(m / 60)), m: String(m % 60) });
}

/** aUEC short enough for a tile: 9,850 · 45.2k · 845k · 1.24M · 12.4M. */
export function auec(n: number): string {
  const a = Math.abs(n);
  if (a < 10_000) return whole(n);
  if (a < 1_000_000) return t("amount.thousands", { n: fixed(n / 1000, a < 100_000 ? 1 : 0) });
  return t("amount.millions", { n: fixed(n / 1_000_000, a < 10_000_000 ? 2 : 1) });
}

export function clock(t: number): string {
  return when(t, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function titleCase(s: string): string {
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

/** A value from an event's data, as text: what `${…}` made of it. */
const say = (v: unknown) => String(v);

// -- what the agent names in English (decision 374.4)

/** Who did it, or whom it happened to, when that's no player. */
export type Actor = "npc" | "turret" | "unknown";
const ACTORS: ReadonlySet<string> = new Set<Actor>(["npc", "turret", "unknown"]);
/** What the agent writes in place of a name, by kind (`gamelog.WHO`). An agent from before
 *  `by_kind` and `target_kind` sends only these, and so does an older hub's report, so they
 *  are told by their exact text: none can be a handle to the agent that wrote it (two have
 *  spaces, and it never took the third for one). */
const ACTOR_WORDS: Record<string, Actor> = { "an NPC": "npc", "a defence turret": "turret", unknown: "unknown" };

/** The kind of who an event names in `by` or `target`, from the kind beside it (`by_kind`,
 *  `target_kind`) or, without one, the agent's own words. Null for a player, and for a
 *  kind this page has no words for: both are said as they came. */
export function actorOf(name: unknown, kind: unknown): Actor | null {
  if (typeof kind === "string") return ACTORS.has(kind) ? (kind as Actor) : null;
  return typeof name === "string" && Object.hasOwn(ACTOR_WORDS, name) ? ACTOR_WORDS[name] : null;
}

/** Whether an event's `by` or `target` is a player: a handle, with no kind beside it. */
const isPlayer = (name: unknown, kind: unknown) => typeof kind !== "string" && actorOf(name, kind) === null;

/** The three names the agent gives a quantum destination the game has none for
 *  (`gamelog.destination_name`): English, with nothing beside them to say which is which,
 *  in the snapshot, in events and in a hub's roster alike. So the page tells them by their
 *  exact text. A place the game really names one of these would read the same. */
const MADE_UP_PLACES: Record<string, Key> = {
  "Nav point": "place.route.name.nav_point",
  "Party member": "place.route.name.party_member",
  "Point of interest": "place.route.name.point_of_interest",
};

/** A quantum destination as it's shown: the game's own name as it came, and the agent's
 *  made-up ones in the language on show. */
export function destinationName(name: string): string {
  return Object.hasOwn(MADE_UP_PLACES, name) ? t(MADE_UP_PLACES[name]) : name;
}

// What each kind of event says. The words are looked up when an event is drawn, so they
// follow the language on show. Names, places, titles and objectives come from the game or
// the agent and go in as they are.
const EVENT_TEXT: Record<string, (d: Record<string, unknown>) => string> = {
  game_start: () => t("event.game_start"),
  game_exit: () => t("event.game_exit"),
  seat_enter: (d) => t("event.seat_enter", { role: say(d.role ?? "none") }),
  seat_leave: (d) => t("event.seat_leave", { role: say(d.role ?? "none") }),
  ship_change: (d) => (d.model == null ? t("event.ship_change.unknown") : t("event.ship_change.model", { model: say(d.model) })),
  mode_change: (d) => t("event.mode_change", { mode: say(d.mode) }),
  quantum_start: () => t("event.quantum_start"),
  quantum_end: () => t("event.quantum_end"),
  quantum_route: (d) => (d.destination ? t("event.quantum_route.to", { destination: destinationName(say(d.destination)) }) : t("event.quantum_route.unnamed")),
  quantum_arrived: (d) => (d.destination ? t("event.quantum_arrived.at", { destination: destinationName(say(d.destination)) }) : t("event.quantum_arrived.unnamed")),
  quantum_blocked: (d) => (d.destination ? t("event.quantum_blocked.to", { destination: destinationName(say(d.destination)) }) : t("event.quantum_blocked.unnamed")),
  place_enter: (d) => (d.name == null ? t("event.place_enter.unnamed") : t("event.place_enter.named", { name: say(d.name) })),
  takeoff: () => t("event.takeoff"),
  landed: () => t("event.landed"),
  warning_on: (d) => t("event.warning_on", { light: say(d.light), code: say(d.light).toUpperCase() }),
  warning_off: (d) => t("event.warning_off", { light: say(d.light), code: say(d.light).toUpperCase() }),
  hull_threshold: (d) => t("event.hull_threshold", { percent: String(Math.round(Number(d.below) * 100)) }),
  fuel_threshold: (d) => t("event.fuel_threshold", { percent: String(Math.round(Number(d.below) * 100)) }),
  spawn: () => t("event.spawn"),
  downed: () => t("event.downed"),
  dead: () => t("event.dead"),
  respawn: () => t("event.respawn"),
  // From Game.log
  qt_calibration: (d) => (d.done ? t("event.qt_calibration.done", { by: say(d.by) }) : t("event.qt_calibration.started", { by: say(d.by) })),
  jump_start: (d) => (d.system ? t("event.jump_start.from", { system: say(d.system) }) : t("event.jump_start.unnamed")),
  jump_end: (d) => (d.system == null ? t("event.jump_end.unnamed") : t("event.jump_end.to", { system: say(d.system) })),
  shard_join: () => t("event.shard_join"),
  armistice_enter: () => t("event.armistice_enter"),
  armistice_leave: () => t("event.armistice_leave"),
  jurisdiction: (d) => t("event.jurisdiction", { name: say(d.name) }),
  monitored_enter: () => t("event.monitored_enter"),
  monitored_leave: () => t("event.monitored_leave"),
  comms_down: () => t("event.comms_down"),
  comms_restored: () => t("event.comms_restored"),
  restricted_enter: () => t("event.restricted_enter"),
  restricted_leave: () => t("event.restricted_leave"),
  private_enter: () => t("event.private_enter"),
  private_leave: () => t("event.private_leave"),
  contract_accepted: (d) => t("event.contract_accepted", { title: say(d.title) }),
  contract_shared: (d) => t("event.contract_shared", { title: say(d.title) }),
  contract_complete: (d) => t("event.contract_complete", { title: say(d.title) }),
  contract_failed: (d) => t("event.contract_failed", { title: say(d.title) }),
  contract_abandoned: (d) => t("event.contract_abandoned", { title: say(d.title) }),
  objective_new: (d) => t("event.objective_new", { text: say(d.text) }),
  objective_complete: (d) => t("event.objective_complete", { text: say(d.text) }),
  objective_withdrawn: (d) => t("event.objective_withdrawn", { text: say(d.text) }),
  objective_failed: (d) => t("event.objective_failed", { text: say(d.text) }),
  reward: (d) => t("event.reward", { amount: whole(Number(d.auec)) }),
  // (Somebody who isn't a player is a whole sentence of its own, by kind: `event.by.*`.)
  kill: (d) => {
    if (d.npc === "hostile") return t("event.kill.hostile", { target: say(d.target) });
    const kind = actorOf(d.target, d.target_kind);
    return kind ? t("event.by.kill", { kind }) : t("event.kill.target", { target: say(d.target) });
  },
  vehicle_destroyed: (d) => {
    const kind = actorOf(d.by, d.by_kind);
    return kind ? t("event.by.vehicle_destroyed", { kind, target: say(d.target) }) : t("event.vehicle_destroyed", { target: say(d.target), by: say(d.by) });
  },
  ship_lost: (d) => {
    const kind = actorOf(d.by, d.by_kind);
    return kind ? t("event.by.ship_lost", { kind }) : t("event.ship_lost", { by: say(d.by) });
  },
  death: (d) => {
    const kind = actorOf(d.by, d.by_kind);
    return kind ? t("event.by.death", { kind }) : t("event.death", { by: say(d.by) });
  },
  injury: (d) => t("event.injury", { severity: say(d.severity), name: titleCase(say(d.severity)), part: say(d.part), tier: say(d.tier) }),
  healed: () => t("event.healed"),
  incapacitated: () => t("event.incapacitated"),
  // The game's own words: the same notification comes for arriving and for leaving.
  hangar_ready: () => t("event.hangar_ready"),
  hangar_queue: () => t("event.hangar_queue"),
  boarded: (d) => t("event.boarded", { owner: say(d.owner), ship: say(d.ship) }),
  disembarked: (d) => t("event.disembarked", { owner: say(d.owner), ship: say(d.ship) }),
  blueprint: (d) => t("event.blueprint", { name: say(d.name) }),
  mark: () => t("event.mark"),
};

/** Which ships destroyed show in Activity, each step adding to the one before:
 * none; the fleet's own (kills by members, members' ships lost); ships destroyed near
 * members where a player shot or lost one; every one the game logged near them. */
export type Destroyed = "none" | "fleet" | "players" | "all";

/** Whether an event shows, by the viewer's choice of ships destroyed (other kinds always do). */
export function destroyedShown(kind: string, data: Record<string, unknown>, mode: Destroyed): boolean {
  if (!["kill", "ship_lost", "vehicle_destroyed"].includes(kind)) return true;
  if (mode === "none") return false;
  if (kind !== "vehicle_destroyed" || mode === "all") return true;
  if (mode === "fleet") return false;
  // "players": a player's ship (no npc kind) or a player shooting (a handle, not an NPC).
  return data.npc == null || isPlayer(data.by, data.by_kind);
}

/** Events about the same ship explosion (several members saw it, or one shot it): the key
 * they share, from the game's id for the ship. Null for anything else, or an older agent's. */
export function explosionKey(kind: string, data: Record<string, unknown>): string | null {
  if (!["kill", "ship_lost", "vehicle_destroyed"].includes(kind)) return null;
  return typeof data.vehicle === "string" ? data.vehicle : null;
}

/** The game's own names in an event's sentence: which of its fields are one. */
const NAMED: Record<string, string> = {
  quantum_route: "destination",
  quantum_arrived: "destination",
  quantum_blocked: "destination",
  place_enter: "name",
  jurisdiction: "name",
  jump_start: "system",
  jump_end: "system",
  ship_change: "model",
};

/** An event in words. A kind this page doesn't know shows as its own name. `named`: how one
 * of the game's own names is shown (lib/gamenames.svelte.ts: your own game's, in its
 * language). The event itself keeps the name it came with. */
export function eventText(kind: string, data: Record<string, unknown>, named?: (name: string) => string): string {
  const field = named && NAMED[kind];
  const name = field ? data[field] : null;
  if (named && field && typeof name === "string") {
    const shown = named(name);
    if (shown !== name) data = { ...data, [field]: shown };
  }
  return (EVENT_TEXT[kind] ?? (() => titleCase(kind)))(data);
}

const BAD = new Set([
  "hull_threshold", "fuel_threshold", "downed", "dead", "ship_lost", "death", "incapacitated",
  "contract_failed", "objective_failed", "restricted_enter",
]);
const GOOD = new Set([
  "warning_off", "landed", "game_start", "respawn", "quantum_arrived", "kill", "contract_complete",
  "objective_complete", "reward", "healed", "hangar_ready", "armistice_enter", "comms_restored", "jump_end",
]);
const WARN = new Set([
  "quantum_blocked", "comms_down", "armistice_leave", "monitored_leave", "private_enter", "injury",
  "contract_abandoned", "objective_withdrawn",
]);

export function eventTone(kind: string, data: Record<string, unknown>): "info" | "good" | "warn" | "bad" {
  if (kind === "warning_on") return String(data.level).startsWith("major") ? "bad" : "warn";
  if (BAD.has(kind)) return "bad";
  if (GOOD.has(kind)) return "good";
  if (WARN.has(kind)) return "warn";
  return "info";
}

export type EventCategory = "flight" | "combat" | "mission" | "location" | "you";

/** The filters' order. Their names are `activity.category.<id>` (`categoryName`). */
export const CATEGORIES: { id: EventCategory }[] = [{ id: "flight" }, { id: "combat" }, { id: "mission" }, { id: "location" }, { id: "you" }];

/** A filter's name in the language on show. */
export function categoryName(id: EventCategory): string {
  return t(`activity.category.${id}`);
}

/** Grouping for the Activity panel's filters and colour rail. */
export function eventCategory(kind: string): EventCategory {
  if (["kill", "vehicle_destroyed", "ship_lost", "death", "hull_threshold"].includes(kind) || kind.startsWith("warning"))
    return "combat";
  if (kind.startsWith("contract") || kind.startsWith("objective") || kind === "reward") return "mission";
  if (
    ["shard_join", "jurisdiction", "place_enter", "comms_down", "comms_restored", "hangar_ready", "hangar_queue", "boarded", "disembarked"].includes(kind) ||
    /^(armistice|monitored|restricted|private)_/.test(kind)
  )
    return "location";
  if (["injury", "healed", "incapacitated", "spawn", "downed", "dead", "respawn", "blueprint"].includes(kind) || kind.startsWith("seat"))
    return "you";
  return "flight";
}

/** Short server label: pub_use1b_13165946_150 -> "use1b · 150". */
/** Where someone is in game terms, as a phrase: "Landed at Lorville", "Flying at Daymar",
 * "On Daymar", "At Everus Harbor". From Game.log (location.landing and body) and what
 * they're doing; null when it isn't known, or mid-jump. `named`: how the place's name is
 * shown (lib/gamenames.svelte.ts: your own game's, in its language). */
export function placeText(
  loc: { landing?: string | null; body?: string | null } | null | undefined,
  how: { locomotion?: string | null; seated?: boolean; landed?: boolean | null; quantum?: boolean | null },
  named?: (name: string) => string,
): string | null {
  const landing = loc?.landing ? (named ? named(loc.landing) : loc.landing) : null;
  const body = loc?.body ? (named ? named(loc.body) : loc.body) : null;
  if ((!landing && !body) || how.quantum) return null;
  const seated = how.seated ?? how.locomotion === "seated";
  if (landing) {
    if (!seated) return t("place.landing.at", { place: landing });
    return how.landed === false ? t("place.landing.flying", { place: landing }) : how.landed ? t("place.landing.landed", { place: landing }) : t("place.landing.at", { place: landing });
  }
  if (seated) return how.landed ? t("place.body.landed", { place: say(body) }) : t("place.body.flying", { place: say(body) });
  return how.locomotion === "eva" ? t("place.body.eva", { place: say(body) }) : t("place.body.on", { place: say(body) });
}

/** Just the place's name, for tight spots: the landing area, else the planet or moon. */
export function placeName(loc: { landing?: string | null; body?: string | null } | null | undefined): string | null {
  return loc?.landing ?? loc?.body ?? null;
}

export function shardLabel(shard: string | null | undefined): string | null {
  if (!shard) return null;
  const parts = shard.split("_");
  return parts.length >= 4 ? `${parts[1]} · ${parts[parts.length - 1]}` : shard;
}

/** Speed in the chosen unit. */
export function speedIn(v: number | null | undefined, unit: "ms" | "kmh"): { value: string; unit: string } {
  if (v == null) return { value: DASH, unit: t(`unit.${unit}`) };
  return unit === "kmh" ? { value: speed(v * 3.6), unit: t("unit.kmh") } : { value: speed(v), unit: t("unit.ms") };
}

/** A round scale maximum at or above v. */
export function niceMax(v: number, floor = 100): number {
  const steps = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8];
  const target = Math.max(v, floor);
  const mag = 10 ** Math.floor(Math.log10(target));
  for (const s of steps) if (s * mag >= target) return s * mag;
  return 10 * mag;
}

/** "m:ss" or "h:mm:ss" for a replay position in seconds. */
export function duration(s: number): string {
  const t = Math.max(0, Math.floor(s));
  const h = Math.floor(t / 3600);
  const m = Math.floor((t % 3600) / 60);
  const sec = String(t % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
}

/** What's left until a time: "12:34", "1:02:03"; "Time's up" once it's past. */
export function timeLeft(at: number, now: number): string {
  return at <= now ? t("time.up") : duration((at - now) / 1000);
}

/** A distance in space: "40.8 Gm", "95 Mm", "6.7 km", "150 m". */
export function distance(m: number): string {
  const [div, unit] = m >= 1e9 ? ([1e9, "gm"] as const) : m >= 1e6 ? ([1e6, "mm"] as const) : m >= 1e3 ? ([1e3, "km"] as const) : ([1, "m"] as const);
  const v = m / div;
  return t(`quantum.distance.${unit}`, { n: v >= 100 || div === 1 ? String(Math.round(v)) : fixed(v, 1) });
}

/** Short relative time: "now", "12s", "4m", "1h". */
export function since(at: number, now: number): string {
  const s = Math.max(0, Math.round((now - at) / 1000));
  if (s < 3) return t("time.since.now");
  if (s < 60) return t("time.since.seconds", { s: String(s) });
  if (s < 3600) return t("time.since.minutes", { m: String(Math.floor(s / 60)) });
  return t("time.since.hours", { h: String(Math.floor(s / 3600)) });
}

/** Which panel an event is about (it flashes when the event happens). */
export function eventPanel(kind: string): string | null {
  if (kind.startsWith("warning") || kind === "takeoff" || kind === "landed") return "warnings";
  if (kind === "hull_threshold") return "ship";
  if (kind === "fuel_threshold") return "fuel";
  if (kind === "mode_change" || kind.startsWith("quantum") || kind.startsWith("jump_")) return "flight";
  if (["spawn", "downed", "dead", "respawn", "injury", "healed", "incapacitated", "death"].includes(kind))
    return "vitals";
  if (kind.startsWith("seat") || kind === "ship_change" || kind === "ship_lost") return "ship";
  if (kind === "kill") return "weapons";
  if (kind.startsWith("contract") || kind.startsWith("objective") || kind === "reward") return "mission";
  return null;
}

/** A warning light's name in the language on show (`light.pwr`): the code in capitals for
 *  one this page doesn't know. */
export function lightName(light: string): string {
  return maybe(`light.${light}`) ?? light.toUpperCase();
}

/** A seat's name (`role.pilot`), or the role as it came. */
export function roleName(role: string): string {
  return maybe(`role.${role}`) ?? role;
}
