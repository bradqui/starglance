// A glow that follows something moving (a dial's arc, its needle's shadow), drawn in a small
// canvas of its own (spec decision 79). As an SVG filter the blur is made again by the
// browser's painter each time the shape under it moves, and beside a game that costs three
// times what the same blur costs drawn here; the look is the same Gaussian blur.
import type { Attachment } from "svelte/attachments";

export interface GlowSpec {
  /** The side of the square the shape is drawn in, in its own units (a dial: 240). It is
   * fitted in the canvas's box and centred, as an SVG's viewBox is. */
  box: number;
  /** The blur's standard deviation, in those units. */
  blur: number;
  alpha: number;
  /** A CSS colour (a token). */
  color: string;
  /** Drawn even with Effects off (a shadow, not a glow). */
  always?: boolean;
  /** Draw the shape: the context is in the box's units, its stroke and fill the colour. */
  draw: (c: CanvasRenderingContext2D) => void;
}

// The look (theme, scheme, design, Effects) is set on <html>, or on an element that wears
// its own (a member's card): a glow takes its colour again when either changes.
const look = $state({ v: 0 });
let watched = false;
const LOOK = { attributes: true, attributeFilter: ["style", "class", "data-theme", "data-scheme", "data-design", "data-look"] };
function watchLook(): void {
  if (watched || typeof MutationObserver !== "function") return;
  watched = true;
  new MutationObserver(() => look.v++).observe(document.documentElement, LOOK);
}

/** Attach to a canvas laid over what it glows behind: `{@attach glow(() => spec)}`. It paints
 * again whenever what `spec` reads changes; null for nothing to draw. */
export function glow(spec: () => GlowSpec | null): Attachment<HTMLCanvasElement> {
  return (node) => {
    watchLook();
    const size = $state({ w: 0, h: 0 });
    const own = $state({ v: 0 });
    const ro = new ResizeObserver((entries) => {
      const r = entries[0].contentRect;
      size.w = r.width;
      size.h = r.height;
    });
    ro.observe(node);
    const wearer = node.closest<HTMLElement>("[data-theme]");
    const mo = wearer && wearer !== document.documentElement ? new MutationObserver(() => own.v++) : null;
    mo?.observe(wearer!, LOOK);

    const c = node.getContext("2d");
    let had = false;
    let tint = "";
    let tintOf = "";
    $effect(() => {
      const s = spec();
      const stamp = `${look.v}|${own.v}`;
      const dpr = Math.min(3, window.devicePixelRatio || 1);
      const W = Math.round(size.w * dpr);
      const H = Math.round(size.h * dpr);
      if (!c || !W || !H) return;
      const on = s != null && (s.always || document.documentElement.classList.contains("fx"));
      if (node.width !== W || node.height !== H) {
        node.width = W;
        node.height = H;
      } else if (had || on) {
        c.setTransform(1, 0, 0, 1, 0, 0);
        c.clearRect(0, 0, W, H);
      }
      had = on;
      if (!on) return;
      // The colour as the page resolves it here; asked again only when it may have changed.
      const key = `${s.color}|${stamp}`;
      if (key !== tintOf) {
        node.style.color = s.color;
        tint = getComputedStyle(node).color;
        tintOf = key;
      }
      const k = Math.min(W, H) / s.box;
      c.setTransform(k, 0, 0, k, (W - s.box * k) / 2, (H - s.box * k) / 2);
      c.filter = `blur(${(s.blur * k).toFixed(2)}px)`;
      c.globalAlpha = s.alpha;
      c.strokeStyle = tint;
      c.fillStyle = tint;
      s.draw(c);
      c.filter = "none";
    });
    return () => {
      ro.disconnect();
      mo?.disconnect();
    };
  };
}
