// What the page keeps of things that are slow to make and heavy to hold (a ship's model,
// prepared for drawing): made once, shared by everyone who shows it, and freed when nobody
// has for a while and the page holds more than it should. Nothing here knows about three.js.

/** One thing kept. */
export interface Kept<T> {
  key: string;
  /** It, once made. */
  ready: Promise<T>;
  /** Holders, loads under way included. */
  users: number;
  /** What it costs in memory (its maker says, as it makes it). */
  bytes: number;
  /** When its last holder let go. */
  idleSince: number;
  /** Never freed. */
  pinned: boolean;
}

export class Keep<T> {
  private items = new Map<string, Kept<T>>();
  private timer: ReturnType<typeof setTimeout> | null = null;

  /** `limit`: bytes kept in all, held or not, before what nobody holds is freed. `free`
   * lets a thing's memory go. */
  constructor(
    private limit: number,
    private free: (value: T, item: Kept<T>) => void,
    private now: () => number = () => performance.now(),
  ) {}

  /** The thing under a key, made if the page hasn't got it (or its last try failed). */
  get(key: string, make: (item: Kept<T>) => Promise<T>, pinned = false): Kept<T> {
    let item = this.items.get(key);
    if (!item) {
      const mine: Kept<T> = { key, users: 0, bytes: 0, idleSince: 0, pinned, ready: null as unknown as Promise<T> };
      mine.ready = make(mine);
      mine.ready.then(
        () => this.soon(), // more is kept now: is it too much?
        () => {
          if (this.items.get(key) === mine) this.items.delete(key); // try again next time
        },
      );
      this.items.set(key, mine);
      item = mine;
    }
    return item;
  }

  /** A holder: takes things as it needs them, gives them all back together. */
  hold(): Hold<T> {
    return new Hold<T>(this);
  }

  /** In memory now. */
  get bytes(): number {
    let n = 0;
    for (const i of this.items.values()) n += i.bytes;
    return n;
  }
  has(key: string): boolean {
    return this.items.has(key);
  }

  /** Free what nobody holds, longest idle first, until what's kept fits the limit. What's
   * held is never freed, however much there is. */
  sweep(): void {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    let total = this.bytes;
    if (total <= this.limit) return;
    const idle = [...this.items.values()]
      .filter((i) => i.users <= 0 && !i.pinned && i.bytes > 0)
      .sort((a, b) => a.idleSince - b.idleSince);
    for (const item of idle) {
      if (total <= this.limit) break;
      total -= item.bytes;
      this.items.delete(item.key);
      void item.ready.then((v) => this.free(v, item));
    }
  }

  /** @internal A holder let go. */
  released(item: Kept<T>): void {
    item.users--;
    item.idleSince = this.now();
    this.soon();
  }

  /** Sweep shortly, not now: what was let go may be taken again at once by the view that
   * replaces the one that closed. */
  private soon(): void {
    this.timer ??= setTimeout(() => this.sweep(), 1000);
  }
}

export class Hold<T> {
  private held: Kept<T>[] = [];
  private over = false;
  constructor(private keep: Keep<T>) {}

  /** Wait for a thing and hold it. After `release` nothing more is held (a load that was
   * overtaken still gets its answer, and drops it). */
  async take(item: Kept<T>): Promise<T> {
    if (!this.over) {
      item.users++;
      this.held.push(item);
    }
    return item.ready;
  }

  release(): void {
    if (this.over) return;
    this.over = true;
    for (const item of this.held) this.keep.released(item);
    this.held = [];
  }
}
