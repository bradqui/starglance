// What a button can show about its action, from the telemetry: on or off, moving, and the
// words either side of a toggle. Unknown stays unknown: a button never pretends.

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

const RULES: [RegExp, Rule, [string, string]][] = [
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
    ["Up", "Down"],
  ],
  [/^v_power_(toggle|set_on|set_off)$/, (s) => ({ on: s.ship?.powered ?? null }), ["Off", "On"]],
  [/^v_power_(toggle|set)_thrusters/, power("engines"), ["Off", "On"]],
  [
    /^v_power_(toggle|set)_shields/,
    (s) => ({ on: s.ship?.shields?.powered ?? s.ship?.power?.shield_generators ?? null }),
    ["Off", "On"],
  ],
  [/^v_power_(toggle|set)_weapons/, power("weapons"), ["Off", "On"]],
  [
    /^v_ifcs_vector_decoupling_/,
    (s) => ({ on: s.ship?.flight?.coupled == null ? null : !s.ship.flight.coupled }),
    ["Coupled", "Decoupled"],
  ],
  [/^v_ifcs_(toggle_gforce_safety|gsafe_)/, (s) => ({ on: s.ship?.flight?.g_safe ?? null }), ["Off", "On"]],
  [/^v_ifcs_proximity_assist_/, (s) => ({ on: s.ship?.flight?.prox_assist ?? null }), ["Off", "On"]],
  [
    /^v_master_mode_(cycle|set_nav|set_scm)$/,
    (s) => {
      const mode = modeOf(s.ship);
      return { on: mode === "NAV" || mode === "SCM" ? mode === "SCM" : null };
    },
    ["NAV", "SCM"],
  ],
  [
    /^v_weapon_gimbals_state_/,
    (s) => ({ on: s.weapons?.gimbals_locked ?? null }),
    ["Gimbal", "Locked"],
  ],
  [/^v_(?:set|toggle)_(flight|guns|mining|scan|refuel|salvage|quantum)_mode$/, operator, ["Off", "On"]],
  // Star Citizen 5.0 says these outright (4.x sends the lights and doors, but not as they are).
  [/^v_lights(_on|_off)?$/, (s) => ({ on: s.ship?.exterior_lights ?? null }), ["Off", "On"]],
  [/^v_(toggle|open|close)_all_doors$/, (s) => ({ on: s.ship?.doors_open ?? null }), ["Closed", "Open"]],
  [
    /^v_(toggle_all_doorlocks|lock_all_doors|unlock_all_doors)$/,
    (s) => ({ on: s.ship?.doors_locked ?? null }),
    ["Unlocked", "Locked"],
  ],
  [/^v_ifcs_toggle_esp$/, assist("esp"), ["Off", "On"]],
  [/^v_vtol_(toggle|on|off)$/, folds("vtol"), ["Off", "VTOL"]],
  [/^v_transform_(cycle|deploy|retract)$/, folds("transform"), ["Folded", "Open"]],
  [/^v_ifcs_speed_limiter_(toggle|on|off)$/, assist("speed_limiter"), ["Off", "On"]],
  [/^v_ifcs_gravity_compensation_(toggle|on|off)$/, assist("gravity_comp"), ["Off", "On"]],
  [/^v_ifcs_wind_compensation_(toggle|on|off)$/, assist("wind_comp"), ["Off", "On"]],
  [/^v_ifcs_stability_(toggle|on|off)$/, assist("stability"), ["Off", "On"]],
  [/^v_ifcs_command_(toggle|on|off)$/, assist("command"), ["Off", "On"]],
  [/^v_ifcs_core_(toggle|on|off)$/, assist("ifcs_core"), ["Off", "On"]],
  [/^v_weapon_staggered_fire_(toggle|on|off)$/, (s) => ({ on: s.weapons?.staggered ?? null }), ["Off", "On"]],
  [/^v_light_amplification_(toggle|on|off)$/, (s) => ({ on: s.ship?.flight?.night_vision ?? null }), ["Off", "On"]],
  [
    /^v_weapon_preset_guns[0-3]$/,
    (s, name) => {
      const group = s.weapons?.group;
      return { on: group == null ? null : group === Number(name.slice(-1)) };
    },
    ["Off", "On"],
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
  const [, fn, [off, onLabel]] = rule;
  if (!snap) return { on: null, off, onLabel };
  return { off, onLabel, ...fn(snap, name) };
}
