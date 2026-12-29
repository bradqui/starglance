// A box that scrolls sideways when it holds more than fits (a table on a phone) says so: while
// something is cut off at its end it has `data-more`, and its own rule fades it there. Measured
// when its size, what's in it or where it's scrolled to changes, never per reading.

/** Svelte action: `<div class="wide" use:edge>`, around the one thing that can be too wide. */
export function edge(box: HTMLElement): { destroy(): void } {
  let more = false;
  const look = () => {
    const now = box.scrollWidth - box.clientWidth - Math.abs(box.scrollLeft) > 1;
    if (now !== more) box.toggleAttribute("data-more", (more = now));
  };
  const sizes = new ResizeObserver(look);
  sizes.observe(box);
  if (box.firstElementChild) sizes.observe(box.firstElementChild);
  box.addEventListener("scroll", look, { passive: true });
  look();
  return {
    destroy() {
      sizes.disconnect();
      box.removeEventListener("scroll", look);
    },
  };
}
