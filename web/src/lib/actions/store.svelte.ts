// Actions: the catalog of actions with your bindings, your pages of buttons (kept by the
// agent, so every window has the same), and using them. From the PC's own agent (the
// cockpit, and devices at home: spec decisions 60, 63), or through your fleet's hub for
// your own ship on its page (decision 64), where the pages can't be edited.

import { roleDeck, type CrewRole } from "./crew";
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

/** Where Actions go: this PC's agent, or the hub, for one member's ship. */
export type ActionsSource = { kind: "agent" } | { kind: "hub"; member: string };

export class ActionsStore {
  catalog = $state.raw<Catalog | null>(null);
  /** The pages shown: yours, or the ready-made ones until you change anything. */
  deck = $state<ActionDeck>(readyDeck());
  /** You've changed the pages (the agent keeps yours). */
  custom = $state(false);
  loading = $state(false);
  error = $state<string | null>(null);
  source = $state.raw<ActionsSource>({ kind: "agent" });
  /** On someone else's ship: the role you were granted (spec decision 65), else null. */
  role = $state<CrewRole | null>(null);
  /** The pages can't be changed here (the hub: edit them on the PC). */
  readonly = $derived(this.source.kind === "hub");
  #byName = new Map<string, CatalogAction>();
  #saving: ReturnType<typeof setTimeout> | null = null;
  #lastSaved = "";

  /** An action from the catalog (reactive: reads the catalog, so buttons drawn before it
   * arrives update when it does). */
  action(name: string | null | undefined): CatalogAction | undefined {
    if (!this.catalog || !name) return undefined;
    return this.#byName.get(name);
  }

  /** Use Actions through the hub, on this member's ship (the fleet page). */
  useHub(member: string): void {
    const s = this.source;
    if (s.kind === "hub" && s.member === member) return;
    this.source = { kind: "hub", member };
    this.role = null;
    this.catalog = null;
    this.#byName = new Map();
    this.deck = readyDeck();
    this.custom = false;
    this.error = null;
  }

  async #loadHub(member: string): Promise<void> {
    const r = await fetch(`/api/members/${encodeURIComponent(member)}/actions`, { cache: "no-store" });
    const body = (await r.json().catch(() => ({}))) as {
      online?: boolean;
      catalog?: Catalog | null;
      deck?: unknown;
      role?: CrewRole | null;
      error?: string;
    };
    if (!r.ok) {
      this.error = body.error ?? "Actions aren't available here.";
      return;
    }
    if (!body.online || !body.catalog) {
      this.error = "That PC isn't connected to the hub, or Star Citizen isn't running there.";
      return;
    }
    this.#byName = new Map(body.catalog.actions.map((a) => [a.name, a]));
    this.catalog = body.catalog;
    this.role = body.role ?? null;
    if (this.role) {
      // Crew: pages for their role, from just what they were granted.
      this.deck = roleDeck(this.role, body.catalog.actions);
      this.custom = false;
    } else this.fromAgent(body.deck ?? null);
    this.error = null;
  }

  async load(): Promise<void> {
    if (this.loading) return;
    this.loading = true;
    const s = this.source;
    if (s.kind === "hub") {
      try {
        await this.#loadHub(s.member);
      } catch {
        this.error = "Can't reach the hub.";
      } finally {
        this.loading = false;
      }
      return;
    }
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
    if (this.source.kind === "hub") return;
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
    if (this.readonly) return;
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
    if (this.readonly) return;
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
    const s = this.source;
    const url = s.kind === "hub" ? `/api/members/${encodeURIComponent(s.member)}/action` : "/api/actions/press";
    try {
      const r = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, phase }),
      });
      const body = (await r.json().catch(() => ({}))) as Partial<PressResult> & { error?: string };
      if (typeof body.status === "string") return body as PressResult;
      return { ok: false, status: "refused", action, message: body.error ?? `Refused (${r.status}).` };
    } catch {
      return { ok: false, status: "offline", action, message: "Can't reach the agent." };
    }
  }
}

export const actionsStore = new ActionsStore();
