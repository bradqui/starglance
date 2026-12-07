import { describe, expect, it } from "vitest";
import { BufferGeometry, SphereGeometry, TorusKnotGeometry } from "three";
import { BUDGET, detailFor, driftFor, KEEP_UNDER, lean, leanReady, type LeanIn } from "./lean";

/** A geometry the way FleetYards' files hold one: no corner shared between triangles. */
function unshared(g: BufferGeometry): LeanIn & { triangles: number } {
  const flat = g.toNonIndexed();
  return {
    position: new Float32Array(flat.attributes.position.array),
    normal: new Float32Array(flat.attributes.normal.array),
    index: null,
    detail: 1,
    triangles: flat.attributes.position.count / 3,
  };
}
const unit = (n: Float32Array) => {
  for (let i = 0; i < n.length; i += 3) {
    const len = Math.hypot(n[i], n[i + 1], n[i + 2]);
    if (Math.abs(len - 1) > 0.01) return false;
  }
  return true;
};
const size = (p: Float32Array) => {
  let max = 0;
  for (const v of p) max = Math.max(max, Math.abs(v));
  return max;
};

describe("making geometry ready to draw", () => {
  it("keeps a model within its budget as it is, with its own normals and an outline", () => {
    const src = unshared(new TorusKnotGeometry(1, 0.3, 64, 8));
    const out = lean({ ...src, detail: 1 });
    expect(out.position).toBe(src.position);
    expect(out.normal).toBe(src.normal);
    expect(out.triangles).toBe(src.triangles);
    expect(out.edges.length).toBeGreaterThan(0);
    expect(out.edges.length % 6).toBe(0);
  });

  it("gives a geometry without normals its normals", () => {
    const src = unshared(new SphereGeometry(1, 16, 12));
    const out = lean({ ...src, normal: null, detail: 1 });
    expect(out.normal.length).toBe(out.position.length);
    expect(unit(out.normal)).toBe(true);
  });

  it("thins a big model to the share asked for, keeping its shape", async () => {
    await leanReady();
    const src = unshared(new TorusKnotGeometry(1, 0.3, 400, 32)); // 25,600 triangles
    for (const detail of [0.5, 0.1, 0.05]) {
      const out = lean({ ...src, position: new Float32Array(src.position), detail });
      const want = src.triangles * detail;
      expect(out.triangles).toBeGreaterThan(want * 0.8);
      expect(out.triangles).toBeLessThan(want * 1.25);
      expect(out.index).not.toBeNull();
      expect(Math.max(...out.index!)).toBeLessThan(out.position.length / 3);
      expect(unit(out.normal)).toBe(true);
      expect(size(out.position)).toBeCloseTo(size(src.position), 1); // as big as it was
      // A smooth shape has no outline until it's thinned to facets.
      if (detail <= 0.1) expect(out.edges.length).toBeGreaterThan(0);
    }
  });

  it("thins a model with two skins on one surface", async () => {
    await leanReady();
    const one = unshared(new TorusKnotGeometry(1, 0.3, 300, 24)); // 14,400 triangles
    const both = new Float32Array(one.position.length * 2);
    both.set(one.position);
    // The second skin faces the other way: every edge now has four faces.
    for (let i = 0; i < one.position.length; i += 9) {
      const o = one.position.length + i;
      both.set(one.position.subarray(i, i + 3), o);
      both.set(one.position.subarray(i + 6, i + 9), o + 3);
      both.set(one.position.subarray(i + 3, i + 6), o + 6);
    }
    const out = lean({ position: both, normal: null, index: null, detail: 0.1 });
    const all = both.length / 9;
    expect(out.triangles).toBeLessThan(all * 0.3);
    expect(out.triangles).toBeGreaterThan(all * 0.04); // and not to nothing
    expect(size(out.position)).toBeCloseTo(size(one.position), 1);
  });

  it("stops short of its target sooner than move a surface past its limit", async () => {
    await leanReady();
    const src = unshared(new SphereGeometry(1, 128, 64)); // 16,128 triangles
    const want = src.triangles * 0.01;
    const loose = lean({ ...src, position: new Float32Array(src.position), detail: 0.01, drift: 0.2 });
    const tight = lean({ ...src, position: new Float32Array(src.position), detail: 0.01, drift: 0.001 });
    expect(loose.triangles).toBeLessThan(want * 1.25);
    expect(tight.triangles).toBeGreaterThan(want * 4); // a ball of 160 triangles is off by more than that
    expect(tight.triangles).toBeLessThan(src.triangles); // and still thinned
  });

  it("leaves small parts alone", async () => {
    await leanReady();
    const src = unshared(new SphereGeometry(1, 10, 8));
    expect(src.triangles).toBeLessThan(KEEP_UNDER);
    const out = lean({ ...src, detail: 0.05 });
    expect(out.triangles).toBe(src.triangles);
  });

  it("works out the share to keep from a view's budget", () => {
    expect(detailFor(50_000, BUDGET.ship)).toBe(1); // the generic ship: as it is
    expect(detailFor(170_000, BUDGET.ship)).toBe(1); // a little over: not worth it
    expect(detailFor(3_000_000, BUDGET.ship)).toBeCloseTo(0.05);
    expect(detailFor(33_000, BUDGET.part)).toBeCloseTo(0.15, 2);
    // A ship may slip less of its size than a gun of its own.
    expect(driftFor(BUDGET.ship)).toBeLessThan(driftFor(BUDGET.part));
  });
});
