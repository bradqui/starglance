// Crew (spec decision 65): the pages a crewmate sees on someone else's ship. Built from the
// role they were granted and only the actions their grant allows (the hub sends just those):
// a few pages laid out for the job, then the rest of what they may use by category.

import type { CatalogAction } from "./info";
import { freeSpot, type ActionDeck, type DeckItem, type DeckPage } from "./model";
import { t } from "../lang/lang.svelte";
import { hasState } from "./state";

export type CrewRole = "copilot" | "engineer" | "captain" | "custom";

/** Crew Actions: off since decision 254.1, as in the agent and the hub
 * (`starglance_shared.CREW_ACTIONS`). The Crew button and dialog stay hidden while it is. */
export const CREW_ACTIONS = false;

const ROLES: readonly string[] = ["copilot", "engineer", "captain", "custom"] satisfies CrewRole[];

/** A role's name in the language on show (`crew.role.<role>`); null for one this page doesn't know. */
export function crewRoleName(role: string | null | undefined): string | null {
  return role != null && ROLES.includes(role) ? t(`crew.role.${role as CrewRole}`) : null;
}

const FLIGHT = [
  "v_toggle_landing_system",
  "v_master_mode_cycle",
  "v_toggle_qdrive_engagement",
  "v_ifcs_vector_decoupling_toggle",
  "v_ifcs_speed_limiter_toggle",
  "v_ifcs_proximity_assist_toggle",
  "v_toggle_docking_request",
  "v_flightready",
  "v_lights",
  "v_toggle_all_doors",
  "v_scanning_trigger_scan",
  "v_invoke_ping",
  "v_target_hail",
  "v_weapon_countermeasure_decoy_launch",
  "v_weapon_countermeasure_noise_launch",
];
const POWER = [
  "v_power_toggle",
  "v_power_toggle_thrusters",
  "v_power_toggle_shields",
  "v_power_toggle_weapons",
  "v_engineering_assignment_engine_increase",
  "v_engineering_assignment_engine_decrease",
  "v_engineering_assignment_shields_increase",
  "v_engineering_assignment_shields_decrease",
  "v_engineering_assignment_weapons_increase",
  "v_engineering_assignment_weapons_decrease",
  "v_cooler_throttle_up",
  "v_cooler_throttle_down",
];
const SHIELDS = [
  "v_shield_raise_level_forward",
  "v_shield_raise_level_back",
  "v_shield_raise_level_left",
  "v_shield_raise_level_right",
  "v_shield_raise_level_up",
  "v_shield_raise_level_down",
  "v_shield_reset_level",
  "v_weapon_countermeasure_decoy_launch",
  "v_weapon_countermeasure_noise_launch",
];

// Each page by its English name: its id is made from it (`crew-flight`), and it's what
// `name` holds. Shown, it's the key `crew.page.<name, lowercase>` (`named`, for `pageName`).
const LAYOUTS: Record<CrewRole, [string, string[]][]> = {
  copilot: [["Flight", FLIGHT]],
  engineer: [
    ["Power", POWER],
    ["Shields", SHIELDS],
  ],
  captain: [
    ["Flight", FLIGHT],
    ["Power", POWER],
    ["Shields", SHIELDS],
  ],
  custom: [],
};

const COLS = 6;
const ROWS = 3;
const MAX_MORE = 6;
/** The page for actions the game gives no category. */
const MORE = "More";

function fill(id: string, name: string, names: string[]): { page: DeckPage; left: string[] } {
  const page: DeckPage = { id, name, cols: COLS, rows: ROWS, items: [] };
  const left: string[] = [];
  for (const action of names) {
    const toggle = hasState(action);
    const w = toggle ? 2 : 1;
    const spot = freeSpot(page, w, 1);
    if (!spot) {
      left.push(action);
      continue;
    }
    const item: DeckItem = { id: `${id}-${page.items.length}`, kind: toggle ? "toggle" : "button", ...spot, w, h: 1, action };
    page.items.push(item);
  }
  return { page, left };
}

/** The pages for a crewmate: their role's pages, then everything else they may use. */
export function roleDeck(role: CrewRole, actions: CatalogAction[]): ActionDeck {
  const allowed = new Set(actions.map((a) => a.name));
  const used = new Set<string>();
  const pages: DeckPage[] = [];
  for (const [name, wanted] of LAYOUTS[role] ?? []) {
    const names = wanted.filter((n) => allowed.has(n) && !used.has(n));
    if (!names.length) continue;
    const { page } = fill(`crew-${name.toLowerCase()}`, name, names);
    page.named = { key: `crew.page.${name.toLowerCase()}` };
    page.items.forEach((i) => i.action && used.add(i.action));
    pages.push(page);
  }
  // The rest, by the game's own categories, a few pages at most.
  const byCategory = new Map<string, string[]>();
  for (const a of actions) {
    if (used.has(a.name)) continue;
    // "Vehicles - Shields and countermeasures" -> "Shields and countermeasures"
    const key = (a.category || MORE).split(" - ").pop()?.trim() || MORE;
    byCategory.set(key, [...(byCategory.get(key) ?? []), a.name]);
  }
  for (const [category, names] of byCategory) {
    let rest = names;
    let n = 1;
    while (rest.length && pages.length < LAYOUTS[role].length + MAX_MORE) {
      const title = n === 1 ? category : `${category} ${n}`;
      const { page, left } = fill(`crew-more-${pages.length}`, title, rest);
      // (A category is the game's own word, shown as it comes.)
      if (category === MORE) page.named = n === 1 ? { key: "crew.page.more" } : { key: "crew.page.more_n", values: { n: String(n) } };
      else if (n > 1) page.named = { key: "crew.page.numbered", values: { name: category, n: String(n) } };
      pages.push(page);
      rest = left;
      n += 1;
    }
  }
  return { v: 1, pages };
}
