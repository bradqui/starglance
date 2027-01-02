// What's folded of a ship's figures in Spacedock (spec decision 543.1): for every ship, kept in this
// browser. The totals start open and the mining lasers folded.
const KEY = "sg.dock.folds";
export interface Folds {
  totals: boolean;
  lasers: boolean;
}
const START: Folds = { totals: false, lasers: true };

export function savedFolds(text: string | null): Folds {
  try {
    const raw = JSON.parse(text ?? "{}") as Partial<Record<keyof Folds, unknown>> | null;
    const of = (k: keyof Folds) => (typeof raw?.[k] === "boolean" ? (raw[k] as boolean) : START[k]);
    return { totals: of("totals"), lasers: of("lasers") };
  } catch {
    return { ...START };
  }
}
function stored(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null; // storage unavailable: fine
  }
}
export const folds = $state<Folds>(savedFolds(stored()));
export function fold(what: keyof Folds): void {
  folds[what] = !folds[what];
  try {
    localStorage.setItem(KEY, JSON.stringify(folds));
  } catch {
    /* it's folded all the same, until the page is closed */
  }
}
