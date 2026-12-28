// Where you left off (spec decision 418.1). On a phone, and in any window too narrow for both, a list
// gives way to what's picked from it, and the page is then another page: it opens at its top, and
// going back is at the very spot the list was at.

export interface Left {
  /** What's open in the list's place, "" or null for the list itself. */
  open: () => string | null;
  /** The row something was picked from, if the list has it. */
  row: (key: string) => Element | null | undefined;
  /** What's to be at the top once it's open; the page's own top, unless said. */
  top?: (key: string) => Element | null | undefined;
}

/** Call it as a page's component starts. */
export function leftOff({ open, row, top }: Left): void {
  let was = "";
  let drawn = false;
  /** How far down the page was, and how far down the screen the row; null: the list wasn't shown
   * before this, as another tool led here. */
  let left: { y: number; row: number | null } | null = null;
  // Before the page changes, while the list is still there to be measured.
  $effect.pre(() => {
    const key = open();
    if (key && !was && drawn) left = { y: scrollY, row: row(key)?.getBoundingClientRect().top ?? null };
  });
  $effect(() => {
    const key = open() || "";
    drawn = true;
    if (key === was) return;
    const from = was;
    was = key;
    if (key) {
      const at = top?.(key);
      // The page's own top: anywhere else the browser moves along with a picture that comes.
      if (at) at.scrollIntoView({ block: "start" });
      else scrollTo({ top: 0, behavior: "instant" });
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
    const settle = (frames: number) => {
      const at = to.row !== null && !was ? row(from) : null;
      if (!at) return;
      const off = at.getBoundingClientRect().top - to.row!;
      if (Math.abs(off) >= 1) scrollBy({ top: off, behavior: "instant" });
      still = Math.abs(off) >= 1 ? 0 : still + 1;
      if (still < 3 && frames > 0) requestAnimationFrame(() => settle(frames - 1));
    };
    settle(20);
  });
}
