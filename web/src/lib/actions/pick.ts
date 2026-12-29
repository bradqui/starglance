// What a button becomes when its action or its type is picked, wherever it's edited: on a
// page of Actions, or in a custom layout.
import { opposite, suggestedKind } from "./info";
import type { DeckItem, ItemKind } from "./model";
import { hasState } from "./state";

/** (`id`: a page's button has one, and the ready-made pages' labels go by it.) */
export type Button = Pick<DeckItem, "kind" | "action" | "action2" | "label" | "treatment"> & { id?: string };
export type Half = "action" | "action2";

/** The button drawn another way. */
export function asKind<B extends Button>(b: B, kind: ItemKind): B {
  const next = { ...b, kind };
  if (kind === "rocker") next.action2 = b.action2 ?? (b.action ? opposite(b.action) : null);
  else delete next.action2;
  if (kind === "guarded") delete next.treatment;
  return next;
}

/** The button with an action picked for it. A rocker gets its other half too, and a plain
 * button nobody has named becomes what suits the action (a toggle when the page can show
 * its state, a guarded switch for what can't be undone). `known`: the game has that action. */
export function withAction<B extends Button>(b: B, half: Half, name: string, known: (n: string) => boolean): B {
  if (half === "action2") return { ...b, action2: name };
  const next = { ...b, action: name };
  if (b.kind === "rocker") {
    const other = opposite(name);
    if (other && known(other)) next.action2 = other;
  } else if (b.kind === "button" && !b.label) return asKind(next, suggestedKind(name, hasState(name)));
  return next;
}
