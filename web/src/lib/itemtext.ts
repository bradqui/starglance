// What the game itself says about an item or a ship (decision 359.1): the agent finds it in
// the player's own game files, by the game's id for it or its whole name, when it's opened. CIG's text, so it's
// never kept here longer than the page, shared, or put in a test.
import { ask } from "./lists.svelte";

export interface ItemText {
  /** The facts most of them start with: "Size" "2". */
  facts: { label: string; value: string }[];
  /** The rest, a paragraph each. */
  words: string[];
}

const FACT = /^(\p{Lu}[^:.!?]{0,30}):\s*(\S.{0,79})$/u;
/** Said over it already: the page has the maker and the kind from the price lists. */
const SAID = new Set(["manufacturer", "item type"]);

/** A description in its two parts. `said`: the page shows the maker and the kind itself. */
export function parts(text: string, said = false): ItemText {
  const lines = text.split("\n").map((l) => l.trim());
  const facts: ItemText["facts"] = [];
  let i = 0;
  for (; i < lines.length; i++) {
    if (!lines[i]) continue;
    const m = FACT.exec(lines[i]);
    if (!m) break;
    if (!said || !SAID.has(m[1].toLowerCase())) facts.push({ label: m[1], value: m[2] });
  }
  const words = lines
    .slice(i)
    .join("\n")
    .split(/\n{2,}/)
    .map((p) => p.trim())
    .filter(Boolean);
  return { facts, words };
}

const known = new Map<string, string>();

/** Its description, or null for none. One that's there is remembered until the page closes; none
 * isn't, since the game may be found or patched meanwhile. */
export async function textOf(name: string, id: string, ship: boolean, signal: AbortSignal): Promise<string | null> {
  const key = `${ship} ${id} ${name}`;
  const have = known.get(key);
  if (have) return have;
  const { text } = await ask<{ text: string | null }>(`/api/finder/item?${new URLSearchParams({ about: name, ...(id ? { id } : {}), ...(ship ? { ship: "1" } : {}) })}`, { signal, cache: "no-store" });
  if (text) known.set(key, text);
  return text || null;
}
