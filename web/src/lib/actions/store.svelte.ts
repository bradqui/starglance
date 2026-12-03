// The cockpit's Actions: the catalog of actions with your bindings, your pages of buttons
// (kept by the agent, so every window has the same), and pressing. This PC only (spec §7).

import { readyDeck } from "./defaults";
import type { Catalog, CatalogAction } from "./info";
import { parseDeck, type ActionDeck } from "./model";

export interface PressResult {
  ok: boolean;
  status: string;
  action: string;
  message: string;
}

const SAVE_DELAY_MS = 400;

export class ActionsStore {
  catalog = $state.raw<Catalog | null>(null);
  /** The pages shown: yours, or the ready-made ones until you change anything. */
  deck = $state<ActionDeck>(readyDeck());
  /** You've changed the pages (the agent keeps yours). */
  custom = $state(false);
  loading = $state(false);
  error = $state<string | null>(null);
  #byName = new Map<string, CatalogAction>();
  #saving: ReturnType<typeof setTimeout> | null = null;
  #lastSaved = "";

  /** An action from the catalog (reactive: reads the catalog, so buttons drawn before it
   * arrives update when it does). */
  action(name: string | null | undefined): CatalogAction | undefined {
    if (!this.catalog || !name) return undefined;
    return this.#byName.get(name);
  }

  async load(): Promise<void> {
    if (this.loading) return;
    this.loading = true;
    try {
      const [cat, deck] = await Promise.all([
        fetch("/api/actions").then((r) => r.json() as Promise<Catalog>),
        fetch("/api/actions/deck").then((r) => r.json() as Promise<{ deck: unknown }>),
      ]);
      this.#byName = new Map(cat.actions.map((a) => [a.name, a]));
      this.catalog = cat;
      this.fromAgent(deck.deck);
      this.error = null;
    } catch {
      this.error = "Can't reach the agent.";
    } finally {
      this.loading = false;
    }
  }

  /** The catalog again (the picker opens: you may have rebound something in the game). */
  async refreshCatalog(): Promise<void> {
    try {
      const cat = (await (await fetch("/api/actions")).json()) as Catalog;
      this.#byName = new Map(cat.actions.map((a) => [a.name, a]));
      this.catalog = cat;
    } catch {
      /* keep the one we have */
    }
  }

  /** The agent's copy (on load, or another window saved): use it. */
  fromAgent(raw: unknown): void {
    const d = parseDeck(raw);
    const next = d ?? readyDeck();
    const text = JSON.stringify(next);
    if (text === JSON.stringify(this.deck)) return;
    this.#lastSaved = d ? text : "";
    this.deck = next;
    this.custom = !!d;
  }

  /** Keep the pages as they are now (called after every change; saves shortly after). */
  changed(): void {
    this.custom = true;
    if (this.#saving) clearTimeout(this.#saving);
    this.#saving = setTimeout(() => void this.#save(), SAVE_DELAY_MS);
  }

  async #save(): Promise<void> {
    this.#saving = null;
    const text = JSON.stringify(this.deck);
    if (text === this.#lastSaved) return;
    this.#lastSaved = text;
    try {
      await fetch("/api/actions/deck", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ deck: this.deck }),
      });
    } catch {
      this.error = "Couldn't save your pages.";
    }
  }

  /** Back to the ready-made pages (yours are forgotten). */
  async restore(): Promise<void> {
    if (this.#saving) clearTimeout(this.#saving);
    this.deck = readyDeck();
    this.custom = false;
    this.#lastSaved = "";
    await fetch("/api/actions/deck", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ deck: null }),
    }).catch(() => undefined);
  }

  async press(action: string, phase: "tap" | "down" | "up" = "tap"): Promise<PressResult> {
    try {
      const r = await fetch("/api/actions/press", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, phase }),
      });
      return (await r.json()) as PressResult;
    } catch {
      return { ok: false, status: "offline", action, message: "Can't reach the agent." };
    }
  }
}

export const actionsStore = new ActionsStore();
