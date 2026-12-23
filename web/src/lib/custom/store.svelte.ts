// The player's own layouts (lib/kept: the PC keeps them).
import { KeptStore } from "../kept.svelte";
import { copyFor, MAX_LAYOUTS, parseLayouts, type CustomLayout } from "./model";

export class LayoutStore extends KeptStore<CustomLayout> {
  constructor() {
    super("layouts", MAX_LAYOUTS, parseLayouts);
  }

  protected copy(l: CustomLayout): CustomLayout {
    return copyFor(l, l.screen, this.freeName(l.name, l.screen)).layout;
  }

  /** A name no other layout for that screen has: "Flight 2". */
  freeName(name: string, screen: CustomLayout["screen"]): string {
    return this.unlike(name, this.all.filter((l) => l.screen === screen));
  }
}

export const layoutStore = new LayoutStore();
