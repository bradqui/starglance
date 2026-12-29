// The player's own languages (decisions 345.1 to 345.4): the PC keeps them (lib/kept), so
// every window and paired device showing the cockpit can be in one. They're changed on the
// PC only: opened from a file, or removed. They can be whole translations, so a page asks
// for them only when it needs them: it's in one, or Settings is listing them.
import type { Said } from "../actions/said";
import { KeptStore } from "../kept.svelte";
import { showOwn, t } from "./lang.svelte";
import { LANGUAGES } from "./languages";
import { parseMine } from "./mine";
import { MAX_LANGUAGES, newLanguageId, roomFor, type OwnLanguage } from "./own";

export class LanguageStore extends KeptStore<OwnLanguage> {
  /** Something on this page uses them. */
  #wanted = false;
  #asking: Promise<void> | null = null;

  constructor() {
    super("languages", MAX_LANGUAGES, parseMine);
  }

  protected copy(l: OwnLanguage): OwnLanguage {
    return { ...l, words: { ...l.words }, id: newLanguageId(), name: this.freeName(l.name) };
  }

  protected cantLoad(): Said {
    return () => t("look.language.own.unread");
  }

  /** A name none of them has, nor any language Starglance comes in: "Français 2". */
  freeName(name: string): string {
    return this.unlike(name, [...this.all, ...LANGUAGES.map((l) => ({ name: l.name }) as OwnLanguage)]);
  }

  /** Is there room for this one too? */
  fits(l: Pick<OwnLanguage, "words">): boolean {
    return roomFor(l, this.all);
  }

  /** Has them in hand from now on: asks the PC unless it already answered. */
  async want(): Promise<void> {
    this.#wanted = true;
    if (this.loaded) return;
    await (this.#asking ??= this.load().finally(() => (this.#asking = null)));
  }

  /** The PC says they changed (a `languages` message): it doesn't send them, so a page
   *  that uses them asks. */
  heard(): void {
    if (this.#wanted) void this.load();
  }
}

export const languageStore = new LanguageStore();

/** Puts the page in one of them, by its id. False when the PC can't be asked or has no
 *  such language any more, and the page stays as it was. */
export async function showMine(id: string): Promise<boolean> {
  await languageStore.want();
  const l = languageStore.get(id);
  return !!l && (await showOwn(l));
}
