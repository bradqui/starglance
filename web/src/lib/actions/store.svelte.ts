// Actions: the catalog of actions with your bindings, your pages of buttons (kept by the
// agent, so every window has the same), and using them. From the PC's own agent (the
// cockpit, and devices at home: spec decisions 60, 63), or through your fleet's hub for
// your own ship on its page (decision 64), where the pages can't be edited.

import { t } from "../lang/lang.svelte";
import { roleDeck, type CrewRole } from "./crew";
import { readyDeck } from "./defaults";
import type { Catalog, CatalogAction } from "./info";
import { parseDeck, type ActionDeck } from "./model";
import { told } from "../told";
import type { Said } from "./said";
import { statusSaid } from "./status";

export interface PressResult {
  ok: boolean;
  status: string;
  action: string;
  /** The agent's or the hub's words for it, in English. */
  message: string;
  /** What to say in its place: the status's own words (lib/actions/status.ts), a refusal
   * by its code (lib/told.ts), or this page's own words when nothing answered or the
   * answer had none. */
  say?: Said;
}

const SAVE_DELAY_MS = 400;
/** A hub's page asks again this often while the PC has no list to give (a game update). */
const ASK_AGAIN_MS = 30_000;

/** Where Actions go: this PC's agent; the hub, for one member's ship (the fleet page); or
 * this PC's agent passing them to its fleet's hub (the app's Fleet view, spec decision 66). */
export type ActionsSource =
  | { kind: "agent" }
  | { kind: "hub"; member: string }
  | { kind: "relay"; member: string; hub: string | null };

/** Your PC doesn't let this fleet's page use Actions: where to switch them on. */
export const FLEET_OFF: Said = () => t("actions.error.fleet_off", { settings: t("settings.title"), agent: t("settings.tab.agent") });
const UNAVAILABLE: Said = () => t("actions.error.unavailable");

export class ActionsStore {
  catalog = $state.raw<Catalog | null>(null);
  /** The pages shown: yours, or the ready-made ones until you change anything. */
  deck = $state<ActionDeck>(readyDeck());
  /** You've changed the pages (the agent keeps yours). */
  custom = $state(false);
  loading = $state(false);
  /** Why there's nothing to show, said where it's drawn (`store.error()`). */
  error = $state.raw<Said | null>(null);
  source = $state.raw<ActionsSource>({ kind: "agent" });
  /** On someone else's ship: the role you were granted (spec decision 65), else null. */
  role = $state<CrewRole | null>(null);
  /** The pages can't be changed here (the hub: edit them on the PC). */
  readonly = $derived(this.source.kind !== "agent");
  #byName = new Map<string, CatalogAction>();
  #saving: ReturnType<typeof setTimeout> | null = null;
  #lastSaved = "";
  #asking: ReturnType<typeof setTimeout> | null = null;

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
    this.#switch({ kind: "hub", member });
  }

  /** Use Actions on this member's ship through this PC's agent and its fleet's hub. */
  useRelay(member: string, hub: string | null): void {
    const s = this.source;
    if (s.kind === "relay" && s.member === member && s.hub === hub) return;
    this.#switch({ kind: "relay", member, hub });
  }

  /** Back to this PC's own Actions (leaving someone's ship, or the fleet page's view of
   * yours): the store is shared, so the cockpit's buttons must not stay pointed elsewhere. */
  useAgent(reload = true): void {
    if (this.source.kind === "agent") return;
    this.#switch({ kind: "agent" });
    if (reload) void this.load(); // the cockpit's drawer is already showing: refill it
  }

  #switch(source: ActionsSource): void {
    if (this.#asking) clearTimeout(this.#asking);
    this.#asking = null;
    this.source = source;
    this.role = null;
    this.catalog = null;
    this.#byName = new Map();
    this.deck = readyDeck();
    this.custom = false;
    this.error = null;
  }

  async #loadHub(s: Extract<ActionsSource, { kind: "hub" | "relay" }>): Promise<void> {
    const m = encodeURIComponent(s.member);
    const url =
      s.kind === "hub"
        ? `/api/members/${m}/actions`
        : `/api/fleet/actions?member=${m}${s.hub ? `&hub=${encodeURIComponent(s.hub)}` : ""}`;
    const r = await fetch(url, { cache: "no-store" });
    const json = (r.headers.get("Content-Type") ?? "").includes("json");
    if (!json) {
      // Not an answer about Actions at all (a page, an older agent or hub).
      this.error = UNAVAILABLE;
      return;
    }
    const body = (await r.json().catch(() => ({}))) as {
      online?: boolean;
      catalog?: Catalog | null;
      deck?: unknown;
      role?: CrewRole | null;
      allowed?: boolean;
      error?: string;
    };
    if (!r.ok) {
      this.error = body.error == null ? UNAVAILABLE : told(body);
      return;
    }
    if (body.online && body.allowed === false) {
      // Your PC decides whether this fleet's page may use Actions (spec decision 98).
      this.error = FLEET_OFF;
      return;
    }
    if (!body.online || !body.catalog) {
      this.error = () => t("actions.error.offline");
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
    if (!body.catalog.actions.length) this.#askAgain(s);
  }

  /** The PC couldn't read the game's files (issue #256). Its own pages are told when it can;
   * a hub's page has to ask, and only while somebody can see it. */
  #askAgain(s: ActionsSource): void {
    if (this.#asking) clearTimeout(this.#asking);
    this.#asking = setTimeout(() => {
      this.#asking = null;
      if (this.source !== s) return;
      if (!document.hidden) return void this.load();
      document.addEventListener("visibilitychange", () => this.source === s && void this.load(), { once: true });
    }, ASK_AGAIN_MS);
  }

  async load(): Promise<void> {
    if (this.loading) return;
    this.loading = true;
    const s = this.source;
    if (s.kind !== "agent") {
      try {
        await this.#loadHub(s);
      } catch {
        this.error = () => t("actions.error.hub");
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
      this.error = () => t("actions.error.agent");
    } finally {
      this.loading = false;
    }
  }

  /** The catalog again (the picker opens: you may have rebound something in the game). */
  async refreshCatalog(): Promise<void> {
    if (this.source.kind !== "agent") return;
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
      this.error = () => t("actions.error.save");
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
    const url =
      s.kind === "hub"
        ? `/api/members/${encodeURIComponent(s.member)}/action`
        : s.kind === "relay"
          ? `/api/fleet/action${s.hub ? `?hub=${encodeURIComponent(s.hub)}` : ""}`
          : "/api/actions/press";
    const body0 = s.kind === "relay" ? { member: s.member, action, phase } : { action, phase };
    try {
      const r = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body0),
      });
      const body = (await r.json().catch(() => ({}))) as Partial<PressResult> & { error?: string };
      if (typeof body.status === "string") {
        // Said by its status where the page has the words (lib/actions/status.ts), so a
        // refusal follows the language; the sentence stays for a status it doesn't know.
        const say = statusSaid(body, { hub: s.kind !== "agent", http: r.status, keys: this.action(action)?.keys });
        return { ...(body as PressResult), ...(say ? { say } : {}) };
      }
      if (body.error != null) return { ok: false, status: "refused", action, message: String(body.error), say: told(body) ?? undefined };
      const status = String(r.status);
      return { ok: false, status: "refused", action, message: "", say: () => t("actions.error.refused", { status }) };
    } catch {
      return { ok: false, status: "offline", action, message: "", say: () => t("actions.error.agent") };
    }
  }
}

export const actionsStore = new ActionsStore();
