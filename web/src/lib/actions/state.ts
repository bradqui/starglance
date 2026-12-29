// What a button can show about its action, from the telemetry: on or off, moving, and the
// words either side of a toggle. Unknown stays unknown: a button never pretends.

import { t, type Key } from "../lang/lang.svelte";
import { modeOf } from "../mode";
import type { OperatorMode, Snapshot } from "../types";

export interface ActionState {
  /** true: on (lit); false: off; null: not known now. */
  on: boolean | null;
  /** Changing (gear going down or up). */
  moving?: boolean;
  /** The toggle's two sides, off first. */
  off: string;
  onLabel: string;
  /** The icon when on, when it changes with the state (gear down). */
  onIcon?: string;
}

type Rule = (s: Snapshot, name: string) => Omit<ActionState, "off" | "onLabel"> & { off?: string; onLabel?: string };

/** A part that folds out and back, moving in between. */
const folds =
  (part: "vtol" | "transform"): Rule =>
  (s) => {
    const p = s.ship?.[part] ?? null;
    return { on: p == null ? null : p === "deployed" || p === "deploying", moving: p === "deploying" || p === "retracting" };
  };
/** A flight assist, on when it's in effect. */
const assist =
  (key: "speed_limiter" | "gravity_comp" | "wind_comp" | "stability" | "command" | "ifcs_core" | "esp"): Rule =>
  (s) => ({ on: s.ship?.flight?.[key] ?? null });

const power = (key: string): Rule => (s) => ({ on: s.ship?.power?.[key] ?? null });

// The seat's operator modes, by the word each action uses. Star Citizen 5.0 says which mode
// the seat is in; 4.x doesn't, and those buttons stay unknown.
const OPERATOR: Record<string, OperatorMode> = {
  flight: "flight",
  guns: "combat",
  mining: "mining",
  scan: "scanning",
  refuel: "refuel",
  salvage: "salvage",
  quantum: "quantum_navigation",
};
const operator: Rule = (s, name) => {
  const word = /^v_(?:set|toggle)_(\w+)_mode$/.exec(name)?.[1] ?? "";
  const mode = s.status?.operator ?? null;
  // Without the game's word: in quantum travel you are in quantum mode, and otherwise unknown.
  if (mode == null) return { on: word === "quantum" && s.ship?.flight?.quantum ? true : null };
  return { on: mode === OPERATOR[word] };
};

// The words either side of each toggle, as keys, off first.
type Sides = [off: Key, on: Key];
const UP_DOWN: Sides = ["act.state.gear.up", "act.state.gear.down"];
const OFF_ON: Sides = ["act.state.off", "act.state.on"];

const RULES: [RegExp, Rule, Sides][] = [
  [
    /^v_(toggle|deploy|retract)_landing_system$/,
    (s) => {
      const g = s.ship?.gear ?? null;
      return {
        on: g == null ? null : g === "deployed" || g === "deploying",
        moving: g === "deploying" || g === "retracting",
        onIcon: "down",
      };
    },
    UP_DOWN,
  ],
  [/^v_power_(toggle|set_on|set_off)$/, (s) => ({ on: s.ship?.powered ?? null }), OFF_ON],
  [/^v_power_(toggle|set)_thrusters/, power("engines"), OFF_ON],
  [
    /^v_power_(toggle|set)_shields/,
    (s) => ({ on: s.ship?.shields?.powered ?? s.ship?.power?.shield_generators ?? null }),
    OFF_ON,
  ],
  [/^v_power_(toggle|set)_weapons/, power("weapons"), OFF_ON],
  [
    /^v_ifcs_vector_decoupling_/,
    (s) => ({ on: s.ship?.flight?.coupled == null ? null : !s.ship.flight.coupled }),
    ["act.state.coupled", "act.state.decoupled"],
  ],
  [/^v_ifcs_(toggle_gforce_safety|gsafe_)/, (s) => ({ on: s.ship?.flight?.g_safe ?? null }), OFF_ON],
  [/^v_ifcs_proximity_assist_/, (s) => ({ on: s.ship?.flight?.prox_assist ?? null }), OFF_ON],
  [
    /^v_master_mode_(cycle|set_nav|set_scm)$/,
    (s) => {
      const mode = modeOf(s.ship);
      return { on: mode === "NAV" || mode === "SCM" ? mode === "SCM" : null };
    },
    ["mode.nav", "mode.scm"],
  ],
  [
    /^v_weapon_gimbals_state_/,
    (s) => ({ on: s.weapons?.gimbals_locked ?? null }),
    ["act.state.gimbals.free", "act.state.gimbals.locked"],
  ],
  [/^v_(?:set|toggle)_(flight|guns|mining|scan|refuel|salvage|quantum)_mode$/, operator, OFF_ON],
  // Star Citizen 5.0 says these outright (4.x sends the lights and doors, but not as they are).
  [/^v_lights(_on|_off)?$/, (s) => ({ on: s.ship?.exterior_lights ?? null }), OFF_ON],
  [/^v_(toggle|open|close)_all_doors$/, (s) => ({ on: s.ship?.doors_open ?? null }), ["act.state.doors.closed", "act.state.doors.open"]],
  [
    /^v_(toggle_all_doorlocks|lock_all_doors|unlock_all_doors)$/,
    (s) => ({ on: s.ship?.doors_locked ?? null }),
    ["act.state.locks.unlocked", "act.state.locks.locked"],
  ],
  [/^v_ifcs_toggle_esp$/, assist("esp"), OFF_ON],
  [/^v_vtol_(toggle|on|off)$/, folds("vtol"), ["act.state.off", "act.state.vtol"]],
  [/^v_transform_(cycle|deploy|retract)$/, folds("transform"), ["act.state.fold.folded", "act.state.fold.open"]],
  [/^v_ifcs_speed_limiter_(toggle|on|off)$/, assist("speed_limiter"), OFF_ON],
  [/^v_ifcs_gravity_compensation_(toggle|on|off)$/, assist("gravity_comp"), OFF_ON],
  [/^v_ifcs_wind_compensation_(toggle|on|off)$/, assist("wind_comp"), OFF_ON],
  [/^v_ifcs_stability_(toggle|on|off)$/, assist("stability"), OFF_ON],
  [/^v_ifcs_command_(toggle|on|off)$/, assist("command"), OFF_ON],
  [/^v_ifcs_core_(toggle|on|off)$/, assist("ifcs_core"), OFF_ON],
  [/^v_weapon_staggered_fire_(toggle|on|off)$/, (s) => ({ on: s.weapons?.staggered ?? null }), OFF_ON],
  [/^v_light_amplification_(toggle|on|off)$/, (s) => ({ on: s.ship?.flight?.night_vision ?? null }), OFF_ON],
  [
    /^v_weapon_preset_guns[0-3]$/,
    (s, name) => {
      const group = s.weapons?.group;
      return { on: group == null ? null : group === Number(name.slice(-1)) };
    },
    OFF_ON,
  ],
];

/** Does this action have a state the page can show? */
export function hasState(name: string | null): boolean {
  return !!name && RULES.some(([re]) => re.test(name));
}

/** The action's state now (null snapshot, or not in a ship: unknown). */
export function stateOf(name: string | null, snap: Snapshot | null): ActionState | null {
  if (!name) return null;
  const rule = RULES.find(([re]) => re.test(name));
  if (!rule) return null;
  const [, fn, sides] = rule;
  const off = t(sides[0]);
  const onLabel = t(sides[1]);
  if (!snap) return { on: null, off, onLabel };
  return { off, onLabel, ...fn(snap, name) };
}
