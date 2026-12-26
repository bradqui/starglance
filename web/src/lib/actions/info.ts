// What the page knows about game actions beyond the catalog the agent sends: short names
// for buttons, icons, how a press should feel by default, where an action belongs (the
// picker's filter) and plain-English search.

import type { ItemKind, Treatment } from "./model";

/** One action as the agent's catalog gives it (GET /api/actions). */
export interface CatalogAction {
  name: string;
  label: string;
  description: string;
  category: string;
  keys: string | null;
  /** Whose binding: yours, the game's default, none, or Starglance's own fixed key (decision 281.1). */
  source: "you" | "default" | "none" | "starglance";
  pressable: boolean;
  /** The running game lists it for apps (Star Citizen 5.0): a tap goes through the game's
   * own action call, and needs no key. */
  api?: boolean;
  why: "none" | "stick" | "mouse" | "unpressable" | null;
  shared: boolean;
  states: string[];
  mode: string;
  maps: string[];
  /** The label, description and category in the game's language, where the game isn't in
   * plain English and they differ (decision 376.1): from this PC's agent only, never a
   * hub. For showing and for search; short names, patterns and saved pages go by the
   * English ones above. */
  label_local?: string;
  description_local?: string;
  category_local?: string;
}

/** An action's label as the game shows it: in the game's language where the agent gave
 * one, else the English. */
export function shownLabel(a: Pick<CatalogAction, "label" | "label_local">): string {
  return a.label_local || a.label;
}

/** The same for where the game files it ("Vehicles - Cockpit"). */
export function shownCategory(a: Pick<CatalogAction, "category" | "category_local">): string {
  return a.category_local || a.category;
}

export interface Catalog {
  channel: string | null;
  actions: CatalogAction[];
  report: { total: number; pressable: number; stick: number; mouse: number; none: number; shared: number; api?: number } | null;
}

/** Why there's no list at all, which isn't the same as an action the game doesn't have
 * (issue #256): `tag` for a button, `note` for over them. Null when there is one. */
export function noList(c: Catalog | null): { tag: string; note: string } | null {
  if (!c || c.actions.length) return null;
  if (!c.channel) return { tag: "No game found", note: "Starglance can't find Star Citizen on the PC, so there's nothing for these buttons to use." };
  return {
    tag: "Can't read game files",
    note: "Starglance can't read the game's files right now. If the game is updating, your buttons will come back by themselves once it's done.",
  };
}

// -- short names for buttons

const SHORT: Record<string, string> = {
  v_toggle_landing_system: "Gear",
  v_deploy_landing_system: "Gear down",
  v_retract_landing_system: "Gear up",
  v_flightready: "Flight ready",
  v_atc_request: "Contact ATC", // landing, takeoff, docking: whatever the tower handles
  v_toggle_all_doors: "Doors",
  v_open_all_doors: "Open doors",
  v_close_all_doors: "Close doors",
  v_toggle_all_doorlocks: "Door locks",
  v_lights: "Lights",
  v_lights_on: "Lights on",
  v_lights_off: "Lights off",
  v_power_toggle: "Power",
  v_power_toggle_thrusters: "Engines",
  v_power_toggle_shields: "Shields",
  v_power_toggle_weapons: "Weapons",
  v_toggle_scan_mode: "Scan",
  v_toggle_mining_mode: "Mining",
  v_toggle_quantum_mode: "Quantum",
  v_set_quantum_mode: "Quantum",
  v_toggle_qdrive_engagement: "Engage QT",
  v_view_cycle_fwd: "Camera",
  thirdperson: "3rd person",
  free_thirdperson_camera: "Free look",
  sg_screenshot: "Screenshot", // Starglance's own: the game's Print Screen (decision 281.1)
  foip_pushtotalk: "Talk",
  foip_pushtotalk_proximity: "Talk nearby",
  v_starmap: "Map",
  mobiglas: "mobiGlas",
  pl_exit: "Exit seat",
  notification_accept: "Accept",
  notification_decline: "Decline",
  ui_notification_accept: "Accept",
  ui_notification_decline: "Decline",
  toggle_chat: "Chat",
  v_engineering_assignment_weapons_increase: "Weapons +",
  v_engineering_assignment_weapons_decrease: "Weapons −",
  v_engineering_assignment_engine_increase: "Engines +",
  v_engineering_assignment_engine_decrease: "Engines −",
  v_engineering_assignment_shields_increase: "Shields +",
  v_engineering_assignment_shields_decrease: "Shields −",
  v_engineering_assignment_reset: "Reset power",
  v_shield_raise_level_forward: "Front",
  v_shield_raise_level_back: "Back",
  v_shield_raise_level_left: "Left",
  v_shield_raise_level_right: "Right",
  v_shield_raise_level_up: "Top",
  v_shield_raise_level_down: "Bottom",
  v_shield_reset_level: "Reset",
  v_weapon_gimbals_state_toggle: "Gimbals",
  v_target_cycle_hostile_reset: "Nearest hostile",
  v_target_cycle_hostile_fwd: "Next hostile",
  v_target_lock_selected: "Lock target",
  v_target_unlock: "Unlock",
  v_weapon_countermeasure_decoy_launch: "Decoys",
  v_weapon_countermeasure_decoy_launch_panic: "Panic decoys",
  v_weapon_countermeasure_noise_launch: "Noise",
  v_master_mode_cycle: "Mode",
  v_master_mode_set_nav: "NAV",
  v_master_mode_set_scm: "SCM",
  toggle_flashlight: "Flashlight",
  visor_wipe: "Visor wipe",
  respawn: "Respawn",
  force_respawn: "Respawn",
  downedRevivalRequest: "Rescue",
  v_eject: "Eject",
  v_emergency_exit: "Emergency exit",
  v_jettison_volatile_cargo: "Jettison",
  v_vtol_toggle: "VTOL",
  v_ifcs_vector_decoupling_toggle: "Decoupled",
  v_ifcs_toggle_gforce_safety: "G-safe",
  v_ifcs_proximity_assist_toggle: "Proximity",
  v_ifcs_toggle_esp: "ESP",
  v_ifcs_speed_limiter_toggle: "Limiter",
  v_toggle_jump_request: "Request jump",
  v_target_hail: "Hail",
  v_invoke_ping: "Ping",
  v_scanning_trigger_scan: "Scan",
};

/** A short name for a button: ours, or the game's label without "(Toggle)" and the like. */
export function shortName(name: string | null, label?: string, max = 22): string {
  if (!name) return "Pick an action";
  if (Object.hasOwn(SHORT, name)) return SHORT[name]; // (a file's "constructor" isn't one)
  const clean = (label || name)
    .replace(/\s*\((toggle|tap|hold|short press|long press|toggle, hold)\)\s*/gi, " ")
    .replace(/^(toggle|enable \/ disable)\s+/i, "")
    .trim();
  return clean.length > max ? `${clean.slice(0, max - 1)}…` : clean;
}

// -- icons (16×16 strokes, like the Activity icons)

export const ICONS: Record<string, string> = {
  gear: "M8 1.5v6.5 M5 4.5h6 M8 8l-3 3.5 M8 10.5a2 2 0 1 0 0 4a2 2 0 1 0 0-4z",
  power: "M8 1.5v6 M4.5 4a5 5 0 1 0 7 0",
  engine: "M3 4.5h6l4 3.5-4 3.5H3z M13 8h1.5 M1.5 6.5v3",
  shield: "M8 1.5 13.5 4v4c0 3.5-2.5 5.5-5.5 6.5C5 13.5 2.5 11.5 2.5 8V4z",
  weapon: "M2.5 13.5l7-7 M9.5 2.5h4v4l-4 3-3-3z",
  lights: "M6 4a4 4 0 0 0 0 8z M9 5h5 M9 8h5.5 M9 11h5",
  door: "M3.5 14.5v-13h9v13 M1.5 14.5h13 M10 8h.1",
  lock: "M4 7.5h8v7H4z M5.5 7.5V5a2.5 2.5 0 0 1 5 0v2.5",
  quantum: "M1.5 8h4 M4 5.5 6.5 8 4 10.5 M8 8h6.5 M11.5 5l3 3-3 3",
  ready: "M8 1.5v6 M4.5 4a5 5 0 1 0 7 0 M10 11l2 2 3-3.5",
  atc: "M8 14.5V7 M5 4.5a4 4 0 0 1 6 0 M3 2.5a7 7 0 0 1 10 0 M6 14.5h4",
  scan: "M8 8 13 4 M8 1.5a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13z M8 4.5a3.5 3.5 0 1 0 0 7a3.5 3.5 0 1 0 0-7z",
  mining: "M2 14 9 7 M7 3.5c3-2 6-1 7.5 1.5C12 4 10 4.5 9 6",
  salvage: "M3 3l10 10 M13 3 3 13 M8 1.5v3 M8 11.5v3",
  decoy: "M8 14.5V8 M8 8 4 3 M8 8l4-5 M8 8 2 6.5 M8 8l6-1.5",
  noise: "M2 8h1.5l1.5-4 2 8 2-10 2 8 1.5-2H14",
  talk: "M6 2.5h4v6.5H6z M3.5 7.5a4.5 4.5 0 0 0 9 0 M8 12v2.5",
  camera: "M1.5 4.5h9v7h-9z M10.5 7l4-2v6l-4-2",
  screenshot: "M1.5 5V1.5H5 M11 1.5h3.5V5 M14.5 11v3.5H11 M5 14.5H1.5V11 M8 5.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5z",
  map: "M1.5 3.5 5.5 2l5 1.5 4-1.5v10.5l-4 1.5-5-1.5-4 1.5z M5.5 2v10.5 M10.5 3.5V14",
  mobi: "M4.5 1.5h7v13h-7z M7 12.5h2",
  chat: "M2 3h12v8H7l-3 3v-3H2z",
  accept: "M3 8.5l3 3 7-7",
  decline: "M3.5 3.5l9 9 M12.5 3.5l-9 9",
  exit: "M10 3h3v10h-3 M7 5 4 8l3 3 M4 8h7",
  eject: "M8 1.5 13 7H3z M3 10.5h10 M3 13.5h10",
  alarm: "M8 2.5 14.5 13.5h-13z M8 6.5v3.2 M8 11.6v.1",
  respawn: "M13 6A5.5 5.5 0 0 0 3 5 M3 10a5.5 5.5 0 0 0 10 1 M13 2.5V6H9.5 M3 13.5V10h3.5",
  beacon: "M8 9.5v5 M5.5 6.5a3.5 3.5 0 0 1 5 0 M3.5 4.5a6.5 6.5 0 0 1 9 0 M8 8.5h.1",
  flashlight: "M5 5.5h6l-1.5 4h-3z M6.5 9.5h3v5h-3z M8 1.5v2 M3.5 3l1 1 M12.5 3l-1 1",
  visor: "M2.5 8a5.5 5.5 0 0 1 11 0v3.5h-11z M4.5 8.5h7",
  target: "M8 1.5v4 M8 10.5v4 M1.5 8h4 M10.5 8h4 M8 5a3 3 0 1 0 0 6A3 3 0 1 0 8 5z",
  lockon: "M2.5 5V2.5H5 M11 2.5h2.5V5 M13.5 11v2.5H11 M5 13.5H2.5V11 M8 6a2 2 0 1 0 0 4a2 2 0 1 0 0-4z",
  gimbal: "M8 2a6 6 0 1 0 0 12A6 6 0 1 0 8 2z M8 5.5v5 M5.5 8h5",
  mode: "M2 5h9 M8 2l3 3-3 3 M14 11H5 M8 8l-3 3 3 3",
  reset: "M13 6A5.5 5.5 0 0 0 3 5 M3 10a5.5 5.5 0 0 0 10 1 M13 2.5V6H9.5 M3 13.5V10h3.5",
  up: "M8 13V3 M4 7l4-4 4 4",
  down: "M8 3v10 M4 9l4 4 4-4",
  left: "M13 8H3 M7 4 3 8l4 4",
  right: "M3 8h10 M9 4l4 4-4 4",
  plus: "M8 3v10 M3 8h10",
  minus: "M3 8h10",
  vtol: "M8 2.5v11 M4 6.5 8 2.5l4 4 M3 13.5h10",
  cargo: "M2.5 5.5h11v8h-11z M2.5 5.5 4 2.5h8l1.5 3 M8 8v3",
  hail: "M3 3.5h10v6H8l-3 3v-3H3z M6 6.5h4",
  dot: "M8 6a2 2 0 1 1 0 4a2 2 0 1 1 0-4z",
};

const ICON_RULES: [RegExp, string][] = [
  [/screenshot/, "screenshot"],
  [/landing_system|_gear/, "gear"],
  [/flightready/, "ready"],
  [/atc_|docking_request/, "atc"],
  [/doorlock|portlock|lock_all|unlock_all/, "lock"],
  [/door/, "door"],
  [/^v_lights|headlight/, "lights"],
  [/flashlight/, "flashlight"],
  [/assignment_.*_increase|_increase$|raise_level_up/, "plus"],
  [/assignment_.*_decrease|_decrease$|raise_level_down/, "minus"],
  [/assignment_reset|reset_level|_reset$/, "reset"],
  [/raise_level_forward/, "up"],
  [/raise_level_back/, "down"],
  [/raise_level_left/, "left"],
  [/raise_level_right/, "right"],
  [/thruster|engine/, "engine"],
  [/shield/, "shield"],
  [/power/, "power"],
  [/weapon_gimbal|gimbal/, "gimbal"],
  [/countermeasure_decoy/, "decoy"],
  [/countermeasure_noise/, "noise"],
  [/target_lock|lock_selected|toggle_lock_index/, "lockon"],
  [/target/, "target"],
  [/weapon/, "weapon"],
  [/quantum|qdrive|jump_request/, "quantum"],
  [/scan|ping/, "scan"],
  [/mining/, "mining"],
  [/salvage|tractor/, "salvage"],
  [/pushtotalk|voip|foip/, "talk"],
  [/view_cycle|camera|view_mode|thirdperson/, "camera"],
  [/starmap/, "map"],
  [/mobiglas/, "mobi"],
  [/chat/, "chat"],
  [/accept/, "accept"],
  [/decline|reject/, "decline"],
  [/eject/, "eject"],
  [/emergency/, "alarm"],
  [/exit/, "exit"],
  [/spawn|regen/, "respawn"],
  [/revival|rescue|beacon/, "beacon"],
  [/visor|helmet/, "visor"],
  [/master_mode|operator_mode|_mode$/, "mode"],
  [/vtol|transform/, "vtol"],
  [/jettison|cargo/, "cargo"],
  [/hail/, "hail"],
];

export function iconFor(name: string | null, chosen?: string): string {
  if (chosen && Object.hasOwn(ICONS, chosen)) return chosen;
  if (!name) return "dot";
  const n = name.toLowerCase();
  return ICON_RULES.find(([re]) => re.test(n))?.[1] ?? "dot";
}

// -- how a press feels, by default

// What can't be undone: a guarded switch when placed, hold to arm if made a plain button.
const GUARD = /^(v_eject|v_emergency_exit|respawn|force_respawn|incapacitatedrespawn|downedrevivalrequest|v_jettison_volatile_cargo)$/i;
export const cantUndo = (name: string | null): boolean => !!name && GUARD.test(name);
const ARM = /^(v_power_toggle|v_power_set_off|v_power_toggle_thrusters|v_power_set_thrusters_off|v_toggle_qdrive_engagement|pl_exit|v_toggle_jump_request)$/;
const REPEAT = /assignment_.*_(increase|decrease)$|raise_level_|speed_limiter_(up|down)|scan_focus_level|_increase$|_decrease$/;
const HOLD_MODES = new Set(["hold", "all", "hold_no_retrigger", "delayed_hold", "delayed_hold_long", "delayed_hold_no_retrigger"]);

export function defaultTreatment(name: string | null, mode?: string): Treatment {
  if (!name) return "tap";
  if (GUARD.test(name) || ARM.test(name)) return "arm";
  if (/pushtotalk/.test(name) || (mode && HOLD_MODES.has(mode) && !/respawn|revival/i.test(name))) return "hold";
  if (REPEAT.test(name)) return "repeat";
  return "tap";
}

/** What a freshly placed item of each kind should be, given an action. */
export function suggestedKind(name: string, hasState: boolean): ItemKind {
  if (GUARD.test(name)) return "guarded";
  if (hasState) return "toggle";
  return "button";
}

/** A rocker's other half: an action's opposite, when there is one. */
export function opposite(name: string): string | null {
  const pairs: [RegExp, string, string][] = [
    [/_increase$/, "_increase", "_decrease"],
    [/_decrease$/, "_decrease", "_increase"],
    [/_on$/, "_on", "_off"],
    [/_off$/, "_off", "_on"],
    [/_up$/, "_up", "_down"],
    [/_down$/, "_down", "_up"],
    [/_fwd$/, "_fwd", "_back"],
  ];
  for (const [re, a, b] of pairs) if (re.test(name)) return name.replace(new RegExp(`${a}$`), b);
  return null;
}

// -- where an action belongs (the picker's filter)

export type Context = "all" | "ship" | "combat" | "ground" | "foot" | "work" | "comms";
export const CONTEXTS: { id: Context; name: string }[] = [
  { id: "all", name: "Everything" },
  { id: "ship", name: "Flying" },
  { id: "combat", name: "Combat" },
  { id: "work", name: "Mining, salvage, scanning" },
  { id: "ground", name: "Ground vehicles" },
  { id: "foot", name: "On foot" },
  { id: "comms", name: "Voice and prompts" },
];
const MAP_CONTEXT: [RegExp, Exclude<Context, "all">][] = [
  [/^spaceship_(weapons|missiles|defensive|targeting|targeting_advanced|auto_weapons)$|^turret_/, "combat"],
  [/^spaceship_(mining|salvage|scanning|docking)$|^mining$|^tractor_beam$/, "work"],
  [/^vehicle_(driver|general)$/, "ground"],
  [/^spaceship_|^seat_general$|^vehicle_mfd$|^lights_controller$/, "ship"],
  [/^(player|prone|incapacitated|zero_gravity_eva|zero_gravity_traversal|player_emotes|player_choice)$/, "foot"],
  [/^(player_input_optical_tracking|ui_notification|default|spaceship_target_hailing)$/, "comms"],
];

export function contextsOf(a: Pick<CatalogAction, "maps">): Set<Context> {
  const out = new Set<Context>();
  for (const m of a.maps) {
    const hit = MAP_CONTEXT.find(([re]) => re.test(m)); // each map in one group: the first
    if (hit) out.add(hit[1]);
  }
  return out;
}

// -- plain-English search

const SYNONYMS: Record<string, string[]> = {
  gear: ["landing system"],
  wheels: ["landing system"],
  talk: ["push to talk"],
  voice: ["push to talk", "voip"],
  radio: ["push to talk", "voip"],
  mic: ["push to talk"],
  guns: ["weapons"],
  engines: ["thrusters", "engine"],
  thrusters: ["engine"],
  map: ["starmap", "map"],
  flare: ["decoy"],
  flares: ["decoy"],
  chaff: ["noise"],
  qt: ["quantum"],
  jump: ["quantum", "jump"],
  tower: ["atc", "request landing"],
  atc: ["request landing"],
  land: ["atc", "request landing", "landing"],
  takeoff: ["atc"],
  dock: ["atc", "docking"],
  docking: ["atc"],
  headlights: ["headlights"],
  torch: ["flashlight"],
  door: ["doors"],
  hatch: ["doors"],
  camera: ["view", "camera"],
  screenshot: ["screenshot"],
  picture: ["screenshot"],
  print: ["screenshot"],
  capture: ["screenshot"],
  view: ["camera", "view"],
  start: ["flight / systems ready", "power"],
  startup: ["flight / systems ready"],
  shields: ["shield"],
  target: ["lock", "target"],
  enemy: ["hostile"],
  phone: ["mobiglas"],
  beacon: ["rescue"],
  die: ["respawn", "re-spawn"],
};

function words(s: string): string[] {
  return s
    .toLowerCase()
    .replace(/[_/()\-–,.]+/g, " ")
    .split(/\s+/)
    .filter(Boolean);
}

/** Actions matching the words you typed (every word must match something), best first:
 * a word in the button name or the game's label counts most. The game's own words in its
 * language (`label_local` and the rest) are searched beside the English ones. */
export function search(actions: CatalogAction[], query: string, context: Context = "all"): CatalogAction[] {
  const q = words(query);
  const pool = context === "all" ? actions : actions.filter((a) => contextsOf(a).has(context));
  if (!q.length) return pool;
  const scored: [number, CatalogAction][] = [];
  for (const a of pool) {
    const short = shortName(a.name, a.label).toLowerCase();
    const label = (a.label_local ? `${a.label} ${a.label_local}` : a.label).toLowerCase();
    const local = a.description_local || a.category_local ? ` ${a.description_local ?? ""} ${a.category_local ?? ""}` : "";
    const rest = `${a.description} ${a.category} ${a.name.replace(/_/g, " ")}${local}`.toLowerCase();
    let score = 0;
    let all = true;
    for (const w of q) {
      const alts = [w, ...(SYNONYMS[w] ?? [])];
      const hit = (s: string) => alts.some((x) => s.includes(x));
      if (hit(short)) score += 4;
      else if (hit(label)) score += 3;
      else if (hit(rest)) score += 1;
      else {
        all = false;
        break;
      }
    }
    // Ours first (the actions people mean), then ones you can press, then shorter names.
    if (all) scored.push([score + (SHORT[a.name] ? 2 : 0) + (a.pressable ? 0.5 : 0) - a.label.length / 400, a]);
  }
  return scored.sort((x, y) => y[0] - x[0]).map(([, a]) => a);
}
