// How things come, go and move when someone uses the page (decision 283.6). The
// design, and which one is for what: docs/MOTION.md; `npm run motion` shows them all. A few
// motions, the same everywhere, short, and none where the person's device asks for less.
//
// These are for what a click opens and closes, and run once. What moves by itself while you
// play keeps to the page's beat instead (lib/beat.ts, docs/PERFORMANCE.md).
import { cubicIn, cubicOut } from "svelte/easing";
import { tick } from "svelte";
import { flip } from "svelte/animate";
import type { TransitionConfig } from "svelte/transition";
import { BEATS, BEAT_MS } from "./beat";
import { zoomOf } from "./scale";

/** In milliseconds: something small (a menu), most things, something large (a drawer). */
export const QUICK = 130;
export const USUAL = 200;
export const LARGE = 260;
/** How something that appears in its place eases (cubicOut, as the functions here come in),
 * and how something that goes from one place to another does: a mark, a drawer. In app.css:
 * --quick, --usual, --large, --come, --slide. */
export const COME = "cubic-bezier(0.33, 1, 0.68, 1)";
const SLIDES = [0.3, 0, 0.1, 1] as const;
export const SLIDE = `cubic-bezier(${SLIDES.join(", ")})`;
/** SLIDE for Svelte's transitions, which take a function: how far along at `t`. */
export function slide(t: number): number {
  if (t <= 0 || t >= 1) return t <= 0 ? 0 : 1;
  const [x1, y1, x2, y2] = SLIDES;
  const at = (a: number, b: number, s: number) => 3 * a * s * (1 - s) ** 2 + 3 * b * s * s * (1 - s) + s ** 3;
  let [lo, hi] = [0, 1];
  for (let i = 0; i < 20; i++) {
    const mid = (lo + hi) / 2;
    if (at(x1, x2, mid) < t) lo = mid;
    else hi = mid;
  }
  return at(y1, y2, (lo + hi) / 2);
}

export const calm = (): boolean => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
const ms = (d: number) => (calm() ? 0 : d);

type Way = { direction: "in" | "out" | "both" };
export type Edge = "top" | "bottom" | "left" | "right" | "center";
const ORIGIN: Record<Edge, string> = { top: "50% 0", bottom: "50% 100%", left: "0 50%", right: "100% 50%", center: "50% 50%" };
const AWAY: Record<Edge, [number, number]> = { top: [0, -1], bottom: [0, 1], left: [-1, 0], right: [1, 0], center: [0, 0] };

/** Comes at its own pace, and goes the way it came, faster. */
type Both = TransitionConfig | (() => TransitionConfig);
function bothWays(way: Way | undefined, duration: number, rest: TransitionConfig): Both {
  const make = (out: boolean): TransitionConfig => ({ easing: out ? cubicIn : cubicOut, ...rest, duration: ms(out ? duration * 0.65 : duration) });
  // (Both ways: Svelte asks again as it comes and as it goes.)
  return way?.direction === "both" ? (((w: { direction: string }) => make(w.direction === "out")) as () => TransitionConfig) : make(way?.direction === "out");
}

type Popped = { from?: Edge; origin?: string; by?: number; scale?: number; duration?: number };

/** Grows out of an edge: a menu under its button (`from: "top"`), a card, a dialog. */
export function pop(node: Element, o: Popped = {}, way?: Way): Both {
  const { from = "center", by = 6, scale = 0.96, duration = USUAL } = o;
  const s = getComputedStyle(node);
  const at = s.transform === "none" ? "" : s.transform;
  const whole = +s.opacity;
  const [x, y] = AWAY[from];
  return bothWays(way, duration, {
    // (Its own transform, a dialog's centering, stays.)
    css: (t, u) => `transform-origin: ${o.origin ?? ORIGIN[from]}; transform: ${at} translate(${x * by * u}px, ${y * by * u}px) scale(${scale + (1 - scale) * t}); opacity: ${whole * t}`,
  });
}

/** Only fades: the dimmed page behind a dialog, one page of settings giving way to the next. */
export function fade(node: Element, o: { duration?: number; delay?: number } = {}): TransitionConfig {
  const whole = +getComputedStyle(node).opacity;
  return { duration: ms(o.duration ?? QUICK), delay: calm() ? 0 : o.delay, css: (t) => `opacity: ${whole * t}` };
}

/** Rises into place while it fades in: a page of settings, a layout, one of the fleet's
 * views, a panel that has something to say again. What it takes the place of is just gone. */
export const ease = (node: Element, o: { by?: number; duration?: number } = {}) =>
  pop(node, { from: "bottom", by: o.by ?? 8, scale: 1, duration: o.duration }, { direction: "in" });

/** A dialog: out of the middle of the window, or up from the bottom as a phone's sheet. */
export function dialog(node: Element, _: unknown = undefined, way?: Way) {
  if (document.documentElement.classList.contains("phone")) return drawer(node, { from: "bottom" }, way);
  return pop(node, { from: "bottom", by: 10, scale: 0.97 }, way);
}

/** Slides in from an edge of the window, whole: the settings drawer, a phone's sheet. It goes
 * a long way, so it starts and stops softly, both ways. */
export function drawer(_: Element, o: { from?: "right" | "left" | "bottom" | "top"; duration?: number } = {}, way?: Way): Both {
  const [x, y] = AWAY[o.from ?? "right"];
  return bothWays(way, o.duration ?? LARGE, { easing: slide, css: (_t, u) => `transform: translate(${x * u * 100}%, ${y * u * 100}%)` });
}

/** Opens downward to its own height, what's under it moving along: a section, a row's
 * details, a notice above the page. */
export function fold(node: Element, o: { duration?: number } = {}, way?: Way): Both {
  const s = getComputedStyle(node);
  const px = (v: string) => parseFloat(v) || 0;
  const whole = +s.opacity;
  const parts = (["height", "paddingTop", "paddingBottom", "marginTop", "marginBottom", "borderTopWidth", "borderBottomWidth"] as const).map((k) => [k.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`), px(s[k])] as const);
  return bothWays(way, o.duration ?? USUAL, {
    css: (t) => `overflow: hidden; min-height: 0; opacity: ${whole * Math.min(1, t * 1.6)}; ${parts.map(([k, v]) => `${k}: ${v * t}px`).join("; ")}`,
  });
}

/** The mark of what's picked (a tab's line, a choice's color) slides from the last pick to
 * the new one: `use:slides={pick}` on the row. The mark is the `.on` button's ::before. The
 * browser's own box of color over a tapped button goes: it would hide the mark on its way. */
export function slides(node: HTMLElement, _pick?: unknown) {
  const lit = () => node.querySelector<HTMLElement>(":scope > .on");
  let was = lit();
  node.style.setProperty("-webkit-tap-highlight-color", "transparent");
  return {
    update() {
      void tick().then(() => {
        const from = was;
        const to = (was = lit());
        if (!from || !to || from === to || !from.isConnected || calm()) return;
        const x = from.offsetLeft - to.offsetLeft;
        const y = from.offsetTop - to.offsetTop;
        const size = `scale(${from.offsetWidth / (to.offsetWidth || 1)}, ${from.offsetHeight / (to.offsetHeight || 1)})`;
        to.animate(
          [{ transform: `translate(${x}px, ${y}px) ${size}` }, { transform: "none" }],
          { duration: USUAL, easing: SLIDE, pseudoElement: "::before" },
        );
      });
    },
  };
}

/** Things in a list or on a grid moving to their new places. */
export const move = (node: Element, d: { from: DOMRect; to: DOMRect }, o: { duration?: number } = {}) => flip(node, d, { duration: ms(o.duration ?? USUAL), easing: cubicOut });

/** The dashboard's panels moving to theirs: only the place, never the size, which would
 * stretch their text on the way. */
export function shift(node: Element, { from, to }: { from: DOMRect; to: DOMRect }): TransitionConfig {
  const z = zoomOf(node); // the rects are on-screen; the transform is in layout px
  const x = (from.left - to.left) / z;
  const y = (from.top - to.top) / z;
  if (!x && !y) return { duration: 0 };
  return { duration: ms(USUAL), easing: cubicOut, css: (_t, u) => `transform: translate(${u * x}px, ${u * y}px)` };
}

/** Something happened to what this panel shows: its frame lights up in the event's color and
 * fades. The game does this, not a click, so it's drawn on the beat (lib/beat.ts). */
export function news(node: HTMLElement, tone: string): void {
  if (calm()) return;
  const color = getComputedStyle(node).getPropertyValue(`--${tone === "info" ? "accent" : tone}`).trim() || "#f0b45c";
  const duration = 1400;
  node.animate(
    [
      { boxShadow: `0 0 0 1px ${color}, 0 0 28px ${color}66`, borderColor: color, easing: "ease-out" },
      { boxShadow: "0 0 0 0 transparent", borderColor: "var(--line)" },
    ],
    { duration, easing: BEATS >= 60 ? "linear" : `steps(${Math.round(duration / BEAT_MS)}, end)` },
  );
}
