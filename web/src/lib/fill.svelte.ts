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

/** The page's size in its own pixels. */
export function pageSize(): { w: number; h: number } {
  const z = pageZoom.value || 1;
  return { w: size.w / z, h: size.h / z };
}

/** Is the page big enough for the dashboard to fill it? */
export function canFill(): boolean {
  const { w, h } = pageSize();
  return w > FILL_MIN_W && h > FILL_MIN_H;
}
