// The ready-made pages: General, Flight, Ship combat and On foot, from the Stream Deck pages
// players use. "Restore the ready-made pages" brings these back.

import { maybe, t, type Key } from "../lang/lang.svelte";
import { english, type ActionDeck, type DeckItem, type DeckPage, type ItemKind, type Treatment } from "./model";

type Spec = [action: string | null, x: number, y: number, w?: number, h?: number, kind?: ItemKind, opts?: Partial<DeckItem>];

/** The ready-made pages' names, by page id, and the labels a few of their buttons come
 * with, by button id. They're kept in the player's file in English (`english`), as they
 * always were, and shown in the page's language by `pageName` and `itemLabel`. */
const NAMES: Record<string, Key> = {
  general: "actpage.general.name",
  flight: "actpage.flight.name",
  combat: "actpage.combat.name",
  foot: "actpage.foot.name",
};
const LABELS: Record<string, Key> = {
  "combat-0": "actpage.combat.weapons",
  "combat-1": "actpage.combat.engines",
  "combat-2": "actpage.combat.shields",
};
/** The names given to a page nobody named: a new one, and one whose name was emptied. */
const GIVEN: Key[] = ["actions.page.new", "actions.page.unnamed"];

function page(id: string, cols: number, rows: number, specs: Spec[]): DeckPage {
  return {
    id,
    name: english(NAMES[id]),
    cols,
    rows,
    items: specs.map(([action, x, y, w = 1, h = 1, kind = "button", opts = {}], i) => ({
      id: `${id}-${i}`,
      kind,
      x,
      y,
      w,
      h,
      action,
      ...opts,
      ...(Object.hasOwn(LABELS, `${id}-${i}`) ? { label: english(LABELS[`${id}-${i}`]) } : {}),
    })),
  };
}

const how = (treatment: Treatment) => ({ treatment });

/** A page's name as it's shown. A name Starglance gave (a ready-made page's, a new page's)
 * is in the page's language for as long as the player hasn't typed another, and what the
 * player typed is shown as typed. The file keeps the English either way. */
export function pageName(p: Pick<DeckPage, "id" | "name" | "named">): string {
  if (p.named) return maybe(p.named.key, p.named.values) ?? p.name;
  const ready = Object.hasOwn(NAMES, p.id) ? NAMES[p.id] : null;
  if (ready && p.name === english(ready)) return t(ready);
  const given = GIVEN.find((key) => p.name === english(key));
  return given ? t(given) : p.name;
}

/** The ready-made pages' names, as they're shown. */
export const readyNames = (): string[] => Object.values(NAMES).map((key) => t(key));

/** The label the player gave a button, as it's shown: the same for the labels the
 * ready-made pages come with. Undefined when it has none. */
export function itemLabel(item: { id?: string; label?: string }): string | undefined {
  const ready = item.label && item.id !== undefined && Object.hasOwn(LABELS, item.id) ? LABELS[item.id] : null;
  return ready && item.label === english(ready) ? t(ready) : item.label;
}

export function readyPages(): DeckPage[] {
  return [
    page("general", 6, 2, [
      ["foip_pushtotalk", 0, 0, 2, 2, "button", how("hold")],
      ["notification_accept", 2, 0],
      ["notification_decline", 3, 0],
      ["v_starmap", 4, 0],
      ["toggle_chat", 5, 0],
      ["v_view_cycle_fwd", 2, 1, 2, 1],
      ["pl_exit", 4, 1, 2, 1, "button", how("arm")],
    ]),
    page("flight", 6, 3, [
      ["v_flightready", 0, 0, 2, 1],
      ["v_power_toggle", 2, 0, 2, 1, "toggle", how("arm")],
      ["v_power_toggle_thrusters", 4, 0, 2, 1, "toggle", how("arm")],
      ["v_toggle_landing_system", 0, 1, 2, 1, "toggle"],
      ["v_toggle_all_doors", 2, 1],
      ["v_lights", 3, 1],
      ["v_atc_request", 4, 1],
      ["v_toggle_quantum_mode", 5, 1],
      ["foip_pushtotalk", 0, 2, 1, 1, "button", how("hold")],
      ["v_toggle_scan_mode", 1, 2],
      ["v_toggle_mining_mode", 2, 2],
      ["v_view_cycle_fwd", 3, 2],
      ["v_starmap", 4, 2],
      ["pl_exit", 5, 2, 1, 1, "button", how("arm")],
    ]),
    page("combat", 6, 4, [
      // (The three rockers' labels are LABELS', by their place here.)
      ["v_engineering_assignment_weapons_increase", 0, 0, 1, 2, "rocker", { action2: "v_engineering_assignment_weapons_decrease" }],
      ["v_engineering_assignment_engine_increase", 1, 0, 1, 2, "rocker", { action2: "v_engineering_assignment_engine_decrease" }],
      ["v_engineering_assignment_shields_increase", 2, 0, 1, 2, "rocker", { action2: "v_engineering_assignment_shields_decrease" }],
      ["v_shield_raise_level_forward", 4, 0],
      ["v_shield_raise_level_left", 3, 1],
      ["v_shield_reset_level", 4, 1],
      ["v_shield_raise_level_right", 5, 1],
      ["v_shield_raise_level_back", 4, 2],
      ["v_engineering_assignment_reset", 0, 2],
      ["v_weapon_gimbals_state_toggle", 1, 2],
      ["v_master_mode_cycle", 2, 2],
      ["v_weapon_countermeasure_decoy_launch", 0, 3, 2, 1],
      ["v_target_cycle_hostile_reset", 2, 3],
      ["v_target_lock_selected", 3, 3],
      ["v_view_cycle_fwd", 4, 3],
    ]),
    page("foot", 6, 2, [
      ["foip_pushtotalk", 0, 0, 1, 2, "button", how("hold")],
      ["toggle_flashlight", 1, 0],
      ["visor_wipe", 2, 0],
      ["thirdperson", 3, 0],
      ["pl_exit", 4, 0, 1, 1, "button", how("arm")],
      ["v_eject", 5, 0, 1, 1, "guarded"],
      ["notification_accept", 1, 1],
      ["notification_decline", 2, 1],
      ["respawn", 4, 1, 1, 1, "guarded"],
      ["downedRevivalRequest", 5, 1, 1, 1, "guarded"],
    ]),
  ];
}

export function readyDeck(): ActionDeck {
  return { v: 1, pages: readyPages() };
}
