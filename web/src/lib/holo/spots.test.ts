import { describe, expect, it } from "vitest";
import { Pinch, closeUp, closer, dockDistance, faceOn, heldIn, middled, nearest, nearSide, pickableOf, placeKey, portPaths, refits, shortWay, stripUp, VIEWS, zoomed, type StockPort, type WornPart } from "./spots";

it("names each place from the hull in, a name used again going by the last one before it", () => {
  const ports = [
    { name: "Wing_Left", position: [-4, 0, 1] },
    { name: "gun", parent: "Wing_Left", position: [0, 0, 0] },
    { name: "wing_right", position: [4, 0, 1] },
    { name: "gun", parent: "wing_right", position: [0, 0, 0] },
    { name: "barrel", parent: "gun", position: [0, 0, 1] },
    { name: "computer", position: [0, 0, 0.001] },
    { name: "blade", parent: "computer", position: [1, 0, 0] },
    { name: "tank" },
    { name: "lost", parent: "nobody", position: [1, 1, 1] },
  ];
  expect(portPaths(ports)).toEqual([
    { path: "wing_left", known: true },
    { path: "wing_left/gun", known: true },
    { path: "wing_right", known: true },
    { path: "wing_right/gun", known: true },
    { path: "wing_right/gun/barrel", known: true },
    { path: "computer", known: false },
    { path: "computer/blade", known: false },
    { path: "tank", known: false },
    { path: "lost", known: true },
  ]);
});

describe("turning to a mount", () => {
  const half = { x: 5, y: 2, z: 10 };
  const deg = (r: number) => Math.round((r * 180) / Math.PI);
  it("looks at it from its own side, from under the ship for one under it", () => {
    expect(deg(faceOn({ x: 5, y: 0, z: 0 }, half).yaw)).toBe(90);
    expect(deg(faceOn({ x: -5, y: 0, z: 0 }, half).yaw)).toBe(-90);
    expect(faceOn({ x: 1, y: -2, z: 3 }, half).pitch).toBeLessThan(0);
    expect(faceOn({ x: 1, y: 2, z: 3 }, half).pitch).toBeGreaterThan(0);
  });
  it("sees one on the middle line from a bit to a side", () => {
    expect(deg(faceOn({ x: 0, y: 0, z: -9 }, half).yaw)).toBe(140);
    expect(deg(faceOn({ x: 0, y: 0, z: 9 }, half).yaw)).toBe(40);
  });
  it("comes closer to one on a bigger ship, within reason", () => {
    expect([20, 44, 126].map(closeUp)).toEqual([1.45, 2, 2.6]);
  });
  it("comes closer still in a low strip, the more its height is what kept the ship small", () => {
    const at = (w: number, h: number, y: number) => stripUp({ w, h, half: { x: 0.9, y, z: 1.2 }, pitch: 0.2, fov: 30 });
    expect(at(348, 135, 0.1), "a flat ship fills it across already").toBe(1.25);
    expect(at(348, 135, 0.5)).toBeGreaterThan(at(348, 186, 0.5));
    expect(at(718, 90, 0.8)).toBe(1.9);
  });
  it("goes the short way round", () => {
    expect(shortWay(0.1, 2 * Math.PI - 0.1)).toBeCloseTo(-0.1);
    expect(shortWay(7, 0.5)).toBeCloseTo(0.5 + 2 * Math.PI);
    expect(shortWay(1, 1)).toBeCloseTo(1);
  });
});

describe("other parts on the ship", () => {
  const port = (cls: string, x: number, o: Partial<StockPort> = {}): StockPort => ({ cls, offset: { position: [x, 0, 0], rotation: [0, 0, 0, 1] }, known: true, inHull: false, hidden: false, ...o });
  const part = (spot: string, cls: string, kind = "WeaponGun", alone = true): WornPart => ({ spot, cls, name: cls, kind, alone });
  const stock = new Map([
    ["wing", port("test_gimbal", 4, { inHull: true })],
    ["wing/gun", port("test_gun", 0.2)],
    ["nose", port("test_gun", 0)],
    ["rack", port("test_rack", 1)],
    ["rack/a", port("test_missile", 0.1)],
    ["rack/b", port("test_missile", -0.1)],
  ]);
  const said = (worn: WornPart[], learned = new Map()) => refits(stock, worn, learned).map((r) => [r.spot, r.on, r.offset.position[0], r.drawn]);
  it("go where the ship's own were, and only what differs", () => {
    expect(said([part("nose", "test_cannon"), part("wing/gun", "TEST_Gun")])).toEqual([["nose", null, 0, true]]);
    expect(said([part("nose", "")])).toEqual([["nose", null, 0, false]]);
    expect(said([part("nowhere", "test_cannon"), part("cooler", "test_cooler", "Cooler")])).toEqual([]);
  });
  it("take what was on them along, and have the one on them where the last had it", () => {
    // (A gimbal in the hull is there already.)
    expect(said([part("wing/gun", "test_gun"), part("wing", "test_mount", "Turret")])).toEqual([
      ["wing", null, 4, false],
      ["wing/gun", "wing", 0.2, true],
    ]);
  });
  it("have several where another ship showed them, and else not at all", () => {
    const worn = [part("rack", "test_rack_2", "MissileLauncher"), part("rack/a", "test_missile", "Missile", false), part("rack/b", "", "Missile", false)];
    expect(said(worn)).toEqual([["rack", null, 1, true], ["rack/a", "rack", 0, false], ["rack/b", "rack", 0, false]]);
    const learned = new Map([[placeKey("TEST_Rack_2", "A"), { position: [0.5, 0, 0], rotation: [0, 0, 0, 1] }]]);
    expect(said(worn, learned)[1]).toEqual(["rack/a", "rack", 0.5, true]);
  });
});

describe("picking a part on the ship", () => {
  const none = () => null;
  it("takes the part that's there, and one that's part of the ship for what it's on", () => {
    const gun = (x: number, y: number) => (x || y ? null : "wing/gun");
    expect(nearest(gun, [{ spot: "nose", away: 8 }], 26)).toBe("wing/gun");
    expect(nearest(gun, [{ spot: "shield", away: 2 }], 26)).toBe("shield"); // its dot, over a gun behind it
    const can = new Set(["wing", "wing/gun"]);
    expect(pickableOf("wing/gun/barrel", can)).toBe("wing/gun");
    expect(pickableOf("wing", can)).toBe("wing");
    expect(pickableOf("turret/seat", can)).toBeNull();
  });
  it("is generous around it, a mark that's very near first", () => {
    const beside = (x: number) => (x > 8 ? "wing/gun" : null);
    expect(nearest(beside, [], 26)).toBe("wing/gun");
    expect(nearest(beside, [{ spot: "shield", away: 7 }], 26)).toBe("shield");
    expect(nearest(beside, [{ spot: "shield", away: 20 }], 26)).toBe("wing/gun");
    expect(nearest(none, [{ spot: "shield", away: 20 }], 26)).toBe("shield");
    expect(nearest(none, [{ spot: "shield", away: 40 }], 26)).toBeNull();
  });
  it("takes the gun of a gun and its gimbal, which are in one place", () => {
    const marks = [{ spot: "wing", away: 6 }, { spot: "wing/gun", away: 8 }, { spot: "nose", away: 25 }];
    expect(nearest(none, marks, 26)).toBe("wing/gun");
  });
});

describe("the ship while its view gets another size", () => {
  const half = { x: 0.6, y: 0.2, z: 0.87 };
  const was = { w: 1100, h: 500, left: 270, right: 270, down: 0, half, pitch: 0.42, fov: 34 };
  /** Where its middle is from the left and the bottom edge, and pixels for as much of it. */
  const seen = (v: typeof was, close: number) => [(v.left + v.w - v.right) / 2, v.h / 2 - v.down, v.h / (dockDistance(v) / close + nearSide(half))].map((n) => Math.round(n * 1000) / 1000);
  it("stays where it was and as large, whatever opens beside it or wraps over it", () => {
    for (const to of [{ w: 620, h: 500 }, { w: 450, h: 390 }, { w: 1100, h: 560 }])
      for (const close of [1, 1.7]) {
        const { close: now, ...room } = heldIn(was, close, to);
        expect(seen({ ...was, ...to, ...room }, now)).toEqual(seen(was, close));
      }
  });
  it("is the same again when it's as it was", () => {
    const away = heldIn(was, 1, { w: 450, h: 390 });
    const back = heldIn({ ...was, w: 450, h: 390, left: away.left, right: away.right, down: away.down }, away.close, was);
    expect(back.right).toBeCloseTo(270);
    expect(back.down).toBeCloseTo(0);
    expect(back.close).toBeCloseTo(1);
  });
});

describe("seeing the ship from a side", () => {
  it("shows it whole from each view, between its boxes too", () => {
    const [w, h, fov] = [420, 480, 34];
    const tan = Math.tan((fov * Math.PI) / 360);
    for (const half of [{ x: 0.6, y: 0.2, z: 0.87 }, { x: 0.87, y: 0.3, z: 0.5 }])
      for (const { pitch, close } of Object.values(VIEWS)) {
        const far = dockDistance({ w, h, left: 0, right: 0, down: 0, half, pitch, fov }) / close + nearSide(half);
        // From the side and from above its length lies across the view, and its width up it.
        expect(half.z / (tan * far)).toBeLessThan(w / h);
        expect((half.y * Math.cos(pitch) + half.x * Math.sin(pitch)) / (tan * far)).toBeLessThan(1);
      }
  });
  it("keeps it in the middle, however it's seen", () => {
    const v = { w: 1000, h: 600, left: 0, right: 0, half: { x: 0.7, y: 0.25, z: 0.87 }, fov: 34 };
    expect(middled({ ...v, pitch: 0 }, 1)).toBeCloseTo(0);
    expect(middled({ ...v, pitch: 0.44 }, 1), "from above it would sit low").toBeLessThan(-20);
    expect(Math.abs(middled({ ...v, pitch: 1.5 }, 1))).toBeLessThan(10);
    expect(middled({ ...v, pitch: 0.44 }, 5), "never off the view, however close").toBeGreaterThan(-150);
    expect(middled({ ...v, pitch: 0.44, h: 300, w: 500 }, 1)).toBeCloseTo(middled({ ...v, pitch: 0.44 }, 1) / 2);
  });
  it("has its nose toward you from the first", () => {
    expect(Math.cos(VIEWS.angle.yaw)).toBeLessThan(0);
  });
  it("comes closer with the wheel, within reason", () => {
    expect(zoomed(1, -100)).toBeGreaterThan(1);
    expect(zoomed(1, 100)).toBeLessThan(1);
    expect(zoomed(zoomed(1, -240), 240)).toBeCloseTo(1);
    expect([zoomed(1, 9999), zoomed(1, -9999)]).toEqual([0.6, 5]);
  });
});

describe("two fingers", () => {
  it("bring it closer by as much as they part, and back", () => {
    const p = new Pinch();
    expect(p.press(1, 0, 0, true)).toBe(false);
    expect(p.move(1, 5, 0)).toBe(1); // one alone is for turning
    expect(p.press(2, 105, 0, false)).toBe(true);
    let close = closer(1, p.move(2, 155, 0));
    close = closer(close, p.move(1, -45, 0));
    expect(close).toBeCloseTo(2);
    expect(closer(close, p.move(2, 55, 0))).toBeCloseTo(1);
    expect([closer(1, 99), closer(1, 0.01)]).toEqual([5, 0.6]);
  });
  it("don't turn it with the one that's left, nor count a third", () => {
    const p = new Pinch();
    p.press(1, 0, 0, true);
    p.press(2, 100, 0, false);
    expect(p.press(3, 50, 50, false)).toBe(false);
    expect(p.move(3, 500, 500)).toBe(1);
    p.lift(3);
    expect(p.on).toBe(true);
    p.lift(1);
    expect([p.on, p.over, p.move(2, 300, 0)]).toEqual([false, true, 1]);
    expect(p.press(4, 200, 0, false)).toBe(true); // down again beside it
    p.lift(4);
    p.lift(2);
    expect([p.on, p.over]).toEqual([false, false]);
  });
  it("start anew with the next first finger, whatever became of the last ones", () => {
    const p = new Pinch();
    p.press(1, 0, 0, true);
    p.press(2, 100, 0, false);
    expect(p.press(3, 0, 0, true)).toBe(false);
    expect([p.on, p.over]).toEqual([false, false]);
  });
});
