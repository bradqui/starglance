import { describe, expect, it } from "vitest";
import { roleDeck } from "./crew";
import { readyDeck } from "./defaults";
import { contextsOf, defaultTreatment, iconFor, noList, opposite, search, shortName, suggestedKind, type CatalogAction } from "./info";
import { fits, freeSpot, parseDeck, type DeckPage } from "./model";
import { hasState, stateOf } from "./state";
import type { Snapshot } from "../types";

const page = (items: DeckPage["items"] = []): DeckPage => ({ id: "p", name: "P", cols: 4, rows: 2, items });
const at = (x: number, y: number, w = 1, h = 1) => ({ x, y, w, h });

describe("the grid", () => {
  it("an item fits inside the page and over no other", () => {
    const p = page([{ id: "a", kind: "button", ...at(0, 0, 2, 1), action: null }]);
    expect(fits(p, at(2, 0))).toBe(true);
    expect(fits(p, at(1, 0))).toBe(false);
    expect(fits(p, at(1, 0), "a")).toBe(true); // moving itself
    expect(fits(p, at(3, 0, 2, 1))).toBe(false); // off the edge
    expect(fits(p, at(0, 1, 4, 1))).toBe(true);
    expect(fits(p, at(0, 2))).toBe(false);
  });
  it("finds the first free spot in reading order", () => {
    const p = page([{ id: "a", kind: "button", ...at(0, 0, 3, 1), action: null }]);
    expect(freeSpot(p, 1, 1)).toEqual({ x: 3, y: 0 });
    expect(freeSpot(p, 2, 1)).toEqual({ x: 0, y: 1 });
    expect(freeSpot(p, 4, 2)).toBeNull();
  });
});

describe("pages as the agent keeps them", () => {
  it("keeps what's good and drops what isn't", () => {
    const d = parseDeck({
      pages: [
        {
          id: "x",
          name: "Mine",
          cols: 3,
          rows: 2,
          items: [
            { id: "a", kind: "toggle", x: 0, y: 0, w: 2, h: 1, action: "v_lights", treatment: "arm" },
            { id: "b", kind: "button", x: 1, y: 0, w: 1, h: 1, action: "v_overlaps" },
            { id: "c", kind: "laser", x: 2, y: 1, w: 1, h: 1, action: "v_lights", treatment: "macro" },
            "junk",
          ],
        },
        null,
      ],
    });
    expect(d?.pages).toHaveLength(1);
    const [a] = d!.pages[0].items;
    expect(d!.pages[0].items).toHaveLength(1);
    expect(d!.pages[0].other).toHaveLength(1); // a kind from a newer version, perhaps
    expect(a).toMatchObject({ kind: "toggle", treatment: "arm" });
    expect(parseDeck({ pages: "no" })).toBeNull();
    expect(parseDeck(null)).toBeNull();
  });
  it("puts what used to ask for a second tap behind a cover", () => {
    const d = parseDeck({
      pages: [
        {
          id: "x",
          name: "Old",
          cols: 2,
          rows: 1,
          items: [
            { id: "e", kind: "button", x: 0, y: 0, w: 1, h: 1, action: "v_eject", treatment: "confirm" },
            { id: "g", kind: "guarded", x: 1, y: 0, w: 1, h: 1, action: "respawn", treatment: "tap" },
          ],
        },
      ],
    });
    const [e, g] = d!.pages[0].items;
    expect(e).toMatchObject({ kind: "guarded", action: "v_eject" });
    expect(e.treatment).toBeUndefined();
    expect(g.treatment).toBeUndefined();
  });
});

describe("pages a newer version saved", () => {
  const dial = { id: "d", kind: "dial", x: 1, y: 0, w: 1, h: 1, action: "v_throttle", ring: 3 };
  const button = { id: "b", kind: "button", x: 0, y: 0, w: 1, h: 1, action: "v_gear" };
  const page = { id: "x", name: "New", cols: 2, rows: 1, items: [button, dial] };

  it("keep a kind of button this one doesn't know, and don't draw it as another", () => {
    const p = parseDeck({ pages: [page] })!.pages[0];
    expect(p.items.map((i) => i.id)).toEqual(["b"]);
    expect(p.other).toEqual([dial]);
    // Saved and read again, as often as you like.
    expect(parseDeck(JSON.parse(JSON.stringify({ pages: [p] })))!.pages[0].other).toEqual([dial]);
  });
  it("give it back to the version that knows it, if its place is still free", () => {
    const known = { ...dial, kind: "toggle" };
    const p = parseDeck({ pages: [{ ...page, items: [button], other: [known] }] })!.pages[0];
    expect(p.items.map((i) => i.id)).toEqual(["b", "d"]);
    expect(p.other).toBeUndefined();
    const full = { ...button, id: "c", x: 1 };
    expect(parseDeck({ pages: [{ ...page, items: [button, full], other: [known] }] })!.pages[0].items).toHaveLength(2);
  });
});

describe("the ready-made pages", () => {
  it("General, Flight, Ship combat and On foot, every button in place", () => {
    const d = readyDeck();
    expect(d.pages.map((p) => p.name)).toEqual(["General", "Flight", "Ship combat", "On foot"]);
    for (const p of d.pages) {
      for (const item of p.items) expect(fits(p, item, item.id), `${p.name}: ${item.action}`).toBe(true);
      expect(new Set(p.items.map((i) => i.id)).size).toBe(p.items.length);
      expect(parseDeck({ pages: [p] })!.pages[0].items).toHaveLength(p.items.length);
    }
  });
  it("never self-destruct, never firing", () => {
    const names = readyDeck().pages.flatMap((p) => p.items.flatMap((i) => [i.action, i.action2]));
    expect(names.some((n) => n && /self_destruct|attack|fire_guns|launch_missile/.test(n))).toBe(false);
  });
});

describe("what the page knows about actions", () => {
  const a = (name: string, label: string, maps: string[], pressable = true): CatalogAction => ({
    name,
    label,
    description: "",
    category: "",
    keys: pressable ? "x" : null,
    source: "default",
    pressable,
    why: pressable ? null : "none",
    shared: false,
    states: [],
    mode: "press",
    maps,
  });
  const all = [
    a("v_toggle_landing_system", "Landing System (Toggle)", ["spaceship_movement"]),
    a("v_weapon_countermeasure_decoy_launch", "Decoy - Launch Burst (tap)", ["spaceship_defensive"]),
    a("v_weapon_countermeasure_decoy_burst_increase", "Decoy - Increase Burst Size (tap)", ["spaceship_defensive"]),
    a("foip_pushtotalk", "VOIP Push To Talk", ["player_input_optical_tracking"]),
    a("toggle_flashlight", "Flashlight (Toggle)", ["player"], false),
    a("v_atc_request", "Request Landing", ["spaceship_movement"]),
    a("sg_screenshot", "Take a screenshot", ["starglance"]),
  ];
  it("searches in your words", () => {
    expect(search(all, "gear")[0].name).toBe("v_toggle_landing_system");
    expect(search(all, "flares")[0].name).toBe("v_weapon_countermeasure_decoy_launch");
    expect(search(all, "talk")[0].name).toBe("foip_pushtotalk");
    for (const w of ["atc", "takeoff", "dock", "tower"]) expect(search(all, w)[0].name).toBe("v_atc_request");
    for (const w of ["screenshot", "picture", "print screen"]) expect(search(all, w)[0].name).toBe("sg_screenshot");
    expect(search(all, "nothing like this")).toEqual([]);
    expect(search(all, "", "foot").map((x) => x.name)).toEqual(["toggle_flashlight"]);
  });
  it("sorts actions by where you'd use them", () => {
    expect([...contextsOf(all[1])]).toEqual(["combat"]);
    expect([...contextsOf(all[3])]).toEqual(["comms"]);
  });
  it("short names and icons", () => {
    expect(shortName("v_toggle_landing_system")).toBe("Gear");
    expect(shortName("v_atc_request", "Request Landing")).toBe("Contact ATC"); // takeoff and docking too
    expect(shortName("v_something_new", "Thing Doer (Toggle)")).toBe("Thing Doer");
    expect(iconFor("v_toggle_landing_system")).toBe("gear");
    expect(iconFor("v_mystery")).toBe("dot");
    expect([shortName("sg_screenshot"), iconFor("sg_screenshot")]).toEqual(["Screenshot", "screenshot"]);
  });
  it("how a press feels by default", () => {
    expect(defaultTreatment("v_eject")).toBe("arm");
    expect(suggestedKind("v_eject", false)).toBe("guarded");
    expect(defaultTreatment("v_power_toggle")).toBe("arm");
    expect(defaultTreatment("foip_pushtotalk", "hold")).toBe("hold");
    expect(defaultTreatment("v_engineering_assignment_weapons_increase")).toBe("repeat");
    expect(defaultTreatment("v_lights")).toBe("tap");
  });
  it("a rocker's other half", () => {
    expect(opposite("v_engineering_assignment_weapons_increase")).toBe("v_engineering_assignment_weapons_decrease");
    expect(opposite("v_lights_on")).toBe("v_lights_off");
    expect(opposite("v_lights")).toBeNull();
  });
});

describe("a button's state from the telemetry", () => {
  const snap = (ship: object, extra: object = {}) => ({ ship, ...extra }) as unknown as Snapshot;
  it("gear: down is on, and it shows moving", () => {
    expect(stateOf("v_toggle_landing_system", snap({ gear: "deployed" }))).toMatchObject({ on: true, off: "Up", onLabel: "Down" });
    expect(stateOf("v_toggle_landing_system", snap({ gear: "retracting" }))).toMatchObject({ on: false, moving: true });
  });
  it("unknown stays unknown", () => {
    expect(stateOf("v_power_toggle", snap({ powered: null }))?.on).toBeNull();
    expect(stateOf("v_power_toggle", null)?.on).toBeNull();
    expect(stateOf("v_toggle_cabin_lights", snap({}))).toBeNull();
    expect(hasState("v_toggle_cabin_lights")).toBe(false);
  });
  it("power, engines, gimbals, master mode", () => {
    expect(stateOf("v_power_toggle", snap({ powered: true }))?.on).toBe(true);
    expect(stateOf("v_power_toggle_thrusters", snap({ power: { engines: false } }))?.on).toBe(false);
    expect(stateOf("v_weapon_gimbals_state_toggle", snap({}, { weapons: { gimbals_locked: true } }))?.on).toBe(true);
    expect(stateOf("v_master_mode_cycle", snap({ master_mode: "NAV" }))).toMatchObject({ on: false, off: "NAV" });
  });
  it("stealth (5.0): NAV and SCM's buttons don't say, and there's no stealth button", () => {
    const stealth = snap({ master_mode: null, stealth: true });
    expect(stateOf("v_master_mode_cycle", stealth)?.on).toBeNull();
    expect(stateOf("v_master_mode_set_stealth", stealth)).toBeNull();
  });

  it("lights, doors, ESP and night vision (5.0) light as the game says", () => {
    const s = snap({ exterior_lights: true, doors_open: false, doors_locked: true });
    expect(stateOf("v_lights", s)?.on).toBe(true);
    expect(stateOf("v_toggle_all_doors", s)).toMatchObject({ on: false, off: "Closed", onLabel: "Open" });
    expect(stateOf("v_lock_all_doors", s)?.on).toBe(true);
    expect(stateOf("v_lights", snap({}))?.on).toBeNull();
    const f = snap({ flight: { esp: false, night_vision: true } });
    expect(stateOf("v_ifcs_toggle_esp", f)?.on).toBe(false);
    expect(stateOf("v_light_amplification_toggle", f)?.on).toBe(true);
  });

  it("VTOL and the flight assists (5.0) light while they're in effect", () => {
    expect(stateOf("v_vtol_toggle", snap({ vtol: "deploying" }))).toMatchObject({ on: true, moving: true });
    expect(stateOf("v_vtol_toggle", snap({ vtol: null }))?.on).toBeNull();
    expect(stateOf("v_transform_cycle", snap({ transform: "retracted" }))).toMatchObject({ on: false, off: "Folded" });
    const f = snap({ flight: { speed_limiter: true, gravity_comp: false } });
    expect(stateOf("v_ifcs_speed_limiter_toggle", f)?.on).toBe(true);
    expect(stateOf("v_ifcs_gravity_compensation_toggle", f)?.on).toBe(false);
    expect(stateOf("v_ifcs_stability_toggle", f)?.on).toBeNull();
    expect(stateOf("v_ifcs_speed_limiter_up", f), "a step, not a switch").toBeNull();
  });

  it("the weapon group in use lights its button", () => {
    const s = snap({}, { weapons: { group: 1 } });
    expect(stateOf("v_weapon_preset_guns1", s)?.on).toBe(true);
    expect(stateOf("v_weapon_preset_guns0", s)?.on).toBe(false);
    expect(stateOf("v_weapon_preset_guns0", snap({}))?.on).toBeNull();
  });
  it("operator modes light by the seat's mode the game states (5.0)", () => {
    const seat = (operator: string | null, ship: object = {}) => snap(ship, { status: { operator } });
    expect(stateOf("v_set_quantum_mode", seat("quantum_navigation"))?.on).toBe(true);
    expect(stateOf("v_set_quantum_mode", seat("flight"))?.on).toBe(false);
    expect(stateOf("v_set_guns_mode", seat("combat"))?.on).toBe(true);
    expect(stateOf("v_set_scan_mode", seat("scanning"))?.on).toBe(true);
    expect(stateOf("v_set_flight_mode", seat("mining"))?.on).toBe(false);
    // 4.x says no mode: in quantum travel you're in quantum mode; otherwise unknown.
    expect(stateOf("v_set_quantum_mode", seat(null, { flight: { quantum: true } }))?.on).toBe(true);
    expect(stateOf("v_set_quantum_mode", seat(null, { flight: { quantum: false } }))?.on).toBeNull();
    expect(stateOf("v_set_mining_mode", seat(null))?.on).toBeNull();
  });
});


describe("crew role pages (spec decision 65)", () => {
  const act = (name: string, category = "Vehicles - Power") =>
    ({ name, label: name, description: "", category, keys: "", source: "default", pressable: true, why: null, shared: false, states: null, mode: "press", maps: [] }) as never;

  it("lays out the role's pages from only what was granted, then the rest", () => {
    const granted = [act("v_power_toggle"), act("v_shield_raise_level_forward"), act("v_cooler_throttle_up"), act("v_some_other", "Vehicles - Other")];
    const deck = roleDeck("engineer", granted);
    const names = deck.pages.map((p) => p.name);
    expect(names[0]).toBe("Power");
    expect(names).toContain("Shields");
    const all = deck.pages.flatMap((p) => p.items.map((i) => i.action));
    expect(new Set(all)).toEqual(new Set(["v_power_toggle", "v_shield_raise_level_forward", "v_cooler_throttle_up", "v_some_other"]));
    expect(all).not.toContain("v_toggle_landing_system"); // not granted: not shown
  });
});

describe("no list of actions", () => {
  it("is told from an action the game doesn't have", () => {
    const list = (channel: string | null, actions: unknown[]) => ({ channel, actions, report: null }) as unknown as Parameters<typeof noList>[0];
    expect(noList(null)).toBeNull(); // still loading
    expect(noList(list("LIVE", [{ name: "v_lights" }]))).toBeNull();
    expect(noList(list("LIVE", []))?.tag).toBe("Can't read game files");
    expect(noList(list(null, []))?.tag).toBe("No game found");
  });
});
