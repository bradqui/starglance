// What a button can show about its action, from the telemetry: on or off, moving, and the
// words either side of a toggle. Unknown stays unknown: a button never pretends.

import type { Snapshot } from "../types";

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

type Rule = (s: Snapshot) => Omit<ActionState, "off" | "onLabel"> & { off?: string; onLabel?: string };

const power = (key: string): Rule => (s) => ({ on: s.ship?.power?.[key] ?? null });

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
    /^v_master_mode_(cycle|set_nav|set_scm)/,
    (s) => ({ on: s.ship?.master_mode == null ? null : s.ship.master_mode === "SCM" }),
    ["NAV", "SCM"],
  ],
  [
    /^v_weapon_gimbals_state_/,
    (s) => ({ on: s.weapons?.gimbals_locked ?? null }),
    ["Gimbal", "Locked"],
  ],
  [/^v_(toggle|set)_quantum_mode$/, (s) => ({ on: s.ship?.flight?.quantum ?? null }), ["Off", "QT"]],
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
  return { off, onLabel, ...fn(snap) };
}
