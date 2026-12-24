// What the player made here and the PC keeps for them (their layouts, their themes, their
// own languages; agent/starglance/kept.py), so every window and paired device has the same
// ones. Layouts and themes are changed on the PC, or on a device with Full control;
// languages on the PC only (decision 345.3). Without an agent (the demo) it lasts until the
// page closes.
import type { Said } from "./actions/said";
import { cleanText } from "./custom/model";
import { t } from "./lang/lang.svelte";
import { told } from "./told";

const SAVE_DELAY_MS = 400;

export abstract class KeptStore<T extends { id: string; name: string; private?: true }> {
  all = $state.raw<T[]>([]);
  /** Asked for, and answered. */
  loaded = $state(false);
  /** Why they couldn't be read or kept, said where it's drawn (`store.error()`). */
  error = $state.raw<Said | null>(null);
  /** A change made here hasn't reached the PC yet (an editor says Saving, then Saved). */
  waiting = $state(false);
  #local = false;
  #saving: ReturnType<typeof setTimeout> | null = null;
  /** The agent's copy as it was last heard of or sent. */
  #theirs = "";
  readonly #key: "layouts" | "themes" | "languages";
  readonly #most: number;
  readonly #parse: (raw: unknown) => T[];

  constructor(key: "layouts" | "themes" | "languages", most: number, parse: (raw: unknown) => T[]) {
    this.#key = key;
    this.#most = most;
    this.#parse = parse;
  }

  async load(local = false): Promise<void> {
    this.#local = local;
    if (local) {
      this.loaded = true;
      return;
    }
    try {
      const r = await fetch(`/api/${this.#key}`, { cache: "no-store" });
      if (!r.ok) throw new Error();
      this.fromAgent(((await r.json()) as Record<string, unknown>)[this.#key]);
      this.error = null;
    } catch {
      this.error = this.cantLoad();
    }
  }

  /** What to say when the PC's copy couldn't be had. */
  protected cantLoad(): Said {
    const kind = this.#key;
    return () => t("kit.kept.load", { kind });
  }

  /** The agent's copy: on load, or when another window or device saved. What's being changed
   * here goes first, and is about to be sent. */
  fromAgent(raw: unknown): void {
    this.loaded = true;
    if (this.#saving) return;
    const text = JSON.stringify(raw ?? []);
    if (text === this.#theirs) return;
    this.#theirs = text;
    this.all = this.#parse(raw);
  }

  get(id: string | null | undefined): T | null {
    return this.all.find((x) => x.id === id) ?? null;
  }

  /** Is there room for another? */
  get room(): boolean {
    return this.all.length < this.#most;
  }

  /** A new one, or this one as it is now. */
  put(x: T): void {
    this.all = this.all.some((y) => y.id === x.id) ? this.all.map((y) => (y.id === x.id ? x : y)) : [...this.all, x].slice(0, this.#most);
    this.#changed();
  }

  /** Another name for it; an empty one keeps the name it has. */
  rename(id: string, name: string): void {
    const x = this.get(id);
    const clean = cleanText(name);
    if (x && clean && clean !== x.name) this.put({ ...x, name: clean });
  }

  /** Never leaves this PC, or again goes where the player lets their looks go. */
  keepPrivate(id: string, on: boolean): void {
    const x = this.get(id);
    if (!x) return;
    const { private: _, ...open } = x;
    this.put((on ? { ...open, private: true } : open) as T);
  }

  remove(id: string): void {
    this.all = this.all.filter((x) => x.id !== id);
    this.#changed();
  }

  /** The same, under an id and a name of its own. */
  protected abstract copy(x: T): T;

  /** Another like it, last in the list; null when there's no room for one. */
  duplicate(id: string): T | null {
    const x = this.get(id);
    if (!x || !this.room) return null;
    const copy = this.copy(x);
    this.put(copy);
    return copy;
  }

  /** One place earlier or later: the order they're listed in. */
  move(id: string, dir: -1 | 1): void {
    const at = this.all.findIndex((x) => x.id === id);
    const to = at + dir;
    if (at < 0 || to < 0 || to >= this.all.length) return;
    const next = [...this.all];
    [next[at], next[to]] = [next[to], next[at]];
    this.all = next;
    this.#changed();
  }

  /** `name`, or with a number after it when one of these has it: "Flight 2". */
  protected unlike(name: string, among: T[]): string {
    const taken = new Set(among.map((x) => x.name));
    if (!taken.has(name)) return name;
    for (let n = 2; ; n++) if (!taken.has(`${name} ${n}`)) return `${name} ${n}`;
  }

  #changed(): void {
    // (Never before the agent's have been heard of: what's sent takes their place.)
    if (this.#local || !this.loaded) return;
    if (this.#saving) clearTimeout(this.#saving);
    this.waiting = true;
    this.#saving = setTimeout(() => void this.flush(), SAVE_DELAY_MS);
  }

  /** These in place of all there are, at once (a backup restored). Null when they're kept,
   * else why not, and then nothing has changed. */
  async replace(next: T[]): Promise<Said | null> {
    await this.flush();
    const before = this.all;
    this.all = next.slice(0, this.#most);
    if (this.#local) return null;
    await this.#send();
    const wrong = this.error;
    if (wrong) {
      this.all = before;
      this.error = null; // (whoever asked says it)
      this.#theirs = "";
    }
    return wrong;
  }

  /** Send what's waiting (the editor closing sends it at once). */
  async flush(): Promise<void> {
    if (!this.#saving) return;
    clearTimeout(this.#saving);
    this.#saving = null;
    await this.#send();
  }

  async #send(): Promise<void> {
    this.#theirs = JSON.stringify(this.all);
    try {
      const r = await fetch(`/api/${this.#key}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ [this.#key]: this.all }),
      });
      const body: unknown = await r.json().catch(() => ({}));
      const status = String(r.status);
      const why = told(body, () => t("kit.kept.refused", { status }));
      this.error = r.ok ? null : () => t("kit.kept.unsaved", { why: why() });
    } catch {
      this.error = () => t("kit.kept.unreachable");
    }
    if (!this.#saving) this.waiting = false; // (unless more was changed meanwhile)
  }
}
