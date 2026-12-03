// The ready-made pages: General, Flight, Ship combat and On foot, from the Stream Deck pages
// players use. "Restore the ready-made pages" brings these back.

import type { ActionDeck, DeckItem, DeckPage, ItemKind, Treatment } from "./model";

type Spec = [action: string | null, x: number, y: number, w?: number, h?: number, kind?: ItemKind, opts?: Partial<DeckItem>];

function page(id: string, name: string, cols: number, rows: number, specs: Spec[]): DeckPage {
  return {
    id,
    name,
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
    })),
  };
}

const t = (treatment: Treatment) => ({ treatment });

export function readyPages(): DeckPage[] {
  return [
    page("general", "General", 6, 2, [
      ["foip_pushtotalk", 0, 0, 2, 2, "button", t("hold")],
      ["notification_accept", 2, 0],
      ["notification_decline", 3, 0],
      ["v_starmap", 4, 0],
      ["toggle_chat", 5, 0],
      ["v_view_cycle_fwd", 2, 1, 2, 1],
      ["pl_exit", 4, 1, 2, 1, "button", t("arm")],
    ]),
    page("flight", "Flight", 6, 3, [
      ["v_flightready", 0, 0, 2, 1],
      ["v_power_toggle", 2, 0, 2, 1, "toggle", t("arm")],
      ["v_power_toggle_thrusters", 4, 0, 2, 1, "toggle", t("arm")],
      ["v_toggle_landing_system", 0, 1, 2, 1, "toggle"],
      ["v_toggle_all_doors", 2, 1],
      ["v_lights", 3, 1],
      ["v_atc_request", 4, 1],
      ["v_toggle_quantum_mode", 5, 1],
      ["foip_pushtotalk", 0, 2, 1, 1, "button", t("hold")],
      ["v_toggle_scan_mode", 1, 2],
      ["v_toggle_mining_mode", 2, 2],
      ["v_view_cycle_fwd", 3, 2],
      ["v_starmap", 4, 2],
      ["pl_exit", 5, 2, 1, 1, "button", t("arm")],
    ]),
    page("combat", "Ship combat", 6, 4, [
      ["v_engineering_assignment_weapons_increase", 0, 0, 1, 2, "rocker", { action2: "v_engineering_assignment_weapons_decrease", label: "Weapons" }],
      ["v_engineering_assignment_engine_increase", 1, 0, 1, 2, "rocker", { action2: "v_engineering_assignment_engine_decrease", label: "Engines" }],
      ["v_engineering_assignment_shields_increase", 2, 0, 1, 2, "rocker", { action2: "v_engineering_assignment_shields_decrease", label: "Shields" }],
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
    page("foot", "On foot", 6, 2, [
      ["foip_pushtotalk", 0, 0, 1, 2, "button", t("hold")],
      ["toggle_flashlight", 1, 0],
      ["visor_wipe", 2, 0],
      ["thirdperson", 3, 0],
      ["pl_exit", 4, 0, 1, 1, "button", t("arm")],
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
