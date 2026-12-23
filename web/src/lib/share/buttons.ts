// The Actions buttons in someone's file. A button does what its action says, whatever is
// written on it, so what the file calls them isn't trusted: an action that can't be undone
// arrives behind a cover, and the sender's names are only used when the player says so.
import { cantUndo, shortName, type CatalogAction } from "../actions/info";
import type { DeckPage, ItemKind } from "../actions/model";
import type { ActionPart, CustomLayout } from "../custom/model";

interface Raw {
  action: string | null;
  action2?: string | null;
  treatment?: string;
}

/** The kind it has to be, and the action it keeps: a rocker with Eject on one half becomes a
 * guarded switch for Eject. Null when it's fine as it is. */
function covered(b: Raw, kind: ItemKind): string | null {
  if (kind === "guarded") return null;
  if (cantUndo(b.action)) return b.action;
  return kind === "rocker" && cantUndo(b.action2 ?? null) ? b.action2! : null;
}

export function coverLayout(l: CustomLayout): CustomLayout {
  return {
    ...l,
    parts: l.parts.map((p) => {
      const action = p.kind === "action" ? covered(p, p.button) : null;
      if (!action) return p;
      const { action2: _, treatment: _t, ...rest } = p as ActionPart;
      return { ...rest, button: "guarded" as const, action };
    }),
  };
}
export function coverPage(page: DeckPage): DeckPage {
  return {
    ...page,
    items: page.items.map((i) => {
      const action = covered(i, i.kind);
      if (!action) return i;
      const { action2: _, treatment: _t, ...rest } = i;
      return { ...rest, kind: "guarded" as const, action };
    }),
  };
}

/** Without the sender's names and icons on its buttons: each shows its own. */
export const plainButtons = (l: CustomLayout): CustomLayout => ({
  ...l,
  parts: l.parts.map((p) => {
    if (p.kind !== "action") return p;
    const { title: _, icon: _i, ...rest } = p;
    return rest;
  }),
});

export interface UsedAction {
  name: string;
  /** What the game calls it, or the closest there is without the game's list. */
  says: string;
  /** What the sender wrote on its buttons, when that's something else. */
  called: string[];
  guarded: boolean;
  /** The game's list is here, and it isn't on it. */
  unknown: boolean;
}

/** Every action the buttons use, once each, by the game's own name for it. */
export function actionsIn(l: CustomLayout, find: (name: string) => CatalogAction | undefined, listed: boolean): UsedAction[] {
  const out = new Map<string, UsedAction>();
  for (const p of l.parts) {
    if (p.kind !== "action") continue;
    for (const name of [p.action, p.button === "rocker" ? p.action2 : null]) {
      if (!name) continue;
      const known = find(name);
      const says = known?.label || shortName(name, undefined, 60);
      const a = out.get(name) ?? { name, says, called: [], guarded: cantUndo(name), unknown: listed && !known };
      if (p.title && p.title !== says && !a.called.includes(p.title)) a.called.push(p.title);
      out.set(name, a);
    }
  }
  return [...out.values()].sort((a, b) => Number(b.guarded) - Number(a.guarded) || a.says.localeCompare(b.says));
}

/** Has the sender named any, or given one an icon? */
export const namedButtons = (l: CustomLayout): boolean => l.parts.some((p) => p.kind === "action" && !!(p.title || p.icon));
