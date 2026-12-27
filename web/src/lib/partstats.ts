// What a ship's part does, in figures (spec decision 372.1). The agent reads them from the game's
// own files (partstats.py); what each is called, and how it's written, is here.

export type PartStats = { kind: string; size: number } & Record<string, number | string>;
export interface StatRow {
  key: string;
  label: string;
  value: string;
}

const n = (v: number, digits = 0): string => v.toLocaleString("en-US", { maximumFractionDigits: digits });
/** Few enough digits to compare, and never "0" for something that isn't. */
const some = (v: number): string => n(v, Math.abs(v) >= 100 ? 0 : Math.abs(v) >= 1 ? 1 : 3);
const plain = (v: number) => some(v);
const s = (v: number) => `${some(v)} s`;
const m = (v: number) => `${some(v)} m`;
const far = (v: number) => (v >= 1000 ? `${n(v / 1000, 1)} km` : `${n(v)} m`);
const pace = (v: number) => `${n(v)} m/s`;
const deg = (v: number) => `${some(v)}°`;
const signed = (v: number) => `${v > 0 ? "+" : "−"}${n(Math.abs(v), 1)}%`;
const word = (v: string) => v.charAt(0).toUpperCase() + v.slice(1);

type Shown = [key: string, label: string, write: (v: never, all: PartStats) => string];
const ROCK: Shown[] = [
  ["resistance", "Resistance", signed],
  ["instability", "Instability", signed],
  ["window", "Charge window", signed],
  ["rate", "Charge rate", signed],
  ["inert", "Inert material", signed],
  ["cluster", "Cluster", signed],
  ["shatter", "Shatter damage", signed],
  ["overcharge", "Overcharge rate", signed],
];
const MISSILE: Shown[] = [
  ["damage", "Damage", plain],
  ["kinds", "Kind", word],
  ["blast", "Blast radius", m],
  ["follows", "Follows", (v: string) => ({ CrossSection: "Cross section", Electromagnetic: "EM" })[v] ?? v],
  ["lock", "Locks in", s],
  ["lock_most", "Lock range", far],
  ["lock_least", "Locks from", far],
  ["angle", "Lock angle", deg],
  ["speed", "Speed", pace],
  ["arm", "Arms after", s],
];
const RACK: Shown[] = [["holds", "Holds", (v: number, all) => (all.holds_size ? `${v} × S${all.holds_size}` : plain(v))]];

/** By the game's word for the part, the ones to compare first. */
const DOES: Record<string, Shown[]> = {
  WeaponGun: [
    ["dps", "Damage per second", plain],
    ["sustained", "Sustained", plain],
    ["alpha", "Damage per shot", plain],
    ["kinds", "Kind", word],
    ["range", "Range", far],
    ["speed", "Shot speed", pace],
    ["rate", "Rate of fire", (v: number, all) => `${n(v)}${all.rate_or ? ` or ${n(all.rate_or as number)}` : ""} per minute`],
    ["pellets", "Pellets per shot", plain],
    ["ammo", "Rounds", plain],
    ["charge", "Charges for", s],
    ["on", "Fires for", (v: number, all) => `${s(v)}, then ${all.ends === "heat" ? "too hot" : "out of charge"}`],
    ["off", "Back after", s],
    ["spread", "Spread", deg],
    ["pierce", "Penetration", m],
  ],
  Missile: MISSILE,
  Bomb: MISSILE,
  Shield: [
    ["shield", "Shield health", plain],
    ["regen", "Regen per second", plain],
    ["full", "Empty to full", s],
    ["delay", "Delay after a hit", s],
    ["down", "Delay once down", s],
  ],
  PowerPlant: [["made", "Power made", plain]],
  Cooler: [["cooling", "Cooling", plain]],
  QuantumDrive: [
    ["speed", "Speed", (v: number) => `${n(v / 1e6)} Mm/s`],
    ["spool", "Spool", s],
    ["cooldown", "Cooldown", s],
    ["accel", "Acceleration", (v: number) => `${n(v / 1e6, 1)} Mm/s²`],
    ["fuel", "Fuel", (v: number) => `${n(v * 1000, 1)} mSCU/Gm`],
  ],
  Radar: [
    ["aim", "Aim assist to", far],
    ["aim_least", "Aim assist from", far],
  ],
  WeaponMining: [
    ["power_most", "Laser power", plain],
    ["power_min", "At the least", plain],
    ["extracts", "Extraction", plain],
    ["best", "Best to", m],
    ["range", "Range", m],
    ["modules", "Module places", plain],
    ...ROCK,
  ],
  MiningModifier: [
    ["works", "Works", (v: string, all) => (all.uses ? `When you use it, ${all.uses} times` : v === "active" ? "When you use it" : "All the time")],
    ["lasts", "Lasts", s],
    ["laser", "Laser power", signed],
    ["extraction", "Extraction", signed],
    ...ROCK,
  ],
  TractorBeam: [
    ["force", "Force", (v: number) => `${n(v / 1000)} kN`],
    ["best", "Full force to", m],
    ["range", "Range", m],
    ["angle", "Angle", deg],
  ],
  MissileLauncher: RACK,
  BombLauncher: RACK,
  Container: [["scu", "Holds", (v: number) => `${plain(v)} SCU`]],
};
const ON_THE_SHIP: Shown[] = [
  ["power", "Power used", (v: number, all) => (all.power_least ? `${plain(all.power_least as number)} to ${plain(v)}` : plain(v))],
  ["em", "EM signature", plain],
  ["ir", "IR signature", plain],
  ["health", "Its own health", plain],
  ["distortion", "Distortion it takes", plain],
  ["mass", "Mass", (v: number) => `${plain(v)} kg`],
];

const rows = (stats: PartStats, shown: Shown[]): StatRow[] =>
  shown.filter(([key]) => stats[key] !== undefined).map(([key, label, write]) => ({ key, label, value: write(stats[key] as never, stats) }));

/** What it does, and what it is on the ship. */
export function statRows(stats: PartStats): { does: StatRow[]; ship: StatRow[] } {
  return { does: rows(stats, DOES[stats.kind] ?? []), ship: rows(stats, ON_THE_SHIP) };
}
/** The order they come in, for a kind: all there can be. */
export const statOrder = (kind: string): { does: string[]; ship: string[] } => ({ does: (DOES[kind] ?? []).map(([key]) => key), ship: ON_THE_SHIP.map(([key]) => key) });
