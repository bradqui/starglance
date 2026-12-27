// Where ship holograms come from (spec decision 53): FleetYards' public API, read by the page
// that shows them (the agent asks FleetYards only for the mounts of a ship picked in the Market, decision 370.1). Nothing is stored or re-hosted: the
// browser keeps the files in its own cache, and we keep only the index from class names (and
// model names, for a ship known only by name) to FleetYards' model names, for a week, in this
// browser.

export const FY = "https://api.fleetyards.net/v1";
/** Where FleetYards' files are asked for: the page's own rules allow no other (pagepolicy.py). */
export const FILES = "https://api.fleetyards.net/files/";
const ALSO = "https://fleetyards.net/files/";
/** A file's address as we ask for it. FleetYards gives the same files at either of two addresses,
 * and only its API's is one the page may load from. Anything else stays as it is. */
export const fileAt = (url: string): string => (url.startsWith(ALSO) ? FILES + url.slice(ALSO.length) : url);

const INDEX_KEY = "sg.fy.models.v2";
const INDEX_DAYS = 7;
const PER_PAGE = 240;
const MAX_PAGES = 5;

/** The game's class name as FleetYards' `scIdentifier`: lower case ("ORIG_m80" → "orig_m80"). */
export function classKey(cls: string | null | undefined): string {
  // A ship's id ("ORIG_m80_944712252115", the fleet page's and Wingmates') is its class and
  // its instance: the class is what FleetYards knows.
  return (cls ?? "").trim().replace(/_\d{6,}$/, "").toLowerCase();
}

/** A gun from the telemetry ("ESPR_BallisticCannon_S4_944712252201") as the end of
 * FleetYards' component name ("espr-ballisticcannon-s4"): the class without its instance id,
 * lower case, hyphens. */
export function gunKey(name: string): string {
  return name.replace(/_\d+$/, "").toLowerCase().replace(/_/g, "-");
}

/** An item's size from its name ("..._S4" → 4), 0 when it doesn't say. */
export function sizeOf(name: string | null | undefined): number {
  const m = /_s(\d+)(?:_|$)/i.exec(name ?? "");
  return m ? Number(m[1]) : 0;
}

const json = new Map<string, Promise<unknown>>();

// Within FleetYards' limits (docs.fleetyards.net, API v1: rate limits and errors): 5,000
// requests an hour for each address, which everyone behind the same router shares. This
// page asks for little (the index once a week, a few requests for each ship it shows), and
// when FleetYards asks it to wait, every page of it waits: after a 429 until FleetYards'
// hour starts again (X-RateLimit-Reset: a browser can't read Retry-After from FleetYards),
// and before then when fewer than LOW requests are left in the hour. After FleetYards
// fails (5xx, or no answer), a pause that grows each time, up to half an hour.
const LOW = 20;
const PAUSE_MS = 30_000;
const PAUSE_MAX_MS = 30 * 60_000;
const HOUR_MS = 3600_000;
let holdUntil = 0;
let fails = 0;

/** When FleetYards' hour starts again, from an answer; an hour from now if it doesn't say. */
function resetOf(r: Response): number {
  const at = Date.parse(r.headers.get("X-RateLimit-Reset") ?? "");
  return Number.isFinite(at) ? at : Date.now() + HOUR_MS;
}

/** FleetYards didn't answer, or something of its didn't load. */
export function failed(): void {
  fails += 1;
  holdUntil = Math.max(holdUntil, Date.now() + Math.min(PAUSE_MS * 2 ** (fails - 1), PAUSE_MAX_MS));
}

/** Whether FleetYards asked for a pause, or has failed: then nothing is asked of it, pictures
 * included. */
export function paused(): boolean {
  return Date.now() < holdUntil;
}

/** Asks FleetYards once, unless it asked for a pause. Keeps nothing. */
export async function askFleetYards<T = unknown>(url: string): Promise<T> {
  if (paused()) throw new Error("FleetYards asked for a pause");
  let r: Response;
  try {
    r = await fetch(url, { credentials: "omit", referrerPolicy: "no-referrer" });
  } catch (e) {
    failed(); // no answer: offline, or FleetYards down
    throw e;
  }
  const left = r.headers.get("X-RateLimit-Remaining");
  if (left !== null && left !== "" && Number(left) < LOW) holdUntil = Math.max(holdUntil, resetOf(r));
  if (r.status === 429) holdUntil = Math.max(holdUntil, resetOf(r));
  else if (r.status >= 500) failed();
  else if (r.ok) fails = 0;
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

/** One request per address per page load, and none while FleetYards asked for a pause. */
export function getJSON<T = unknown>(url: string): Promise<T> {
  let p = json.get(url);
  if (!p) {
    p = askFleetYards(url);
    p.catch(() => json.delete(url)); // try again next time
    json.set(url, p);
  }
  return p as Promise<T>;
}

type ModelItem = { slug?: string; scIdentifier?: string | null; name?: string | null };
type Page = { items?: ModelItem[]; meta?: { pagination?: { totalPages?: number } } } | ModelItem[];

/** class name → FleetYards slug, from a list of models. */
export function indexOf(items: ModelItem[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const m of items) {
    const k = classKey(m.scIdentifier);
    if (k && m.slug && !(k in out)) out[k] = m.slug;
  }
  return out;
}

const ROMAN: Record<string, string> = { i: "1", ii: "2", iii: "3", iv: "4", v: "5", vi: "6" };

/** A ship name's words, matched the way the hub matches them (fleet._words): lower case,
 * hyphens apart, "Mk II" as "mk2", so "Anvil F7A Hornet Mk II" holds "F7A Hornet Mk II". */
export function nameWords(name: string | null | undefined): string[] {
  const out: string[] = [];
  for (const w of (name ?? "").toLowerCase().replace(/-/g, " ").split(/\s+/).filter(Boolean)) {
    const last = out.length - 1;
    if (out[last] === "mk" && (w in ROMAN || /^\d+$/.test(w))) out[last] = "mk" + (ROMAN[w] ?? w);
    else out.push(w);
  }
  return out;
}

/** [a model name's words, its slug], from a list of models. */
export function namesOf(items: ModelItem[]): [string, string][] {
  const out: [string, string][] = [];
  for (const m of items) {
    const words = nameWords(m.name);
    if (words.length && m.slug) out.push([words.join(" "), m.slug]);
  }
  return out;
}

/** The model a ship known only by name is (a ship channel's "RSI Constellation Taurus",
 * aboard someone's ship): the one whose whole name is in it, the most specific when several
 * are ("Constellation Taurus" over "Constellation"). */
export function matchName(name: string | null | undefined, names: [string, string][]): string | null {
  const have = new Set(nameWords(name));
  let best: string | null = null;
  let most = 0;
  for (const [words, slug] of names) {
    const ws = words.split(" ");
    if (ws.length > most && ws.every((w) => have.has(w))) {
      best = slug;
      most = ws.length;
    }
  }
  return best;
}

/** By class name, and the names for a ship known only by name. */
export interface ModelIndex {
  cls: Record<string, string>;
  names: [string, string][];
}

let index: Promise<ModelIndex> | null = null;

function readCached(): ModelIndex | null {
  try {
    const raw = JSON.parse(localStorage.getItem(INDEX_KEY) ?? "null");
    const fresh = raw && typeof raw.at === "number" && Date.now() - raw.at < INDEX_DAYS * 86_400_000;
    if (fresh && raw.index?.cls && Array.isArray(raw.index.names)) return raw.index;
  } catch {
    /* storage unavailable or junk: fetch it */
  }
  return null;
}

/** The index, from this browser's copy (a week) or FleetYards (a few requests). */
export function modelIndex(): Promise<ModelIndex> {
  if (!index) {
    index = (async () => {
      const cached = readCached();
      if (cached) return cached;
      const items: ModelItem[] = [];
      for (let page = 1; page <= MAX_PAGES; page++) {
        const data = await getJSON<Page>(`${FY}/models?perPage=${PER_PAGE}&page=${page}`);
        const list = Array.isArray(data) ? data : (data.items ?? []);
        items.push(...list);
        const pages = Array.isArray(data) ? 1 : (data.meta?.pagination?.totalPages ?? 1);
        if (page >= pages || !list.length) break;
      }
      const built: ModelIndex = { cls: indexOf(items), names: namesOf(items) };
      try {
        localStorage.setItem(INDEX_KEY, JSON.stringify({ at: Date.now(), index: built }));
      } catch {
        /* fine: next page load asks again */
      }
      return built;
    })();
    index.catch(() => (index = null));
  }
  return index;
}

/** FleetYards' model name for a ship: by its class, else by its name (a ship someone is
 * aboard is known only by name; and FleetYards hasn't every class). */
export async function slugFor(cls: string | null | undefined, name?: string | null): Promise<string | null> {
  const k = classKey(cls);
  if (!k && !name) return null;
  const idx = await modelIndex();
  return (k ? idx.cls[k] : null) ?? matchName(name, idx.names);
}

/** Whether FleetYards could show each of a ship's liveries on it, and a small picture of each, by
 * its id for them (decision 386.1). The list is asked for with the first look at them. */
export async function liveriesOf(cls: string, name: string): Promise<Map<string, { painted: boolean; picture: string | null }>> {
  const slug = await slugFor(cls, name);
  if (!slug) return new Map();
  const { coatsOf } = await import("./paint");
  return new Map([...(await coatsOf(slug))].map(([id, x]) => [id, { painted: !!x.coat, picture: x.picture }]));
}

let guns: Promise<{ slug?: string }[]> | null = null;

/** The hologram of a fitted gun, by its telemetry name, if FleetYards has it. */
export async function gunHolo(name: string): Promise<string | null> {
  const key = gunKey(name);
  guns ??= getJSON<{ items?: { slug?: string }[] } | { slug?: string }[]>(`${FY}/components/weapons`).then(
    (d) => (Array.isArray(d) ? d : (d.items ?? [])),
  );
  const hit = (await guns).find((x) => x.slug?.endsWith("-" + key));
  if (!hit?.slug) return null;
  const c = await getJSON<{ media?: { holo?: { url?: string } } }>(`${FY}/components/${hit.slug}`);
  return c.media?.holo?.url ?? null;
}

type Component = { scKey?: string | null; slug?: string; media?: { holo?: { url?: string } } };
const partHolos = new Map<string, string>();
/** A part's hologram, as a ship's own list says it (decision 385.1): not asked for again. */
export function keepHolo(cls: string, url: string): void {
  partHolos.set(cls.toLowerCase(), url);
}
/** The hologram of any part by its class, if FleetYards has it. Its list goes by name, and several
 * parts share one ("VariPuck S3 Gimbal Mount"), so the class picks among them. */
export async function partHolo(cls: string, name: string): Promise<string | null> {
  const key = cls.toLowerCase();
  const kept = partHolos.get(key);
  if (kept) return kept;
  const found = await getJSON<{ items?: Component[] }>(`${FY}/components?perPage=${PER_PAGE}&q[nameIn][]=${encodeURIComponent(name)}`);
  const slug = found.items?.find((x) => x.scKey?.toLowerCase() === key)?.slug;
  if (!slug) return null;
  const url = (await getJSON<Component>(`${FY}/components/${slug}`)).media?.holo?.url;
  if (url) keepHolo(key, url);
  return url ?? null;
}
