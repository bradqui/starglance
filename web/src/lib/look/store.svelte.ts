// The player's own themes (lib/kept: the PC keeps them). The one being worn is remembered in
// this browser too, so the page starts in it and not in Starlight until the PC answers.
import { KeptStore } from "../kept.svelte";
import { findOwnThemes, type Theme } from "../themes";
import { buildTheme } from "./build";
import { MAX_THEMES, newThemeId, parseTheme, parseThemes, type CustomTheme } from "./model";
import { READY } from "./ready";

const WORN = "ft.theme.v1";

export class ThemeStore extends KeptStore<CustomTheme> {
  /** As this browser last wore it. */
  #worn: CustomTheme | null = null;

  constructor() {
    super("themes", MAX_THEMES, parseThemes);
    try {
      this.#worn = parseTheme(JSON.parse(localStorage.getItem(WORN) ?? "null"));
    } catch {
      /* no storage, or nothing in it */
    }
  }

  protected copy(t: CustomTheme): CustomTheme {
    return { ...structuredClone(t), id: newThemeId(), name: this.freeName(t.name) };
  }

  freeName(name: string): string {
    return this.unlike(name, this.all);
  }

  /** One to wear: the player's, or a ready-made one by its name (a preview in the address). */
  find(id: string): Theme | null {
    const t = this.get(id) ?? (!this.loaded && this.#worn?.id === id ? this.#worn : null) ?? READY.find((r) => r.id === id);
    return t ? buildTheme(t) : null;
  }

  /** The page wears this now. */
  wear(id: string): void {
    const t = this.get(id);
    if (!t && !this.loaded) return; // (not known yet: what was worn stays)
    try {
      if (t) localStorage.setItem(WORN, JSON.stringify(t));
      else localStorage.removeItem(WORN);
    } catch {
      /* it starts in Starlight for a moment, then */
    }
  }
}

export const themeStore = new ThemeStore();
findOwnThemes((id) => themeStore.find(id));
