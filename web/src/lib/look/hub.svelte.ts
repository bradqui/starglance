// Your own look on the hub's page (decision 307.1): the layouts and themes your PC gave this
// fleet's hub, only to look at (they're changed on the PC), and, with "Match your PC" on, the
// ones your cockpit is wearing. The cockpit's own page never does any of this: it has the PC.
import { untrack } from "svelte";
import { layoutStore } from "../custom/store.svelte";
import { isDesign } from "../designs";
import { isLayout } from "../layouts";
import type { Prefs, PrefsStore } from "../prefs.svelte";
import { THEME_BY_ID } from "../themes";
import { isThemeId } from "./id";
import { themeStore } from "./store.svelte";

type Worn = Pick<Prefs, "matchShip" | "theme" | "design" | "layout" | "custom">;
const wornBy = (p: Prefs): Worn => ({ matchShip: p.matchShip, theme: p.theme, design: p.design, layout: p.layout, custom: p.custom });

/** What the cockpit is showing, checked: only what this version knows. */
export function wornOn(own: Record<string, unknown> | null | undefined): Partial<Worn> | null {
  const s = own?.showing;
  if (!s || typeof s !== "object") return null;
  const { follow, theme, design, layout, custom } = s as Record<string, unknown>;
  const out: Partial<Worn> = {};
  if (typeof follow === "boolean") out.matchShip = follow;
  if (typeof theme === "string" && (Object.hasOwn(THEME_BY_ID, theme) || isThemeId(theme))) out.theme = theme;
  if (isDesign(design)) out.design = design;
  if (isLayout(layout)) out.layout = layout;
  if (typeof custom === "string" && custom.length <= 40) out.custom = custom;
  return Object.keys(out).length ? out : null;
}

export class PcLook {
  /** As it was last put on: anything else in the preferences was picked in this browser. */
  #put: string | null = null;
  #was: unknown = undefined;

  /** The hub said what your PC gave it (null: nothing). */
  heard(own: Record<string, unknown> | null): void {
    themeStore.fromAgent(own?.themes ?? []);
    layoutStore.fromAgent(own?.layouts ?? []);
  }

  /** Run as either changes: puts the PC's look on, or, when something was picked here, stops
   * matching it. */
  follow(prefs: Prefs, own: Record<string, unknown> | null | undefined): void {
    const worn = wornOn(own);
    if (!prefs.likePc || !worn) {
      this.#put = null;
      return;
    }
    if (this.#put !== null && this.#was === own && JSON.stringify(wornBy(prefs)) !== this.#put) {
      prefs.likePc = false;
      this.#put = null;
      return;
    }
    this.#was = own;
    Object.assign(prefs, worn);
    this.#put = JSON.stringify(wornBy(prefs));
  }
}

/** For a page of the hub's, as it's made: keeps it in the look your PC gave the hub. */
export function usePcLook(fleet: { ownLook: Record<string, unknown> | null | undefined }, store: PrefsStore): void {
  const pc = new PcLook();
  $effect(() => {
    const own = fleet.ownLook;
    if (own !== undefined) untrack(() => pc.heard(own));
  });
  $effect(() => pc.follow(store.value, fleet.ownLook));
  $effect(() => themeStore.wear(store.value.theme));
}
