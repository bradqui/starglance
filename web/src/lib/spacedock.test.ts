import { describe, expect, it } from "vitest";
import { aboutSaid, aimedFor, calledAt, changedRows, coatOf, compared, FACTORY, figures, figureSaid, findMount, groupName, howMany, inOrder, inShort, lineTo, LIVERY, liveryBox, loadoutsOf, meant, mountGroups, mountName, nearestOf, partsLike, pickable, placesOf, planned, rowOf, sidesOf, sidesSaid, sortName, sortOf, sortParts, sortsFor, sortsOf, totalRows, wantedAt, wantsSaid, whereOf, wornOf, type DockMount, type DockShip, type FitPart, type Loadout, type Wanted } from "./spacedock";

const mount = (at: string, kind: string, o: Partial<DockMount> = {}): DockMount => ({ at, n: 1, kind, least: 3, most: 3, fixed: false, has: null, unknown: false, spots: [], changed: false, get: 0, on: [], ...o });
const gun = (name: string, dps: number, o: Partial<FitPart> = {}): FitPart => ({ id: name, cls: name, name, size: 3, grade: "", make: "", stats: { kind: "WeaponGun", size: 3, dps, range: 2000 }, now: false, stock: false, have: 0, wanted: 0, listed: false, sold: null, ...o });
const sold = (price: number, ring: number) => ({ near: { price, ring } as never, low: price, shops: 1, ways: ["buy" as const] });

describe("a ship's mounts", () => {
  const gimbals = mount("0", "Turret", { n: 2, on: [mount("0.0", "WeaponGun")] });
  const mounts = [mount("3", "Shield", { n: 2, least: 1, most: 1 }), gimbals, mount("4", "TestThing"), mount("5", "WeaponGun", { least: 1, most: 4 })];
  it("are named by what goes there, how many and the size", () => {
    expect(mounts.map(mountName)).toEqual(["Shields, S1", "Gun mounts, S3", "Mount, S3", "Gun, S1 to S4"]);
    expect(mountName(mount("1", "FlightController", { most: 1 }))).toBe("Flight blade");
    expect(mountName(mount("1", "MiningModifier", { least: 0, most: 0, n: 2 }))).toBe("Laser modules");
  });
  it("are in groups, and none is left out", () => {
    expect(mountGroups(mounts).map((g) => [groupName(g.id), g.mounts.map((m) => m.at)])).toEqual([
      ["Weapons", ["0", "5"]],
      ["Systems", ["3"]],
      ["Other", ["4"]],
    ]);
  });
  it("are looked at where what they're on is, when nobody places them", () => {
    expect(nearestOf(mount("0.0", "MiningModifier", { spots: ["arm/laser/a", "arm/laser/b"] }))).toEqual([["arm/laser/a", "arm/laser", "arm"], ["arm/laser/b", "arm/laser", "arm"]]);
    expect(nearestOf(mount("1", "Shield", { spots: ["shield"] }))).toEqual([["shield"]]);
  });
  it("say what's on them, and aren't empty when nobody names it", () => {
    const [has, bare] = [gun("Laser", 1), gun("", 1)];
    expect(calledAt(mount("0", "WeaponMining", { has }))).toBe("Laser");
    expect(calledAt(mount("0", "UtilityTurret", { has: bare, on: [mount("0.0", "WeaponMining", { has })] }))).toBe("");
    expect(calledAt(mount("0", "UtilityTurret", { has: bare }))).toBe("Unnamed part");
    expect(calledAt(mount("0", "WeaponGun", { unknown: true }))).toBe("Unnamed part");
    expect([calledAt(mount("0", "WeaponGun")), calledAt(mount("0", "ToolArm", { fixed: true }))]).toEqual(["Empty", ""]);
  });
  it("are found by their path, counted all the way down", () => {
    const found = findMount(mounts, "0.0")!;
    expect([found.mount.kind, found.around.map((m) => m.at), howMany(found)]).toEqual(["WeaponGun", ["0"], 2]);
    expect(findMount(mounts, "9.9")).toBeNull();
  });
});

describe("a ship in a line", () => {
  const price = (v: number) => v.toLocaleString("en-US");
  it("says its maker, size, length, cargo and price, and leaves out what nobody says", () => {
    expect(aboutSaid({ maker: "Test Yards", size: "small", length: 21.3, cargo: 46, price: 1234567 }, price)).toEqual(["Test Yards", "Small", "21.3 m", "46 SCU", "from 1,234,567 aUEC"]);
    expect(aboutSaid({ maker: "", price: null }, price)).toEqual([]);
  });
});

describe("two parts side by side", () => {
  it("have every figure either has, in the usual order", () => {
    const { does, ship } = compared({ kind: "WeaponGun", size: 3, dps: 120, range: 2000, power: 3 }, { kind: "WeaponGun", size: 3, dps: 100, alpha: 40, range: 2000 });
    expect(does.map((r) => [r.key, r.value, r.other, r.beside])).toEqual([["dps", "120", "100", 1], ["alpha", "", "40", 0], ["range", "2 km", "2 km", 0]]);
    expect(ship.map((r) => [r.key, r.value, r.other])).toEqual([["power", "3", ""]]);
    const near = compared({ kind: "WeaponGun", size: 3, range: 2401 }, { kind: "WeaponGun", size: 3, range: 2399 });
    expect([near.does[0].value === near.does[0].other, near.does[0].beside], "no arrow between two that read the same").toEqual([true, 0]);
  });
});

describe("a mount's figure in a few words", () => {
  const said = (kind: string, o: Record<string, number | string>) => figureSaid(gun("x", 1, { stats: { kind, size: 1, ...o } }));
  it("reads as one would say it, for every kind", () => {
    expect(said("WeaponGun", { dps: 589 })).toBe("589 damage per second");
    expect(said("WeaponGun", { alpha: 40 })).toBe("40 damage per shot");
    expect(said("Missile", { damage: 900, lock: 2 })).toBe("900 damage");
    expect(said("Missile", { lock: 2 })).toBe("2 s lock time");
    expect(said("Shield", { shield: 2527 })).toBe("2,527 shield health");
    expect(said("PowerPlant", { made: 24 })).toBe("24 power output");
    expect(said("Cooler", { cooling: 41 })).toBe("41 cooling");
    expect(said("QuantumDrive", { speed: 219e6 })).toBe("219 Mm/s");
    expect(said("Radar", { aim: 978 })).toBe("978 m aim assist");
    expect(said("WeaponMining", { power_most: 1890 })).toBe("1,890 laser power");
    expect(said("TractorBeam", { force: 5000 })).toBe("5 kN force");
    expect(said("Container", { scu: 12 })).toBe("12 SCU capacity");
    expect(said("MissileLauncher", { holds: 4, holds_size: 2 })).toBe("4 × S2 capacity");
  });
  it("is what a module changes, before how it works", () => {
    expect(said("MiningModifier", { works: "passive", laser: 20, resistance: -15 })).toBe("+20% laser power");
    expect(said("MiningModifier", { works: "active", lasts: 15, instability: -35 })).toBe("−35% instability");
    expect(said("MiningModifier", { works: "passive" })).toBe("Passive");
    expect(said("MiningModifier", { works: "active", uses: 3 })).toBe("Active, 3 uses");
    expect(said("ToolArm", {})).toBe("");
  });
});

describe("what a list is narrowed to", () => {
  const does = (kinds: string) => gun(kinds, 1, { stats: { kind: "WeaponGun", size: 3, kinds } });
  const made = (name: string, make: string) => gun(name, 1, { make, stats: { kind: "Shield", size: 1 } });
  // (The choices are ids, said by `sortName`.)
  const named = (s: ReturnType<typeof sortsOf>) => s && { any: s.any, all: s.all.map(sortName) };
  it("is a gun's damage, the most first, and a system's class", () => {
    expect(named(sortsOf([does("energy"), does("distortion, energy"), does("energy")]))).toEqual({ any: "Any damage", all: ["Distortion", "Energy"] });
    expect(named(sortsOf([made("a", "Military"), made("b", "Civilian"), made("c", "")]))).toEqual({ any: "Any class", all: ["Civilian", "Military"] });
    const gimbal = gun("gimbal", 1, { stats: { kind: "Turret", size: 3 } });
    expect(sortsOf([gimbal, does("energy"), does("physical")])?.any, "a gimbal goes there too").toBe("Any damage");
    expect(sortName(sortOf(gun("m", 1, { stats: { kind: "Missile", size: 1, follows: "CrossSection" } })))).toBe("Cross section");
  });
  it("isn't there when it tells nothing apart", () => {
    expect(sortsOf([does("energy"), does("energy")])).toBeNull();
    expect(sortsOf([made("a", ""), made("b", "Military")])).toBeNull();
    expect(sortsOf([])).toBeNull();
  });
});

describe("the parts that go there", () => {
  const own = gun("Own", 100);
  it("have their figures beside the ship's own part", () => {
    expect(figures(gun("A", 120), own).map((f) => [f.key, f.beside])).toEqual([["dps", 1], ["range", 0]]);
    expect(figures(gun("A", 80), own)[0].beside).toBe(-1);
    expect(figures(gun("A", 80), null)[0].beside).toBe(0);
    expect(figures({ ...own, stats: null }, own)).toEqual([]);
    const shield = (delay: number) => ({ ...own, stats: { kind: "Shield", size: 1, delay } });
    expect(figures(shield(2), shield(5))[0].beside, "sooner is better").toBe(1);
    expect(figures(shield(2), own)[0].beside, "nothing to compare with").toBe(0);
  });
  it("have shorter names where there's little room", () => {
    expect([{ key: "dps", label: "Damage per second" }, { key: "alpha", label: "Damage per shot" }, { key: "range", label: "Range" }].map(inShort)).toEqual(["Damage/sec", "Damage/shot", "Range"]);
  });
  it("are sorted by a figure, a price or a name, what has none last", () => {
    const parts = [gun("B", 90, { sold: sold(500, 0) }), gun("C", 200), gun("A", 90, { sold: sold(100, 2) }), { ...gun("D", 0), stats: null }];
    const names = (by: string) => sortParts(parts, by).map((p) => p.name).join("");
    expect([names("dps"), names("price"), names("near"), names("name")]).toEqual(["CABD", "ABCD", "BACD", "ABCD"]);
    expect(sortsFor(parts).map((s) => s.id)).toEqual(["dps", "range", "near", "price", "name"]);
    expect(sortsFor([gun("C", 200)]).map((s) => s.id)).toEqual(["dps", "range", "name"]);
  });
  it("are found by the words in their names, in any order", () => {
    const parts = [gun("Kite Repeater", 1), gun("Kite Cannon", 1), gun("Heron Cannon", 1)];
    const names = (typed: string) => partsLike(parts, typed).map((p) => p.name);
    expect(names("KITE")).toEqual(["Kite Repeater", "Kite Cannon"]);
    expect(names(" can  kit ")).toEqual(["Kite Cannon"]);
    expect(names("shield")).toEqual([]);
    expect(names("  ")).toHaveLength(3);
  });
});

describe("where mounts are on the 3D ship", () => {
  const gun = mount("0.0", "WeaponGun", { spots: ["left_wing_gun/g", "right_wing_gun/g"] });
  const wings = mount("0", "Turret", { n: 2, spots: ["left_wing_gun", "right_wing_gun"], on: [gun] });
  it("says it in a word when they agree", () => {
    expect([whereOf(wings), whereOf(gun), whereOf(mount("1", "Shield", { spots: ["wing_a", "nose"] })), whereOf(mount("1", "Shield"))]).toEqual(["wing", "", "", ""]);
  });
  it("goes by what's on it, on its own side, when a place isn't known", () => {
    expect(placesOf(wings)).toEqual([["left_wing_gun", "left_wing_gun/g"], ["right_wing_gun", "right_wing_gun/g"]]);
  });
  it("can be picked there, but for what's part of the ship", () => {
    const turret = mount("1", "TurretBase", { fixed: true, spots: ["top"], on: [mount("1.0", "WeaponGun", { spots: ["top/gun"] })] });
    expect(pickable([wings, turret])).toEqual([["left_wing_gun", "left_wing_gun/g"], ["right_wing_gun", "right_wing_gun/g"], ["left_wing_gun/g"], ["right_wing_gun/g"], ["top/gun"]]);
  });
  it("means the gun by its gimbal, and the gimbal while it's empty", () => {
    const has = { id: "g", cls: "g", name: "G", size: 3, grade: "", make: "", stats: null };
    const inner = gun;
    const on = (gun: DockMount["has"]) => [{ ...wings, on: [{ ...inner, has: gun }] }];
    expect(meant(on(has), "right_wing_gun")).toBe("right_wing_gun/g");
    expect(meant(on(null), "right_wing_gun")).toBe("right_wing_gun");
    expect(meant(on(has), "left_wing_gun/g")).toBe("left_wing_gun/g");
  });
  it("puts about as much on each side, by where they are, from the top down", () => {
    const one = (at: string) => mount(at, "Shield");
    const all = [one("1"), one("2"), one("3"), one("4"), one("5"), wings];
    const { left, right } = sidesOf(all, { "1": [[900, 50]], "2": [[100, 400]], "3": [[120, 90]], "4": [null], "0": [[80, 200], [90, 220]], "5": [[800, 300]] });
expect([left.map((m) => m.at), right.map((m) => m.at)], "4 has no place, so it's last").toEqual([["0", "2", "4"], ["1", "3", "5"]]);
    const none = sidesOf(all, {});
    expect(none.left.length + none.right.length, "before the ship is here, all are somewhere").toBe(6);
  });
});

describe("loadouts", () => {
  const load = (id: string, cls: string, ship: string | null): Loadout => ({ id, cls, model: `Test ${cls}`, ship, name: id, fitted: false, changes: 1, t: 0 });
  const all = [load("a", "Kite", "k1"), load("b", "Kite", null), load("c", "Barge", null), load("d", "Kite", "k2"), load("e", "Barge", null)];
  it("are a ship's own and its model's, and the models you don't have are planned", () => {
    expect([loadoutsOf(all, "Kite", "k1"), loadoutsOf(all, "Kite", ""), loadoutsOf(all, "Heron", "")].map((x) => x.map((l) => l.id).join(""))).toEqual(["ab", "abd", ""]);
    expect(planned(all, [{ cls: "Kite" } as never])).toEqual([{ cls: "Barge", name: "Test Barge" }]);
  });
  it("keep a place open though its row parts or joins", () => {
    const mounts = [mount("0", "Turret", { spots: ["left"], on: [mount("0.0", "WeaponGun", { spots: ["left/gun"] })] }), mount("1", "Turret", { spots: ["right"], on: [mount("1.0", "WeaponGun", { spots: ["right/gun"] })] })];
    expect([rowOf(mounts, "right/gun"), rowOf(mounts, "left"), rowOf(mounts, "gone")]).toEqual(["1.0", "0", ""]);
  });
  it("say what's on the 3D ship that it doesn't come with, and every place on that", () => {
    const has = (cls: string) => ({ id: cls, cls, name: cls.toUpperCase(), size: 3, grade: "", make: "", stats: null });
    const mounts = [
      mount("0", "Turret", { spots: ["l", "r"], n: 2, on: [mount("0.0", "WeaponGun", { spots: ["l/gun"], has: has("a"), changed: true }), mount("0.1", "WeaponGun", { spots: ["r/gun"], has: has("b") })] }),
      mount("1", "MissileLauncher", { spots: ["rack"], has: has("rack2"), changed: true, on: [mount("1.0", "Missile", { n: 2, spots: ["rack/1", "rack/2"] })] }),
    ];
    expect(wornOf(mounts)).toEqual([
      { spot: "l/gun", cls: "a", name: "A", kind: "WeaponGun", alone: true },
      { spot: "rack", cls: "rack2", name: "RACK2", kind: "MissileLauncher", alone: false },
      { spot: "rack/1", cls: "", name: "", kind: "Missile", alone: false },
      { spot: "rack/2", cls: "", name: "", kind: "Missile", alone: false },
    ]);
  });
  it("say which of several alike is which", () => {
    expect(sidesSaid(["hardpoint_left_wing/gun", "hardpoint_right_wing/gun"])).toEqual(["Left", "Right"]);
    expect(sidesSaid(["rack/missile_01", "rack/missile_02"])).toEqual(["1", "2"]);
    expect(sidesSaid(["left_a", "left_b"]), "both on one side").toEqual(["1", "2"]);
  });
  it("are added up beside the ship as it comes", () => {
    const rows = totalRows({ "WeaponGun.dps": 1250, power: 12, "QuantumDrive.speed": 161e6 }, { "WeaponGun.dps": 1000, power: 10, "QuantumDrive.speed": 161e6, missiles: 4 });
    expect(rows.map((r) => [r.key, r.value, r.diff, r.beside])).toEqual([
      ["WeaponGun.dps", "1,250", "+250", 1],
      ["missiles", "0", "−4", -1],
      ["power", "12", "+2", -1],
      ["QuantumDrive.speed", "161 Mm/s", "", 0],
    ]);
  });
  it("say in short what one change moved, and nothing of the rest", () => {
    const was = { "WeaponGun.dps": 9220, "WeaponGun.alpha": 800, power: 40, "Shield.shield": 5000, "Shield.regen": 100 };
    const said = (now: Record<string, number>) => changedRows({ ...was, ...now }, was).map((r) => [r.label, r.value, r.diff, r.beside]);
    expect(said({ "WeaponGun.dps": 9840, "WeaponGun.alpha": 700, power: 42 })).toEqual([
      ["Damage/sec", "9,840", "+620", 1],
      ["Damage/salvo", "700", "−100", -1],
      ["Max. power", "42", "+2", -1],
    ]);
    expect(said({})).toEqual([]);
    expect(said({ "Shield.regen": 0 })).toEqual([["Regen/sec", "0", "−100", -1]]);
    expect(said({ "WeaponGun.dps": 8000, uncounted: 1 })[1]).toEqual(["Guns not counted", "1", "+1", 0]);
  });
  it("say what they still take", () => {
    const want = (name: string, o: Partial<Wanted>): Wanted => ({ cls: name, id: name, name, kind: "WeaponGun", size: 3, have: 0, listed: 0, get: 0, spots: [name], low: 100, at: [], lists: [], ...o });
    const said = (parts: Wanted[], priced = true) => wantsSaid({ priced, parts }, String);
    expect([wantsSaid(null, String), said([])]).toEqual(["", ""]);
    expect(said([want("a", { get: 2 }), want("b", { get: 1, low: null })])).toBe("3 parts needed, from 200 aUEC, 1 with no shop listed");
    expect(said([want("a", { get: 1, have: 1 }), want("b", { listed: 2 })])).toBe("1 part needed, from 100 aUEC. 1 owned, 2 on a list");
    expect(said([want("a", { get: 1, low: null })])).toBe("1 part needed, no shop listed");
    expect(said([want("a", { get: 1, low: null })], false)).toBe("1 part needed");
    expect(said([want("a", { listed: 1 })])).toBe("Nothing needed: 1 on a list");
  });
  it("go on a list whole, or one mount with what's on it", () => {
    const at = (cls: string, ...spots: string[]) => ({ cls, spots }) as Wanted;
    const wants = { priced: true, parts: [at("gimbal", "left"), at("gun", "left/gun", "right/gun"), at("other", "left_two")] };
    expect(wantedAt(wants, []).map((p) => p.cls)).toEqual(["gimbal", "gun", "other"]);
    expect(wantedAt(wants, ["left"]).map((p) => p.cls)).toEqual(["gimbal", "gun"]);
    expect(wantedAt(null, ["left"])).toEqual([]);
  });
  it("say which one a ship is on its way to: the last changed that isn't on it", () => {
    const l = (id: string, t: number, o: Partial<Loadout> = {}): Loadout => ({ id, cls: "kite", model: "Kite", ship: null, name: id, fitted: false, changes: 1, t, ...o });
    const all = [l("a", 1), l("b", 5, { fitted: true, ship: "s1" }), l("c", 3, { ship: "s1" }), l("d", 9, { changes: 0, t: 0 }), l("e", 8, { ship: "s2" })];
    expect(aimedFor(all, "kite", "s1")?.id).toBe("c");
    expect(aimedFor(all, "barge", "")).toBeNull();
  });
  it("are gone through mount by mount, but for the ship's own parts", () => {
    const inner = mount("1.0", "WeaponGun");
    const all = [mount("3", "Shield"), mount("1", "TurretBase", { fixed: true, on: [inner] }), mount("0", "Turret", { on: [mount("0.0", "WeaponGun")] })];
    expect(inOrder(all).map((x) => [x.mount.at, x.deep])).toEqual([["0", 0], ["0.0", 1], ["1.0", 0], ["3", 0]]);
  });
});

describe("a ship's livery", () => {
  const ship = (livery: DockShip["livery"], liveries = 2) => ({ livery, liveries }) as DockShip;
  const dawn = { id: "p1", name: "Dawn" };
  it("is a box of its own, while any are known for it", () => {
    expect(liveryBox(ship(null, 0))).toBeNull();
    expect(liveryBox(ship(null))).toMatchObject({ at: LIVERY, changed: false, has: { name: "Factory paint" } });
    expect(liveryBox(ship(dawn, 0))).toMatchObject({ changed: true, has: { name: "Dawn" } });
  });
  it("shows on the ship when it's looked at, or when the ship is shown painted", () => {
    const at = (o: object) => ({ at: "", part: "", painted: false, ...o });
    expect(coatOf(ship(dawn), at({}))).toBeNull();
    expect(coatOf(ship(dawn), at({ painted: true }))).toBe("p1");
    expect(coatOf(ship(null), at({ painted: true, at: "3.0", part: "gun" }))).toBe("");
    expect(coatOf(ship(null, 0), at({ painted: true }))).toBe(""); // no liveries, but its own paint
    expect(coatOf(ship(dawn), at({ at: LIVERY }))).toBe("p1");
    expect(coatOf(ship(dawn), at({ at: LIVERY, part: FACTORY }))).toBe("");
    expect(coatOf(ship(dawn), at({ at: LIVERY, part: "p2" }))).toBe("p2");
  });
});

describe("the line from a mount to the ship", () => {
  it("goes straight out of its column, then to the place", () => {
    expect(lineTo([100, 50], [[300, 90]], 1)).toBe("M100.0 50.0H114.0L300.0 90.0");
    expect(lineTo([500, 50], [[300, 90]], -1)).toBe("M500.0 50.0H486.0L300.0 90.0");
    expect(lineTo([100, 50], [], 1)).toBe("");
  });
  it("is one for several places, and parts near them", () => {
    const d = lineTo([100, 50], [[300, 40], [300, 60]], 1);
    expect(d.match(/H/g)).toHaveLength(1);
    expect(d).toBe("M100.0 50.0H114.0L244.2 50.0M244.2 50.0L300.0 40.0M244.2 50.0L300.0 60.0");
  });
});
