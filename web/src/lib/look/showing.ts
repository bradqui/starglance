// The cockpit tells its PC what it's showing (decision 307.1), for the fleets that may see it:
// on this PC's own page only. Which theme and layout are on is each browser's own, so the
// app's window speaks for the PC, and another page only once somebody changes something in it.
import { api } from "../api";

const WAIT_MS = 1000;
let said: string | null = null;
let timer: ReturnType<typeof setTimeout> | undefined;

export function sayShowing(showing: string): void {
  clearTimeout(timer);
  timer = setTimeout(() => {
    if (showing === said) return;
    const first = said === null && !window.pywebview?.api;
    said = showing;
    // (`first`: kept only if nothing was known. Nothing to say if it fails: it's said again
    // with the next change, and on the next start.)
    api("POST", `/api/looks/showing${first ? "?first=1" : ""}`, JSON.parse(showing)).catch(() => (said = null));
  }, WAIT_MS);
}
