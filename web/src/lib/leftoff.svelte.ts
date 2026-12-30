// Where you left off (spec decision 418.1). On a phone, and in any window too narrow for both, a list
// gives way to what's picked from it, and the page is then another page: it opens at its top, and
// going back is at the very spot the list was at.

import { onDestroy } from "svelte";

export interface Left {
  /** What's open in the list's place, "" or null for the list itself. */
  open: () => string | null;
  /** The row something was picked from, if the list has it. */
  row: (key: string) => Element | null | undefined;
  /** What's to be at the top once it's open; the page's own top, unless said. */
  top?: (key: string) => Element | null | undefined;
}

/** How long a new page is kept where it should be. An iPhone moves it back after a scroll that was
 * asked for while the page got shorter, and an item's answer comes late too. */
export const HOLD_MS = 1000;
const HANDS = ["touchstart", "pointerdown", "wheel", "keydown"] as const;

/** `go` puts the page where it should be, now and at every frame for a while. It ends when `go` says
 * it's done, and at once when the player does anything. Returns what ends it. */
export function hold(go: () => boolean | void): () => void {
  let on = true;
  const end = () => {
    on = false;
    for (const h of HANDS) removeEventListener(h, end, true);
  };
  for (const h of HANDS) addEventListener(h, end, { capture: true, passive: true });
  const until = performance.now() + HOLD_MS;
  const frame = () => {
    if (!on) return;
    if (go() === true || performance.now() >= until) end();
    else requestAnimationFrame(frame);
  };
  frame();
  return end;
}

/** Something changes over `at`, which stays where it is on the screen meanwhile. Returns what goes on
 * with that for a while more: call it when the change was made, for what it shows comes after. */
export function stays(at: Element | null | undefined): () => void {
  if (!at) return () => {};
  const top = at.getBoundingClientRect().top;
  const go = () => {
    if (!at.isConnected) return true;
    const off = at.getBoundingClientRect().top - top;
    if (Math.abs(off) >= 1) scrollBy({ top: off, behavior: "instant" });
  };
  // Not any more once the player does something, between the two as well.
  let on = true;
  const end = () => (on = false);
  for (const h of HANDS) addEventListener(h, end, { capture: true, passive: true });
  // As its page or anything over it gets another height, and before that's on the screen; and at
  // every frame besides.
  const grown = new ResizeObserver(() => void (on && go()));
  if (at.parentElement) grown.observe(at.parentElement);
  for (let x = at.previousElementSibling; x; x = x.previousElementSibling) grown.observe(x);
  const free = () => {
    HANDS.forEach((h) => removeEventListener(h, end, true));
    grown.disconnect();
  };
  const stop = hold(go);
  return () => {
    stop();
    if (on) hold(go);
    setTimeout(free, HOLD_MS);
  };
}

/** Call it as a page's component starts. */
export function leftOff({ open, row, top }: Left): void {
  let was = "";
  let drawn = false;
  /** How far down the page was, and how far down the screen the row; null: the list wasn't shown
   * before this, as another tool led here. */
  let left: { y: number; row: number | null } | null = null;
  let focused: Element | null = null;
  let stop = () => {};
  // Before the page changes, while the list is still there to be measured.
  $effect.pre(() => {
    const key = open();
    focused = document.activeElement;
    if (key && !was && drawn) left = { y: scrollY, row: row(key)?.getBoundingClientRect().top ?? null };
  });
  $effect(() => {
    const key = open() || "";
    drawn = true;
    if (key === was) return;
    const from = was;
    was = key;
    stop();
    if (key) {
      // The page's own top: anywhere else the browser moves along with a picture that comes.
      scrollTo({ top: 0, behavior: "instant" });
      const field = document.activeElement;
      if (field && field !== focused && field !== document.body) {
        // It opened to be typed in: that field is on the screen.
        stop = hold(() => {
          const { top, bottom } = field.getBoundingClientRect();
          if (top < 0 || bottom > innerHeight) field.scrollIntoView({ block: "center" });
        });
      } else
        stop = hold(() => {
          const at = top?.(key);
          if (at) at.scrollIntoView({ block: "start" });
          else if (scrollY > 0) scrollTo({ top: 0, behavior: "instant" });
        });
      return;
    }
    const to = left;
    left = null;
    if (!to) {
      row(from)?.scrollIntoView({ block: "center" });
      return;
    }
    scrollTo({ top: to.y, behavior: "instant" });
    // Rows that aren't on the screen only have a guessed height until they are, so the same
    // number may be another spot: the row goes back to where it was on the screen, and is
    // followed there until it stays, which takes a few frames.
    let still = 0;
    stop = hold(() => {
      const at = to.row !== null ? row(from) : null;
      if (!at) return true;
      const off = at.getBoundingClientRect().top - to.row!;
      if (Math.abs(off) >= 1) scrollBy({ top: off, behavior: "instant" });
      still = Math.abs(off) >= 1 ? 0 : still + 1;
      return still > 3;
    });
  });
  onDestroy(() => stop());
}
