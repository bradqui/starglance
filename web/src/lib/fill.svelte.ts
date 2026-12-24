// Whether the dashboard fills the window (spec decision 52): every layout but Compact does,
// unless the page is too small for panels side by side (a phone, a small tablet). Then the
// panels stack and the page scrolls, the one place it does.
import { pageZoom } from "./pagezoom.svelte";

/** The smallest page (in the page's own pixels, after Settings → Display → Size) that
 * the dashboard fills; below it, it stacks. */
export const FILL_MIN_W = 900;
export const FILL_MIN_H = 560;

const size = $state({
  w: typeof innerWidth === "number" ? innerWidth : 1920,
  h: typeof innerHeight === "number" ? innerHeight : 1080,
});
if (typeof addEventListener === "function")
  addEventListener("resize", () => {
    size.w = innerWidth;
    size.h = innerHeight;
  });

/** Room at the window's right edge that isn't the page's: the editor for a language of your
 *  own sits there, beside the page it changes (decision 346.1). In the page's own pixels. */
const beside = $state({ right: 0 });
export function keepBeside(right: number): void {
  beside.right = Math.max(0, right);
}

/** The window's size in the page's own pixels, whatever sits beside the page. */
export function windowSize(): { w: number; h: number } {
  const z = pageZoom.value || 1;
  return { w: size.w / z, h: size.h / z };
}

/** The page's size in its own pixels. */
export function pageSize(): { w: number; h: number } {
  const { w, h } = windowSize();
  return { w: Math.max(0, w - beside.right), h };
}

/** Is the page big enough for the dashboard to fill it? */
export function canFill(): boolean {
  const { w, h } = pageSize();
  return w > FILL_MIN_W && h > FILL_MIN_H;
}
