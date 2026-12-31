// How this browser keeps the page's preferences, so that going back to an older version, and
// forward again, loses nothing (decision 501.1). An older page reads them, drops every one it
// doesn't know, and saves what's left as soon as it opens. So they're kept twice: as an older
// page can read them (`PREFS_KEY`), and whole, with what an older one makes of the few it reads
// another way (`WHOLE_KEY`, which only this one knows). Nothing of the page is in here: the
// language is read through it before the page is built.
import { PREFS_KEY } from "./lang/choice";

export const WHOLE_KEY = "ft.prefs.whole.v1";
type Saved = Record<string, unknown>;

const object = (v: unknown): Saved | null => (v && typeof v === "object" && !Array.isArray(v) ? (v as Saved) : null);
function read(key: string): Saved | null {
  try {
    return object(JSON.parse(localStorage.getItem(key) ?? "null"));
  } catch {
    return null; // no storage, or nothing that can be read
  }
}

/** Keep them. `as`: what's written another way for an older page; `left`: what one leaves of a
 * value it can't have, by field. Storage that isn't there throws. */
export function keepPrefs(prefs: object, as: Saved, left: Saved): void {
  // (Whole first: another window hears of the other, and reads both.)
  localStorage.setItem(WHOLE_KEY, JSON.stringify({ prefs, left: { ...as, ...left } }));
  localStorage.setItem(PREFS_KEY, JSON.stringify({ ...prefs, ...as }));
}

/** What was kept, for `parsePrefs`; null when there's nothing. After an older page: what was
 * changed there counts, and the rest is as it was here. */
export function keptPrefs(): Saved | null {
  return whole(read(PREFS_KEY), read(WHOLE_KEY));
}

export function whole(saved: Saved | null, copy: Saved | null): Saved | null {
  const prefs = object(copy?.prefs);
  if (!saved || !prefs) return saved; // (cleared, or from before there were two)
  const left = object(copy?.left) ?? {};
  const out = { ...prefs, ...saved };
  for (const k of Object.keys(left)) if (k in prefs && saved[k] === left[k]) out[k] = prefs[k];
  // Ships drawn another way there. Real ones come from FleetYards, so picking those is a yes,
  // and not having been asked before, anything else is the no it was there. An answer given
  // here otherwise stays.
  if (!("fleetyards" in saved) && saved.shipModels !== left.shipModels) {
    if (saved.shipModels === "real") out.fleetyards = "on";
    else if (prefs.fleetyards === "ask") out.fleetyards = "off";
  }
  return out;
}
