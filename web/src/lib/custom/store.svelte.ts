// The player's own layouts, kept by the agent on the PC, so every window and paired device
// has the same ones. Changed on the PC, or on a device with Full control. Without an agent
// (the demo) they last until the page closes.
import { cleanText, copyFor, MAX_LAYOUTS, parseLayouts, type CustomLayout } from "./model";

const SAVE_DELAY_MS = 400;

export class LayoutStore {
  all = $state.raw<CustomLayout[]>([]);
  /** Asked for, and answered. */
  loaded = $state(false);
  error = $state<string | null>(null);
  #local = false;
  #saving: ReturnType<typeof setTimeout> | null = null;
  /** The agent's copy as it was last heard of or sent. */
  #theirs = "";

  async load(local = false): Promise<void> {
    this.#local = local;
    if (local) {
      this.loaded = true;
      return;
    }
    try {
      const r = await fetch("/api/layouts", { cache: "no-store" });
      if (!r.ok) throw new Error();
      this.fromAgent(((await r.json()) as { layouts?: unknown }).layouts);
      this.error = null;
    } catch {
      this.error = "This page can't reach the agent, so your layouts didn't load.";
    }
  }

  /** The agent's copy: on load, or when another window or device saved. What's being changed
   * here goes first, and is about to be sent. */
  fromAgent(raw: unknown): void {
    this.loaded = true;
    if (this.#saving) return;
    const text = JSON.stringify(raw ?? []);
    if (text === this.#theirs) return;
    this.#theirs = text;
    this.all = parseLayouts(raw);
  }

  get(id: string | null | undefined): CustomLayout | null {
    return this.all.find((l) => l.id === id) ?? null;
  }

  /** Is there room for another? */
  get room(): boolean {
    return this.all.length < MAX_LAYOUTS;
  }

  /** A new one, or this one as it is now. */
  put(l: CustomLayout): void {
    this.all = this.all.some((x) => x.id === l.id) ? this.all.map((x) => (x.id === l.id ? l : x)) : [...this.all, l].slice(0, MAX_LAYOUTS);
    this.#changed();
  }

  /** Another name for it; an empty one keeps the name it has. */
  rename(id: string, name: string): void {
    const l = this.get(id);
    const clean = cleanText(name);
    if (l && clean && clean !== l.name) this.put({ ...l, name: clean });
  }

  remove(id: string): void {
    this.all = this.all.filter((l) => l.id !== id);
    this.#changed();
  }

  /** Another like it, last in the list; null when there's no room for one. */
  duplicate(id: string): CustomLayout | null {
    const l = this.get(id);
    if (!l || !this.room) return null;
    const copy = copyFor(l, l.screen, this.freeName(l.name, l.screen)).layout;
    this.put(copy);
    return copy;
  }

  /** One place earlier or later: the order they're listed in. */
  move(id: string, dir: -1 | 1): void {
    const at = this.all.findIndex((l) => l.id === id);
    const to = at + dir;
    if (at < 0 || to < 0 || to >= this.all.length) return;
    const next = [...this.all];
    [next[at], next[to]] = [next[to], next[at]];
    this.all = next;
    this.#changed();
  }

  /** A name no other layout for that screen has: "Flight 2". */
  freeName(name: string, screen: CustomLayout["screen"]): string {
    const taken = new Set(this.all.filter((l) => l.screen === screen).map((l) => l.name));
    if (!taken.has(name)) return name;
    for (let n = 2; ; n++) if (!taken.has(`${name} ${n}`)) return `${name} ${n}`;
  }

  #changed(): void {
    // (Never before the agent's have been heard of: what's sent takes their place.)
    if (this.#local || !this.loaded) return;
    if (this.#saving) clearTimeout(this.#saving);
    this.#saving = setTimeout(() => void this.flush(), SAVE_DELAY_MS);
  }

  /** Send what's waiting (the editor closing sends it at once). */
  async flush(): Promise<void> {
    if (!this.#saving) return;
    clearTimeout(this.#saving);
    this.#saving = null;
    this.#theirs = JSON.stringify(this.all);
    try {
      const r = await fetch("/api/layouts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ layouts: this.all }),
      });
      const body = (await r.json().catch(() => ({}))) as { error?: string };
      this.error = r.ok ? null : `Your changes weren't saved. ${body.error ?? `The agent turned them down (${r.status}).`}`;
    } catch {
      this.error = "Your changes weren't saved because this page can't reach the agent.";
    }
  }
}

export const layoutStore = new LayoutStore();
