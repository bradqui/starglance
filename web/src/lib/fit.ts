// Panels that fill the screen (every layout but Compact and the stacked phone view) never
// scroll: each lays out to its box, lists show what fits, and when a panel's contents
// still don't fit (a short window, a long contract) they're drawn smaller until they do.
//
// `fit` goes on a wrapper inside the panel's body. The wrapper is laid out larger than the
// body by 1/s and scaled down by s (--fit-s), so its contents get the room they need and
// still cover the body exactly; s is the largest step that fits, never below MIN (past
// that the rest is cut off, not scrolled).

const MIN = 0.55;

/** The scale that makes `inner` fit: the largest to within 2%, from no scaling down. The
 * contents rewrap as the room changes (Power's grid gains a column), so it searches. */
export function fitScale(inner: HTMLElement): number {
  const fits = (s: number) => {
    inner.style.setProperty("--fit-s", String(s));
    return inner.scrollHeight <= inner.clientHeight + 1 && inner.scrollWidth <= inner.clientWidth + 1;
  };
  if (fits(1)) return 1;
  let hi = 1; // too big
  let lo = MIN; // the floor, fitting or not
  // A first guess from how far over it is, then halving the gap.
  const r = Math.max(
    inner.scrollHeight / Math.max(1, inner.clientHeight),
    inner.scrollWidth / Math.max(1, inner.clientWidth),
  );
  const guess = Math.max(MIN, Math.min(0.98, Math.floor(100 / r) / 100));
  if (fits(guess)) lo = guess;
  else hi = guess;
  while (hi - lo > 0.02) {
    const mid = Math.round(((lo + hi) / 2) * 100) / 100;
    if (fits(mid)) lo = mid;
    else hi = mid;
  }
  inner.style.setProperty("--fit-s", String(lo));
  return lo;
}

/** Svelte action: keep `node` (the scaled wrapper) fitting its parent as either changes. */
export function fit(node: HTMLElement, on: boolean = true) {
  let enabled = on;
  let queued = 0;
  let last = 0;
  const run = () => {
    queued = 0;
    if (!enabled) return;
    fitScale(node);
    last = performance.now();
  };
  const queue = () => {
    if (!queued) queued = requestAnimationFrame(run);
  };
  // The body's size, and each direct child's (a list growing, a card appearing).
  const ro = new ResizeObserver(queue);
  const watch = () => {
    ro.disconnect();
    if (node.parentElement) ro.observe(node.parentElement);
    for (const c of node.children) ro.observe(c);
  };
  const mo = new MutationObserver(() => {
    watch();
    queue();
  });
  mo.observe(node, { childList: true });
  watch();
  queue();
  // A backstop for growth deep inside a child that doesn't change the child's own box:
  // cheap when nothing's over, and a scaled panel tries to grow back now and then.
  const timer = setInterval(() => {
    if (!enabled) return;
    const s = Number(node.style.getPropertyValue("--fit-s") || 1);
    const over = node.scrollHeight > node.clientHeight + 1 || node.scrollWidth > node.clientWidth + 1;
    if (over || (s < 1 && performance.now() - last > 4000)) queue();
  }, 1000);
  return {
    update(v: boolean = true) {
      enabled = v;
      if (!v) node.style.removeProperty("--fit-s");
      else queue();
    },
    destroy() {
      ro.disconnect();
      mo.disconnect();
      clearInterval(timer);
      cancelAnimationFrame(queued);
    },
  };
}
