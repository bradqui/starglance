// Made-up readings to draw a layout with while it's being edited (issue 249): flying, in
// combat and on foot, so every part shows something without the game running. Nothing here
// is anyone's: the player is TestPilot, as in the fixtures.
import type { MiningState } from "../mining";
import type { ToolsState } from "../tools.svelte";
import type { Flight, Ship, Snapshot, TelemetryEvent, Vitals } from "../types";

export type SampleId = "flight" | "combat" | "foot";
/** (Their names are words: `custom.preview.flight`.) */
export const SAMPLES: { id: SampleId }[] = [{ id: "flight" }, { id: "combat" }, { id: "foot" }];

const FLYING: Flight = {
  speed: 214, alt: 7630, radar_alt: 412, vsi: -6.2, heading: 94, g: 1.2, g_max: 3.4, atmo_density: 0.62,
  h2_fuel: 0.86, qt_fuel: 0.64, boost_reserve: 1, boost_engaged: false, cruise: false, g_safe: true,
  coupled: true, prox_assist: true, quantum: false, qt_spool: 1,
};
const FIGHTING: Flight = {
  ...FLYING, speed: 187, vsi: 12.4, heading: 271, g: 4.6, g_max: 6.1, h2_fuel: 0.58, qt_fuel: 0.31,
  boost_reserve: 0.42, boost_engaged: true, coupled: false, radar_alt: null, qt_spool: null,
};

function ship(combat: boolean): Ship {
  return {
    id: "sample", class: "DRAK_Cutlass_Black", model: "Cutlass Black", manufacturer: "Drake Interplanetary", type: "spaceship",
    hull: combat ? 0.71 : 0.96, master_mode: "SCM", powered: true,
    shields: { powered: true, level: null, faces: combat ? [0.9, 0.42, 0.75, 0.18] : [1, 1, 0.96, 1] },
    power: { engines: true, shields: true, weapons: true, coolers: true, radar: true },
    lights: {
      pwr: "nominal", wpn: "nominal", thr: "nominal", shld: combat ? "major" : "nominal", cool: combat ? "minor" : "nominal",
      qdrv: combat ? "off" : "nominal", radr: "nominal", prox: "off", hit: combat ? "minor" : "off", misl: "off",
    },
    gear: "retracted", landed: false, exterior_lights: !combat, doors_open: false, doors_locked: true,
    flight: combat ? FIGHTING : FLYING,
  };
}
const vitals = (foot: boolean, combat: boolean): Vitals => ({
  health: foot ? 0.88 : 1, oxygen: foot ? 0.74 : 1, hunger: 0.62, thirst: 0.48, body_temp: 36.8, heart_rate: combat ? 128 : foot ? 96 : 72,
  gravity: 1, pressure: 0.98, intoxication: 0, environment: { temperature: foot ? -12 : 21, breathable: !foot, radiation: 0 },
  injuries: foot ? [{ part: "Left arm", severity: "minor", tier: 1 }] : [],
});

export function sample(id: SampleId, now: number): Snapshot {
  const foot = id === "foot";
  const combat = id === "combat";
  return {
    type: "snapshot", v: 1, t: now,
    status: { in_game: true, locomotion: foot ? "on_foot" : "seated", seat: foot ? null : "pilot", role: foot ? null : "pilot", handle: "TestPilot" },
    ship: foot ? null : ship(combat),
    weapons: foot
      ? null
      : {
          gimbals_locked: false, group: 0, group_name: null,
          guns: ["M5A Laser Cannon", "M5A Laser Cannon", "M4A Laser Cannon", "M4A Laser Cannon"].map((name, i) => ({ name, powered: true, ready: !combat || i !== 2 })),
          countermeasures: [{ type: "decoy", count: combat ? 21 : 24 }, { type: "noise", count: combat ? 9 : 12 }],
        },
    vitals: vitals(foot, combat),
    uec: null,
    location: {
      armistice: foot, jurisdiction: "Hurston Dynamics", crime_stat: 0, monitored: !combat, comms: true, restricted: false, private: false,
      shard: "pub_use1b_00000000_150", system: "Stanton", landing: foot ? "Everus Harbor" : null, body: "Hurston",
      route: foot || combat ? null : { destination: "Everus Harbor", state: "plotted", since: now - 40_000 },
    },
    missions: [
      {
        id: null, title: combat ? "Clear the bounty near Aberdeen" : "Deliver cargo to Everus Harbor", tags: [], state: "active", since: now - 600_000, shared: false, ends_at: now + 38 * 60_000,
        objectives: combat
          ? [{ id: null, text: "Fly to the last known position", state: "complete" }, { id: null, text: "Neutralize the target", state: "active" }]
          : [{ id: null, text: "Collect the cargo", state: "complete" }, { id: null, text: "Deliver it to Everus Harbor", state: "active" }],
      },
    ],
    session: { kills: 3, ships_lost: 0, deaths: 1, incaps: 0, contracts: 4, failed: 0, earned: 184_500, quantum_trips: 6, system_jumps: 0 },
    performance: { fps: 87, main_ms: 9.4, gpu_ms: 11.2, vram_used: 9100, vram_budget: 12_288, ping: 46, loss: 0, server_fps: 24 },
  };
}

/** What just happened, newest first. */
export function sampleEvents(now: number): TelemetryEvent[] {
  const list: [secondsAgo: number, kind: string, data: Record<string, unknown>][] = [
    [20, "quantum_arrived", { destination: "Hurston" }],
    [95, "objective_complete", { text: "Collect the cargo" }],
    [140, "gear_up", {}],
    [150, "takeoff", {}],
    [310, "reward", { auec: 42_000 }],
    [312, "contract_complete", { title: "Deliver medical supplies" }],
  ];
  return list.map(([ago, kind, data]) => ({ type: "event", v: 1, t: now - ago * 1000, kind, data }));
}

/** The last three minutes, as lib/trends keeps them: [t, speed, alt, g]. */
export function sampleTrends(id: SampleId, now: number): [number, number | null, number | null, number | null][] {
  const f = id === "combat" ? FIGHTING : FLYING;
  const rough = id === "combat" ? 1 : 0.3;
  return Array.from({ length: 180 }, (_, i) => {
    const back = 179 - i;
    if (id === "foot") return [now - back * 1000, null, null, null];
    const wave = Math.sin(back / 11) * 0.6 + Math.sin(back / 4.3) * 0.4;
    return [now - back * 1000, Math.max(0, f.speed! * (1 + 0.35 * rough * wave)), f.alt! + back * 9 + 260 * wave, Math.max(0, f.g! + 1.6 * rough * wave)];
  });
}

/** A mining session under way, for the Tools panel. */
export function sampleTools(now: number): ToolsState {
  const mined = { ore: 41.2, inert: 9.4, value: 186_000, unrated: 0, lines: [] };
  const line = (what: string, kind: string, quality: number | null, amount: number) => ({ what, kind, quality, amount });
  const mining: MiningState = {
    bag_presets: [], bag_types: [], rates: {}, bags: [], session: mined, result: null, seen_ship: null,
    ships: [{
      id: "sample", name: "Prospector", type: "MISC Prospector", role: "mining", rack: null, bag_type: null, place: null, last_known: now, aboard: true,
      capacity: 48, fill: 28.3, lines: [line("Gold", "ore", 640, 16.4), line("Tin", "ore", 510, 5.2), line("Inert material", "inert", null, 6.7)],
      updated: now - 540_000, mined_since_ms: 540_000,
    }],
  };
  return {
    newer: false, kept: true, activities: [], offer: null, end_offer: false, recent: [], materials: { bands: [], ores: [], inert: "Inert material" },
    running: { id: "sample", activity: "mining", label: "Mining", whose: null, started: now - 4_320_000, ended: null, ended_how: null, source: "live", active_ms: 4_320_000, active_since: null, ships: [], places: [] },
    parts: { mining: { id: "mining", state: mining } },
  };
}
