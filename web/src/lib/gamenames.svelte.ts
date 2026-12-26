// The game's own names in the game's language (decision 376.1).
//
// Everything the agent sends, keeps and compares is in English: a snapshot's place, a
// route's destination, an event's name. A game in French or Korean shows its own names, so
// the agent also tells its own pages, and nobody else, what each English name it gave is
// called in the game's language (a `game_names` message). That table is kept here, beside
// the live store and never in it, and is used at the last step of drawing: `gameName(x)`.
// Whatever compares names (a meeting point, a ship's model, a search) still sees English.
//
// Only for your own game: what other members' PCs send stays as it came (they have no
// table of yours, and a fleet needs one spelling), so the fleet's views don't use this.
// A name is drawn as text and nothing else.

const MOST = 4096;
/** The agent takes no name longer than 80 characters; anything longer isn't one. */
const LONGEST = 120;

let table = $state.raw<ReadonlyMap<string, string>>(new Map());

/** The table as the agent sent it (`names` of a `game_names` message); anything else, or
 * nothing, is no table. Each entry is read again here: a string for a string, of a
 * name's length. */
export function setGameNames(names: unknown): void {
  const next = new Map<string, string>();
  if (names && typeof names === "object" && !Array.isArray(names)) {
    for (const [english, local] of Object.entries(names)) {
      if (next.size >= MOST) break;
      if (typeof local !== "string" || !english || !local) continue;
      if (english.length > LONGEST || local.length > LONGEST) continue;
      next.set(english, local);
    }
  }
  if (next.size || table.size) table = next;
}

/** One of the game's names as the game shows it: in the game's language where the agent
 * said what that is, else as it came. For drawing only. */
export function gameName(name: string): string;
export function gameName(name: string | null | undefined): string | null;
export function gameName(name: string | null | undefined): string | null {
  if (name == null) return null;
  return table.get(name) ?? name;
}

/** A name as it came. */
export function asItCame(name: string): string {
  return name;
}

/** How names are shown for somebody's data: your own in the game's language (`who` is not
 * set: lib/context.ts), another member's as their PC sent them. */
export function namesFor(ctx: { who?: string }): (name: string) => string {
  return ctx.who == null ? gameName : asItCame;
}
