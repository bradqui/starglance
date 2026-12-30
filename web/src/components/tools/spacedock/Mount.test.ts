import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import type { DockMount } from "../../../lib/spacedock";
import Mount from "./Mount.svelte";

const mount = (at: string, name: string, o: Partial<DockMount> = {}): DockMount => ({ at, n: 1, kind: "Turret", least: 3, most: 3, fixed: false, has: { id: at, cls: at, name, size: 3, grade: "", make: "", stats: null }, unknown: false, spots: [], changed: false, get: 0, on: [], ...o });
const gun = mount("0.0", "Example Repeater", { kind: "WeaponGun" });
const page = (m: DockMount, picked = "", boxed = false) => render(Mount, { props: { mount: m, picked, onpick() {}, boxed } }).body;

describe("a mount's row", () => {
  it("is a button only when it can be changed, and says when it's part of the ship", () => {
    const html = page(mount("0", "Example Turret", { fixed: true, on: [gun] }));
    expect([...html.matchAll(/<button[^>]*data-at="([^"]+)"/g)].map((m) => m[1])).toEqual(["0.0"]);
    expect(html).toContain("Part of the ship");
    expect(html.match(/<rect /g)).toHaveLength(1); // the lock, once
  });
  it("shows the picked one by another sign too, not only by color", () => {
    const sign = (html: string) => /class="sign[^>]*><path d="([^"]+)"/.exec(html)![1];
    expect(page(gun, "0.0")).toContain('aria-pressed="true"');
    expect(sign(page(gun, "0.0"))).not.toBe(sign(page(gun)));
  });
  it("has one background with what's on it, and none by itself", () => {
    const turret = mount("0", "Example Turret", { on: [gun] });
    expect(page(turret, "", true).match(/\bboxed\b/g)).toHaveLength(1);
    expect(page(turret)).not.toMatch(/\bboxed\b/);
    expect(page(gun, "", true)).not.toMatch(/\bboxed\b/);
  });
});
