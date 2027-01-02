// The docked Actions (ActionsDrawer): which edge it's on, how many columns or rows of
// buttons it has, and moving and sizing it by dragging (decision 364.3). More, in its tools,
// does the same without dragging.
export type ActionsDock = "right" | "left" | "top" | "bottom";
export const ACTIONS_DOCKS: ActionsDock[] = ["right", "left", "top", "bottom"];
export type ActionsAlign = "start" | "center" | "end";

/** Columns at the side, rows along the top or bottom: the fewest and the most. */
export const COLS = { least: 2, most: 6 } as const;
export const ROWS = { least: 1, most: 4 } as const;

export interface Docked {
  open: boolean;
  dock: ActionsDock;
  cols: number;
  rows: number;
  align: ActionsAlign;
}

export const sideways = (dock: ActionsDock) => dock === "left" || dock === "right";
const clamp = (n: number, { least, most }: { least: number; most: number }) => Math.max(least, Math.min(most, n));

/** How many columns or rows a drag of its inner edge asks for: a whole one each time it has
 * passed the middle of the next. `by` is from where it was pressed, on the screen. */
export function sizeFor(dock: ActionsDock, from: number, by: { x: number; y: number }, step: number): number {
  const out = dock === "right" ? -by.x : dock === "left" ? by.x : dock === "bottom" ? -by.y : by.y;
  return clamp(from + Math.round(out / Math.max(1, step)), sideways(dock) ? COLS : ROWS);
}

/** The edge a point is nearest to, in a box (its share of the way across, so a wide page's
 * top and bottom are as easy to reach as its sides). */
export function edgeAt(at: { x: number; y: number }, box: { left: number; top: number; width: number; height: number }): ActionsDock {
  const x = (at.x - box.left) / Math.max(1, box.width);
  const y = (at.y - box.top) / Math.max(1, box.height);
  const far: [ActionsDock, number][] = [
    ["left", x],
    ["right", 1 - x],
    ["top", y],
    ["bottom", 1 - y],
  ];
  return far.reduce((a, b) => (b[1] < a[1] ? b : a))[0];
}

const whole = (v: unknown, { least, most }: { least: number; most: number }, d: number) =>
  typeof v === "number" && Number.isInteger(v) && v >= least && v <= most ? v : d;

/** A saved one, checked field by field. */
export function readDocked(raw: unknown, d: Docked): Docked {
  const r = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
  return {
    open: typeof r.open === "boolean" ? r.open : d.open,
    dock: ACTIONS_DOCKS.includes(r.dock as ActionsDock) ? (r.dock as ActionsDock) : d.dock,
    cols: whole(r.cols, COLS, d.cols),
    rows: whole(r.rows, ROWS, d.rows),
    align: ["start", "center", "end"].includes(r.align as string) ? (r.align as ActionsAlign) : d.align,
  };
}

/** Something's open in the docked Actions, or over the page: its menu, its editor, a lifted cover. Esc
 * is for that first. Ask before anybody answers the key, since that closes it. */
export const openInDock = () => !!document.querySelector('[aria-modal="true"], .drawer [aria-expanded="true"], .drawer .act.open');
