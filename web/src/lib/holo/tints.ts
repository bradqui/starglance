// A hologram's colors and effect, by the design it sits in: read from the tokens where the view
// is (a member's card wears its own).
import type { DesignId } from "../designs";
import type { HoloColors, HoloStyle } from "./engine";

export const STYLE: Record<DesignId, HoloStyle> = { precision: "holo", holo: "holo", glass: "glass", instrument: "screen", bold: "flat" };

const hex = (s: string) => {
  let h = s.trim().replace("#", "");
  if (h.length === 3) h = [...h].map((c) => c + c).join("");
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
};
const mixHex = (a: string, b: string, k: number) =>
  "#" + hex(a).map((x, i) => Math.round(x * (1 - k) + hex(b)[i] * k).toString(16).padStart(2, "0")).join("");

export function tints(host: Element, d: DesignId): Partial<HoloColors> {
  const cs = getComputedStyle(host);
  // (A player's theme may have a see-through accent: the ship is drawn in it solid.)
  const v = (n: string) => cs.getPropertyValue(n).trim().slice(0, 7) || "#5fd4e8";
  const acc = v("--accent");
  const data = v("--data");
  const base = { data, ring: data, missile: data, warn: v("--warn"), hit: v("--bad"), off: v("--text-3"), weapon: v("--text"), lit: v("--warn") };
  if (d === "holo") return { ...base, hull: acc, data: acc, ring: acc, missile: acc };
  if (d === "glass") return { ...base, hull: mixHex(data, v("--text"), 0.5) };
  if (d === "bold") return { ...base, hull: v("--text") };
  return { ...base, hull: data };
}
