export const DASH = "—";

export function num(v: number | null | undefined, digits = 0): string {
  // (A little under zero rounds to "-0".)
  return v == null || !Number.isFinite(v) ? DASH : v.toFixed(digits).replace(/^-(0(\.0*)?)$/, "$1");
}

export function pct(v: number | null | undefined): string {
  return v == null ? DASH : `${Math.round(v * 100)}%`;
}

export function speed(v: number | null | undefined): string {
  return v == null ? DASH : Math.round(Math.abs(v) < 0.5 ? 0 : v).toLocaleString();
}

/** Altitude: metres under 10 km, else km. null means "in space". */
export function altitude(v: number | null | undefined): { value: string; unit: string } {
  if (v == null) return { value: "SPACE", unit: "" };
  if (Math.abs(v) >= 10_000) return { value: (v / 1000).toFixed(1), unit: "km" };
  return { value: Math.round(v).toLocaleString(), unit: "m" };
}

export function heading(v: number | null | undefined): string {
  if (v == null) return DASH;
  const h = ((Math.round(v) % 360) + 360) % 360;
  return h.toString().padStart(3, "0");
}

export function temp(v: number | null | undefined): string {
  return v == null ? DASH : `${v.toFixed(v <= -100 || v >= 100 ? 0 : 1)}°C`;
}

export function ago(t: number, now: number): string {
  const s = Math.max(0, Math.round((now - t) / 1000));
  if (s < 60) return `${s}s ago`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m}m ago`;
  return `${Math.floor(m / 60)}h ${m % 60}m ago`;
}

/** aUEC short enough for a tile: 9,850 · 45.2k · 845k · 1.24M · 12.4M. */
export function auec(n: number): string {
  const a = Math.abs(n);
  if (a < 10_000) return n.toLocaleString();
  if (a < 1_000_000) return `${(n / 1000).toFixed(a < 100_000 ? 1 : 0)}k`;
  return `${(n / 1_000_000).toFixed(a < 10_000_000 ? 2 : 1)}M`;
}

export function clock(t: number): string {
  return new Date(t).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function titleCase(s: string): string {
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

const EVENT_TEXT: Record<string, (d: Record<string, unknown>) => string> = {
  game_start: () => "Telemetry started",
  game_exit: () => "Game closed",
  seat_enter: (d) => `Took the ${d.role ?? "seat"} seat`,
  seat_leave: (d) => `Left the ${d.role ?? ""} seat`.replace("  ", " "),
  ship_change: (d) => `Now in ${d.model ?? "another ship"}`,
  mode_change: (d) => `${d.mode} mode`,
  quantum_start: () => "Quantum jump",
  quantum_end: () => "Dropped out of quantum",
  quantum_route: (d) => (d.destination ? `Route set: ${d.destination}` : "Route set"),
  quantum_arrived: (d) => (d.destination ? `Arrived at ${d.destination}` : "Arrived"),
  quantum_blocked: (d) => `Route obstructed${d.destination ? `: ${d.destination}` : ""}`,
  place_enter: (d) => `At ${d.name ?? "a landing area"}`,
  takeoff: () => "Took off",
  landed: () => "Landed",
  warning_on: (d) => `${String(d.light).toUpperCase()} warning`,
  warning_off: (d) => `${String(d.light).toUpperCase()} clear`,
  hull_threshold: (d) => `Hull below ${Math.round(Number(d.below) * 100)}%`,
  fuel_threshold: (d) => `Fuel below ${Math.round(Number(d.below) * 100)}%`,
  spawn: () => "Spawned",
  downed: () => "Downed",
  dead: () => "Died",
  respawn: () => "Respawned",
  // From Game.log
  qt_calibration: (d) => `${d.by} ${d.done ? "finished" : "started"} quantum calibration`,
  jump_start: (d) => `Entering jump point${d.system ? ` from ${d.system}` : ""}`,
  jump_end: (d) => `Jumped to ${d.system ?? "another system"}`,
  shard_join: () => "Joined a server",
  armistice_enter: () => "Entered armistice zone",
  armistice_leave: () => "Left armistice zone",
  jurisdiction: (d) => `${d.name} jurisdiction`,
  monitored_enter: () => "Entered monitored space",
  monitored_leave: () => "Left monitored space",
  comms_down: () => "Comm array down",
  comms_restored: () => "Comm array restored",
  restricted_enter: () => "Restricted area",
  restricted_leave: () => "Left restricted area",
  private_enter: () => "Entered private property",
  private_leave: () => "Left private property",
  contract_accepted: (d) => `Accepted: ${d.title}`,
  contract_shared: (d) => `Shared: ${d.title}`,
  contract_complete: (d) => `Completed: ${d.title}`,
  contract_failed: (d) => `Failed: ${d.title}`,
  contract_abandoned: (d) => `Abandoned: ${d.title}`,
  objective_new: (d) => `New objective: ${d.text}`,
  objective_complete: (d) => `Objective done: ${d.text}`,
  objective_withdrawn: (d) => `Objective withdrawn: ${d.text}`,
  objective_failed: (d) => `Objective failed: ${d.text}`,
  reward: (d) => `+${Number(d.auec).toLocaleString()} aUEC`,
  kill: (d) => `Destroyed ${d.npc === "hostile" ? "hostile " : ""}${d.target}`,
  vehicle_destroyed: (d) => `Nearby: ${d.target} destroyed by ${d.by}`,
  ship_lost: (d) => `Ship destroyed by ${d.by}`,
  death: (d) => `Killed by ${d.by}`,
  injury: (d) => `${titleCase(String(d.severity))} injury: ${d.part} (tier ${d.tier})`,
  healed: () => "Healed at a medical bed",
  incapacitated: () => "Incapacitated",
  // The game's own words: the same notification comes for arriving and for leaving.
  hangar_ready: () => "Hangar request completed",
  hangar_queue: () => "Waiting for a hangar",
  boarded: (d) => `Boarded ${d.owner}'s ${d.ship}`,
  disembarked: (d) => `Left ${d.owner}'s ${d.ship}`,
  blueprint: (d) => `Blueprint: ${d.name}`,
  mark: () => "Marked for a problem report",
};

/** Which ships destroyed show in Activity, each step adding to the one before:
 * none; the fleet's own (kills by members, members' ships lost); ships destroyed near
 * members where a player shot or lost one; every one the game logged near them. */
export type Destroyed = "none" | "fleet" | "players" | "all";

const NOT_A_PLAYER = new Set(["an NPC", "a defence turret", "unknown"]);

/** Whether an event shows, by the viewer's choice of ships destroyed (other kinds always do). */
export function destroyedShown(kind: string, data: Record<string, unknown>, mode: Destroyed): boolean {
  if (!["kill", "ship_lost", "vehicle_destroyed"].includes(kind)) return true;
  if (mode === "none") return false;
  if (kind !== "vehicle_destroyed" || mode === "all") return true;
  if (mode === "fleet") return false;
  // "players": a player's ship (no npc kind) or a player shooting (a handle, not an NPC).
  return data.npc == null || !NOT_A_PLAYER.has(String(data.by));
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

/** `named`: how one of the game's own names is shown (lib/gamenames.svelte.ts: your own
 * game's, in its language). The event itself keeps the name it came with. */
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

export const CATEGORIES: { id: EventCategory; label: string }[] = [
  { id: "flight", label: "Flight" },
  { id: "combat", label: "Combat" },
  { id: "mission", label: "Contracts" },
  { id: "location", label: "Location" },
  { id: "you", label: "You" },
];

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
    if (!seated) return `At ${landing}`;
    return how.landed === false ? `Flying at ${landing}` : how.landed ? `Landed at ${landing}` : `At ${landing}`;
  }
  if (seated) return how.landed ? `Landed on ${body}` : `Flying at ${body}`;
  return how.locomotion === "eva" ? `EVA near ${body}` : `On ${body}`;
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
  if (v == null) return { value: DASH, unit: unit === "kmh" ? "km/h" : "m/s" };
  return unit === "kmh" ? { value: speed(v * 3.6), unit: "km/h" } : { value: speed(v), unit: "m/s" };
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
  return at <= now ? "Time's up" : duration((at - now) / 1000);
}

/** A distance in space: "40.8 Gm", "95 Mm", "6.7 km", "150 m". */
export function distance(m: number): string {
  const [div, unit] = m >= 1e9 ? [1e9, "Gm"] : m >= 1e6 ? [1e6, "Mm"] : m >= 1e3 ? [1e3, "km"] : [1, "m"];
  const v = m / div;
  return `${v >= 100 || div === 1 ? Math.round(v) : v.toFixed(1)} ${unit}`;
}

/** Short relative time: "now", "12s", "4m", "1h". */
export function since(t: number, now: number): string {
  const s = Math.max(0, Math.round((now - t) / 1000));
  if (s < 3) return "now";
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m`;
  return `${Math.floor(s / 3600)}h`;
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

/** Warning light names, as the header and roster spell them out. */
export const LIGHT_NAMES: Record<string, string> = {
  pwr: "Power",
  wpn: "Weapons",
  thr: "Thrusters",
  shld: "Shields",
  cool: "Cooling",
  qdrv: "Quantum drive",
  radr: "Radar",
  prox: "Proximity",
  hit: "Taking hits",
  misl: "Missile lock",
};

export const ROLE_NAMES: Record<string, string> = {
  pilot: "Pilot",
  copilot: "Co-pilot",
  gunner: "Gunner",
  crew: "Crew",
};
