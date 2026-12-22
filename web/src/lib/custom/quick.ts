// Where the quick row of layouts goes: in the top bar, or on a bar of its own under it when
// the top bar hasn't the room (decision 283.3). It goes by the page's width and the layouts'
// names only, never by what else the top bar says now, so it stays put while you fly.

/** What the top bar's own things need beside the row, with a long ship name and a long
 * place, in the page's pixels. */
const REST = 1260;
const LETTER = 7;
const BUTTON = 22;
export const QUICK_LETTERS = 18;

export function quickWidth(names: string[]): number {
  return names.reduce((n, s) => n + Math.min(QUICK_LETTERS, s.length) * LETTER + BUTTON, 0);
}
export const fitsBar = (names: string[], pageWidth: number): boolean => quickWidth(names) <= pageWidth - REST;
