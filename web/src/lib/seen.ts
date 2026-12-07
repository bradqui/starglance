// Whether anybody can see the page (spec decision 82). A page nobody can see (the app's
// window closed to the tray or minimized, a browser tab behind another, a phone's screen
// off) has no use for ten readings a second, and taking them in is most of what it does:
// its connections go quiet while it's away and catch up when it's back.
//
// "Away" starts a little after the page is hidden, so a window flicked away and back
// changes nothing.

export const AWAY_AFTER_MS = 5000;

/** `away()` once the page has been out of sight for `after` ms; `back()` when it is seen
 * again after that. Returns how to stop watching. */
export function whileSeen(away: () => void, back: () => void, after = AWAY_AFTER_MS): () => void {
  if (typeof document === "undefined") return () => {};
  let timer: ReturnType<typeof setTimeout> | null = null;
  let gone = false;
  const change = () => {
    if (document.hidden) {
      timer ??= setTimeout(() => {
        timer = null;
        gone = true;
        away();
      }, after);
      return;
    }
    if (timer) clearTimeout(timer);
    timer = null;
    if (gone) {
      gone = false;
      back();
    }
  };
  document.addEventListener("visibilitychange", change);
  change();
  return () => {
    document.removeEventListener("visibilitychange", change);
    if (timer) clearTimeout(timer);
    timer = null;
  };
}
