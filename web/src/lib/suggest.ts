// What a field offers while a name is typed (spec decision 416.1): places from the PC's own list
// (`placelist.py`), for the field in components/tools/Suggest.svelte. Whatever is typed is fine
// without any of it.
import { placeKey } from "./cargo";
import { toolCall } from "./tools.svelte";

/** One match to offer. */
export interface Choice {
  /** What the field gets. */
  label: string;
  /** A second line: which one it is. */
  sub?: string;
  /** Its id, where a pick keeps one. */
  id?: string;
}

/** A place the PC knows by name. */
export interface KnownPlace {
  label: string;
  system: string | null;
  body: string | null;
}
export interface KnownPlaces {
  /** Those you've used, the last first. */
  yours: KnownPlace[];
  rest: KnownPlace[];
}

export const OFFERED = 6;
/** The words the field says: every one of them is here. */
export const WORDS = {
  here: "You're here",
  many: (n: number): string => (n === 1 ? "1 match" : `${n} matches`),
};

const where = (p: KnownPlace): string => [p.body && placeKey(p.body) !== placeKey(p.label) ? p.body : "", p.system ?? ""].filter(Boolean).join(", ");

/** The places to offer: with nothing typed, where you are and then yours; else those with every
 * word in them, the ones that start with it first, and yours before the rest. `here`: as the page
 * says where you are, "landing|body|system". */
export function findPlaces(all: KnownPlaces | null, q: string, here = ""): Choice[] {
  const [landing, body, system] = here.split("|");
  const at = landing || body || "";
  const isHere = (p: KnownPlace) => !!at && (placeKey(p.label) === placeKey(at) || (placeKey(p.label) === placeKey(`${at} (${system})`) && p.system === system));
  const every = [...(all?.yours ?? []), ...(all?.rest ?? [])];
  const mine = every.find(isHere) ?? (at ? { label: at, body: body || null, system: system || null } : null);
  const say = (p: KnownPlace): Choice => ({ label: p.label, sub: [p === mine ? WORDS.here : "", where(p)].filter(Boolean).join(" · ") });
  const typed = placeKey(q);
  if (!typed) return [...(mine ? [mine] : []), ...(all?.yours ?? []).filter((p) => p !== mine)].slice(0, OFFERED).map(say);
  if (typed.length < 2) return [];
  const words = q.split(/\s+/).map(placeKey).filter(Boolean);
  const rank = (p: KnownPlace): number => {
    const key = placeKey(p.label);
    if (key.startsWith(typed)) return 0;
    if (key.includes(typed)) return p.label.split(/[\s-]+/).some((w) => placeKey(w).startsWith(words[0])) ? 1 : 2;
    return words.every((w) => key.includes(w)) ? 3 : 9;
  };
  const from = mine && !every.includes(mine) ? [mine, ...every] : every;
  return from
    .map((p) => ({ p, r: rank(p) }))
    .filter((x) => x.r < 9)
    .sort((a, b) => a.r - b.r) // yours stay before the rest: sorting keeps their order
    .slice(0, OFFERED)
    .map((x) => say(x.p));
}

const KEEP_MS = 60_000;
let kept: { t: number; ask: Promise<KnownPlaces> } | null = null;
/** The PC's list, asked for when a field needs it and kept for a minute. None: null. */
export function askPlaces(now = Date.now()): Promise<KnownPlaces | null> {
  if (!kept || now - kept.t > KEEP_MS) {
    const ask = toolCall<KnownPlaces>("cargo", { action: "places" });
    const mine = (kept = { t: now, ask });
    ask.catch(() => kept === mine && (kept = null));
  }
  return kept.ask.catch(() => null);
}
