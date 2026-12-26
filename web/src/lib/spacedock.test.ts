import { describe, expect, it } from "vitest";
import { figures, findMount, howMany, mountGroups, mountName, sortParts, sortsFor, type DockMount, type FitPart } from "./spacedock";

const mount = (at: string, kind: string, o: Partial<DockMount> = {}): DockMount => ({ at, n: 1, kind, least: 3, most: 3, fixed: false, has: null, unknown: false, on: [], ...o });
const gun = (name: string, dps: number, o: Partial<FitPart> = {}): FitPart => ({ id: name, name, size: 3, stats: { kind: "WeaponGun", size: 3, dps, range: 2000 }, stock: false, listed: false, sold: null, ...o });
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
    expect(mountGroups(mounts).map((g) => [g.name, g.mounts.map((m) => m.at)])).toEqual([
      ["Weapons", ["0", "5"]],
      ["Systems", ["3"]],
      ["Other", ["4"]],
    ]);
  });
  it("are found by their path, counted all the way down", () => {
    const found = findMount(mounts, "0.0")!;
    expect([found.mount.kind, found.around.map((m) => m.at), howMany(found)]).toEqual(["WeaponGun", ["0"], 2]);
    expect(findMount(mounts, "9.9")).toBeNull();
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
  it("are sorted by a figure, a price or a name, what has none last", () => {
    const parts = [gun("B", 90, { sold: sold(500, 0) }), gun("C", 200), gun("A", 90, { sold: sold(100, 2) }), { ...gun("D", 0), stats: null }];
    const names = (by: string) => sortParts(parts, by).map((p) => p.name).join("");
    expect([names("dps"), names("price"), names("near"), names("name")]).toEqual(["CABD", "ABCD", "BACD", "ABCD"]);
    expect(sortsFor(parts).map((s) => s.id)).toEqual(["dps", "range", "near", "price", "name"]);
    expect(sortsFor([gun("C", 200)]).map((s) => s.id)).toEqual(["dps", "range", "name"]);
  });
});
