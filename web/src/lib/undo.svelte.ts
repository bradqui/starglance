// Undo and redo for an editor that keeps every change at once: the thing as it was before
// each one. Changes with the same `key` right after another (typing a name, dragging a
// slider) are one step back.
const MOST = 100;
const TOGETHER_MS = 1000;

export class Undo<T extends object> {
  #back = $state.raw<T[]>([]);
  #again = $state.raw<T[]>([]);
  #key = "";
  #at = 0;
  readonly #get: () => T | null;
  readonly #put: (v: T) => void;

  constructor(get: () => T | null, put: (v: T) => void) {
    this.#get = get;
    this.#put = put;
  }

  get canUndo(): boolean {
    return this.#back.length > 0;
  }
  get canRedo(): boolean {
    return this.#again.length > 0;
  }

  /** Keep a change; false when there's none. */
  commit(next: T | null | undefined, key = ""): boolean {
    const now = this.#get();
    if (!next || !now || next === now) return false;
    const at = Date.now();
    if (!key || key !== this.#key || at - this.#at > TOGETHER_MS) this.#back = [...this.#back.slice(1 - MOST), now];
    this.#key = key;
    this.#at = at;
    this.#again = [];
    this.#put(next);
    return true;
  }

  undo(): void {
    const to = this.#back.at(-1);
    const now = this.#get();
    if (!to || !now) return;
    this.#back = this.#back.slice(0, -1);
    this.#again = [...this.#again, now];
    this.#key = "";
    this.#put(to);
  }
  redo(): void {
    const to = this.#again.at(-1);
    const now = this.#get();
    if (!to || !now) return;
    this.#again = this.#again.slice(0, -1);
    this.#back = [...this.#back, now];
    this.#key = "";
    this.#put(to);
  }
  /** Another thing is being edited. */
  clear(): void {
    this.#back = [];
    this.#again = [];
    this.#key = "";
  }
}
