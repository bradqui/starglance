// How things come, go and move when someone uses the page (decision 283.6; docs/UI.md,
// "Motion"). A few motions, the same everywhere: a list or a card grows out of what opened
// it, a section slides open, a page of settings eases in. Short, so nobody waits for one,
// and none where the person's device asks for less motion.
//
// These are for what a click opens and closes, and run once. What moves by itself while you
// play keeps to the page's beat instead (lib/beat.ts, docs/PERFORMANCE.md).
import { cubicIn, cubicOut } from "svelte/easing";
import { flip } from "svelte/animate";
import type { TransitionConfig } from "svelte/transition";

/** In milliseconds: something small (a menu), most things, something large (a drawer). */
export const QUICK = 130;
export const USUAL = 200;
export const LARGE = 260;

export const calm = (): boolean => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
const ms = (d: number) => (calm() ? 0 : d);

type Way = { direction: "in" | "out" | "both" };
export type Edge = "top" | "bottom" | "left" | "right" | "center";
const ORIGIN: Record<Edge, string> = { top: "50% 0", bottom: "50% 100%", left: "0 50%", right: "100% 50%", center: "50% 50%" };
const AWAY: Record<Edge, [number, number]> = { top: [0, -1], bottom: [0, 1], left: [-1, 0], right: [1, 0], center: [0, 0] };

/** Grows out of an edge: a menu under its button (`from: "top"`), a card, a dialog. It goes
 * the way it came, faster. */
export function pop(node: Element, o: { from?: Edge; origin?: string; by?: number; scale?: number; duration?: number } = {}, way?: Way) {
  const { from = "center", by = 6, scale = 0.96, duration = USUAL } = o;
  const s = getComputedStyle(node);
  const at = s.transform === "none" ? "" : s.transform;
  const whole = +s.opacity;
  const [x, y] = AWAY[from];
  const make = (out: boolean): TransitionConfig => ({
    duration: ms(out ? duration * 0.65 : duration),
    easing: out ? cubicIn : cubicOut,
    // (Its own transform, a dialog's centering, stays.)
    css: (t, u) => `transform-origin: ${o.origin ?? ORIGIN[from]}; transform: ${at} translate(${x * by * u}px, ${y * by * u}px) scale(${scale + (1 - scale) * t}); opacity: ${whole * t}`,
  });
  return way?.direction === "both" || !way ? make(false) : make(way.direction === "out");
}

/** Only fades: the dimmed page behind a dialog, one page of settings giving way to the next. */
export function fade(node: Element, o: { duration?: number; delay?: number } = {}): TransitionConfig {
  const whole = +getComputedStyle(node).opacity;
  return { duration: ms(o.duration ?? QUICK), delay: calm() ? 0 : o.delay, css: (t) => `opacity: ${whole * t}` };
}

/** Slides in from an edge of the window, whole: the settings drawer, a phone's sheet. */
export function drawer(_: Element, o: { from?: "right" | "left" | "bottom" | "top"; duration?: number } = {}): TransitionConfig {
  const [x, y] = AWAY[o.from ?? "right"];
  return { duration: ms(o.duration ?? LARGE), easing: cubicOut, css: (_t, u) => `transform: translate(${x * u * 100}%, ${y * u * 100}%)` };
}

/** Opens downward to its own height, what's under it moving along: a section, a row's
 * details, a notice above the page. */
export function fold(node: Element, o: { duration?: number } = {}): TransitionConfig {
  const s = getComputedStyle(node);
  const px = (v: string) => parseFloat(v) || 0;
  const whole = +s.opacity;
  const parts = (["height", "paddingTop", "paddingBottom", "marginTop", "marginBottom", "borderTopWidth", "borderBottomWidth"] as const).map((k) => [k.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`), px(s[k])] as const);
  return {
    duration: ms(o.duration ?? USUAL),
    easing: cubicOut,
    css: (t) => `overflow: hidden; min-height: 0; opacity: ${whole * Math.min(1, t * 1.6)}; ${parts.map(([k, v]) => `${k}: ${v * t}px`).join("; ")}`,
  };
}

/** Things in a list or on a grid moving to their new places. */
export const move = (node: Element, d: { from: DOMRect; to: DOMRect }, o: { duration?: number } = {}) => flip(node, d, { duration: ms(o.duration ?? USUAL), easing: cubicOut });
