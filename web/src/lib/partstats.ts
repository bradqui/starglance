// What a ship's part does, in figures (spec decision 372.1). The agent reads them from the game's
// own files (partstats.py); what each is called, and how it's written, is here. The words are
// looked up when `statRows` is called, so call it while drawing: they follow the language.

import { t, whole, type Key } from "./lang/lang.svelte";

export type PartStats = { kind: string; size: number } & Record<string, number | string>;
export interface StatRow {
  key: string;
  label: string;
  value: string;
}

/** A number as the language writes it, with its thousands and up to so many decimals (three at
 * the most), none of them a zero at the end: "1,471", "5.7", "0.25" ("1 471", "5,7" in French). */
export function written(v: number, digits = 0): string {
  const size = Math.abs(v);
  const shift = 10 ** digits;
  // (Rounded as the number is written, so 5.15 is 5.2 and not the 5.1 its bits would give.)
  const all = Math.round(String(size).includes("e") ? size * shift : Number(`${size}e${digits}`));
  return whole((v < 0 ? -all : all) / shift);
}
/** Few enough digits to compare, and never "0" for something that isn't. */
const n = written;
const some = (v: number): string => n(v, Math.abs(v) >= 100 ? 0 : Math.abs(v) >= 1 ? 1 : 3);
const plain = (v: number) => some(v);
const s = (v: number) => t("item.stat.value.s", { n: some(v) });
const m = (v: number) => t("item.stat.value.m", { n: some(v) });
const far = (v: number) => (v >= 1000 ? t("item.stat.value.km", { n: n(v / 1000, 1) }) : t("item.stat.value.m", { n: n(v) }));
const pace = (v: number) => t("item.stat.value.ms", { n: n(v) });
const deg = (v: number) => t("amount.degrees", { n: some(v) });
/** With its sign; 0 has none, and nor has what's written as 0. */
const signed = (v: number) => (n(Math.abs(v), 1) === n(0) ? t("item.stat.value.up", { n: n(0) }).replace("+", "") : v > 0 ? t("item.stat.value.up", { n: n(Math.abs(v), 1) }) : t("item.stat.value.down", { n: n(Math.abs(v), 1) }));

/** The agent's ids for the kinds of damage (`_HURT` in partstats.py), each with its key. */
const HURT: Record<string, Key> = {
  physical: "item.stat.hurt.physical",
  energy: "item.stat.hurt.energy",
  distortion: "item.stat.hurt.distortion",
  thermal: "item.stat.hurt.thermal",
  biochemical: "item.stat.hurt.biochemical",
  stun: "item.stat.hurt.stun",
};
/** "Energy, physical": the kinds of damage, which the agent lists by their ids, the most first.
 * With one this page doesn't know (a newer agent's), the list as it came. */
function kinds(v: string): string {
  const ids = v.split(", ");
  if (!ids.every((id) => Object.hasOwn(HURT, id))) return v.charAt(0).toUpperCase() + v.slice(1);
  return ids.map((id, i) => t(HURT[id], { at: i ? "later" : "first" })).join(", ");
}
/** What a missile follows, by the game's own word for it; one this page has no key for is
 * shown as it came. */
const FOLLOWS: Record<string, Key> = {
  CrossSection: "item.stat.follows.cross_section",
  Electromagnetic: "item.stat.follows.em",
  Infrared: "item.stat.follows.infrared",
};
const follows = (v: string) => (Object.hasOwn(FOLLOWS, v) ? t(FOLLOWS[v]) : v);
/** One kind of damage, or what a missile follows, by the agent's id for it ("energy",
 * "CrossSection"): what a list of parts is narrowed to (lib/spacedock.ts). Anything else (a
 * part's class, which is the game's own word) as it came, with a capital. */
export const sortWord = (id: string): string => (Object.hasOwn(FOLLOWS, id) ? follows(id) : kinds(id));

/** A figure: the agent's name for it, the key of what it's called, and how it's written. */
type Shown = [key: string, label: Key, write: (v: never, all: PartStats) => string];
const ROCK: Shown[] = [
  ["resistance", "item.stat.rock.resistance", signed],
  ["instability", "item.stat.rock.instability", signed],
  ["window", "item.stat.rock.window", signed],
  ["rate", "item.stat.rock.rate", signed],
  ["inert", "item.stat.rock.inert", signed],
  ["cluster", "item.stat.rock.cluster", signed],
  ["shatter", "item.stat.rock.shatter", signed],
  ["overcharge", "item.stat.rock.overcharge", signed],
];
const MISSILE: Shown[] = [
  ["damage", "item.stat.missile.damage", plain],
  ["kinds", "item.stat.missile.kinds", kinds],
  ["blast", "item.stat.missile.blast", m],
  ["follows", "item.stat.missile.follows", follows],
  ["lock", "item.stat.missile.lock", s],
  ["lock_most", "item.stat.missile.lock_most", far],
  ["lock_least", "item.stat.missile.lock_least", far],
  ["angle", "item.stat.missile.angle", deg],
  ["speed", "item.stat.missile.speed", pace],
  ["arm", "item.stat.missile.arm", s],
];
const RACK: Shown[] = [["holds", "item.stat.rack.holds", (v: number, all) => (all.holds_size ? t("item.stat.value.holds", { n: String(v), size: String(all.holds_size) }) : plain(v))]];

/** By the game's word for the part, the ones to compare first. */
const DOES: Record<string, Shown[]> = {
  WeaponGun: [
    ["dps", "item.stat.gun.dps", plain],
    ["sustained", "item.stat.gun.sustained", plain],
    ["alpha", "item.stat.gun.alpha", plain],
    ["kinds", "item.stat.gun.kinds", kinds],
    ["range", "item.stat.gun.range", far],
    ["speed", "item.stat.gun.speed", pace],
    ["rate", "item.stat.gun.rate", (v: number, all) => (all.rate_or ? t("item.stat.value.rate_or", { n: n(v), other: n(all.rate_or as number) }) : t("item.stat.value.rate", { n: n(v) }))],
    ["pellets", "item.stat.gun.pellets", plain],
    ["ammo", "item.stat.gun.ammo", plain],
    ["charge", "item.stat.gun.charge", s],
    ["on", "item.stat.gun.on", (v: number, all) => (all.ends === "heat" ? t("item.stat.value.on_heat", { n: some(v) }) : t("item.stat.value.on_charge", { n: some(v) }))],
    ["off", "item.stat.gun.off", s],
    ["spread", "item.stat.gun.spread", deg],
    ["pierce", "item.stat.gun.pierce", m],
  ],
  Missile: MISSILE,
  Bomb: MISSILE,
  Shield: [
    ["shield", "item.stat.shield.shield", plain],
    ["regen", "item.stat.shield.regen", plain],
    ["full", "item.stat.shield.full", s],
    ["delay", "item.stat.shield.delay", s],
    ["down", "item.stat.shield.down", s],
  ],
  PowerPlant: [["made", "item.stat.powerplant.made", plain]],
  Cooler: [["cooling", "item.stat.cooler.cooling", plain]],
  QuantumDrive: [
    ["speed", "item.stat.quantum.speed", (v: number) => t("item.stat.value.mms", { n: n(v / 1e6) })],
    ["spool", "item.stat.quantum.spool", s],
    ["cooldown", "item.stat.quantum.cooldown", s],
    ["accel", "item.stat.quantum.accel", (v: number) => t("item.stat.value.mms2", { n: n(v / 1e6, 1) })],
    ["fuel", "item.stat.quantum.fuel", (v: number) => t("item.stat.value.fuel", { n: n(v * 1000, 1) })],
  ],
  Radar: [
    ["aim", "item.stat.radar.aim", far],
    ["aim_least", "item.stat.radar.aim_least", far],
  ],
  WeaponMining: [
    ["power_most", "item.stat.laser.power_most", plain],
    ["power_min", "item.stat.laser.power_min", plain],
    ["extracts", "item.stat.laser.extracts", plain],
    ["best", "item.stat.laser.best", m],
    ["range", "item.stat.laser.range", m],
    ["modules", "item.stat.laser.modules", plain],
    ...ROCK,
  ],
  MiningModifier: [
    ["works", "item.stat.module.works", (v: string, all) => (all.uses ? t("item.stat.value.works_uses", { n: all.uses as number }) : v === "active" ? t("item.stat.value.works_active") : t("item.stat.value.works_passive"))],
    ["lasts", "item.stat.module.lasts", s],
    ["laser", "item.stat.module.laser", signed],
    ["extraction", "item.stat.module.extraction", signed],
    ...ROCK,
  ],
  TractorBeam: [
    ["force", "item.stat.tractor.force", (v: number) => t("item.stat.value.kn", { n: n(v / 1000) })],
    ["best", "item.stat.tractor.best", m],
    ["range", "item.stat.tractor.range", m],
    ["angle", "item.stat.tractor.angle", deg],
  ],
  MissileLauncher: RACK,
  BombLauncher: RACK,
  Container: [["scu", "item.stat.pod.scu", (v: number) => t("item.stat.value.scu", { n: plain(v) })]],
};
const ON_THE_SHIP: Shown[] = [
  ["power", "item.stat.ship.power", (v: number, all) => (all.power_least ? t("item.stat.value.power", { least: plain(all.power_least as number), most: plain(v) }) : plain(v))],
  ["em", "item.stat.ship.em", plain],
  ["ir", "item.stat.ship.ir", plain],
  ["health", "item.stat.ship.health", plain],
  ["distortion", "item.stat.ship.distortion", plain],
  ["mass", "item.stat.ship.mass", (v: number) => t("item.stat.value.kg", { n: plain(v) })],
];

const rows = (stats: PartStats, shown: Shown[]): StatRow[] =>
  shown.filter(([key]) => stats[key] !== undefined).map(([key, label, write]) => ({ key, label: t(label), value: write(stats[key] as never, stats) }));

/** What it does, and what it is on the ship. */
export function statRows(stats: PartStats): { does: StatRow[]; ship: StatRow[] } {
  return { does: rows(stats, DOES[stats.kind] ?? []), ship: rows(stats, ON_THE_SHIP) };
}
/** The order they come in, for a kind: all there can be. */
export const statOrder = (kind: string): { does: string[]; ship: string[] } => ({ does: (DOES[kind] ?? []).map(([key]) => key), ship: ON_THE_SHIP.map(([key]) => key) });
