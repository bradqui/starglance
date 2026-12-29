// The made-up language (decision 326.5): every English message with accents on its letters,
// about a third longer and in brackets. Nobody translates it. It's there to look at: a word
// that's cut off has lost its closing bracket, a sentence glued together in code shows its
// seams, and anything still in plain English never went through `t()`.
import accents from "./accents.json";
import { asks, format, mapText, type Message, type Node } from "./message";

// (Only letters every typeface the page loads has, so the words keep their face and their width.
// The list is a file of its own because the fit checks read it too, to find a button by its
// made-up name: site/scripts/fit.mjs.)
const ACCENTS: Record<string, string> = accents;
const accent = (text: string) => text.replace(/[A-Za-z]/g, (c) => ACCENTS[c] ?? c);
const NO_RULES = { plural: () => "other", number: (n: number) => String(n) };

/** How much longer: a third, as German and French run against English, and more for a
 *  short word, which grows the most. */
export function padding(length: number): number {
  return length <= 2 ? 0 : length <= 10 ? Math.ceil(length * 0.5) : Math.ceil(length * 0.35);
}

/** A message in the made-up language. With `max` (a word that has only so much room, as
 *  "NAV" has three letters) it's only accented: a real language has to fit there too. */
export function pseudo(m: Message, max?: number): Message {
  const accented = mapText(m, accent);
  if (max) return accented;
  // (Its length without its values: they're as long in every language.)
  const blank = Object.fromEntries([...asks(m).values].map((v) => [v, ""]));
  const own = format(m, blank, NO_RULES);
  // A number and its mark ("{n}%", "{value} {unit}") has no words of its own to grow.
  if ((own.match(/\p{L}/gu) ?? []).length < 2) return accented;
  const pad = "·".repeat(padding(own.length));
  const nodes: Node[] = typeof accented === "string" ? [accented] : accented;
  const first = nodes[0];
  const last = nodes[nodes.length - 1];
  const out = [...nodes];
  if (typeof first === "string") out[0] = `[${first}`;
  else out.unshift("[");
  if (typeof last === "string" && out.length > 1) out[out.length - 1] = `${last}${pad}]`;
  else if (out.length === 1 && typeof out[0] === "string") out[0] = `${out[0]}${pad}]`;
  else out.push(`${pad}]`);
  return out.length === 1 && typeof out[0] === "string" ? out[0] : out;
}
