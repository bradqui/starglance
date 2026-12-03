// Where ship holograms come from (spec decision 53): FleetYards' public API, read by the page
// that shows them (the agent never contacts FleetYards). Nothing is stored or re-hosted: the
// browser keeps the files in its own cache, and we keep only the index from class names to
// FleetYards' model names, for a week, in this browser.

export const FY = "https://api.fleetyards.net/v1";
const INDEX_KEY = "sg.fy.models.v1";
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

/** One request per address per page load. */
export function getJSON<T = unknown>(url: string): Promise<T> {
  let p = json.get(url);
  if (!p) {
    p = fetch(url, { credentials: "omit", referrerPolicy: "no-referrer" }).then((r) => {
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return r.json();
    });
    p.catch(() => json.delete(url)); // try again next time
    json.set(url, p);
  }
  return p as Promise<T>;
}

type ModelItem = { slug?: string; scIdentifier?: string | null };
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

let index: Promise<Record<string, string>> | null = null;

function readCached(): Record<string, string> | null {
  try {
    const raw = JSON.parse(localStorage.getItem(INDEX_KEY) ?? "null");
    if (raw && typeof raw.at === "number" && Date.now() - raw.at < INDEX_DAYS * 86_400_000 && raw.index) return raw.index;
  } catch {
    /* storage unavailable or junk: fetch it */
  }
  return null;
}

/** The index, from this browser's copy (a week) or FleetYards (a few requests). */
export function modelIndex(): Promise<Record<string, string>> {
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
      const built = indexOf(items);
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

/** FleetYards' model name for a ship's class, if it has one. */
export async function slugFor(cls: string | null | undefined): Promise<string | null> {
  const k = classKey(cls);
  if (!k) return null;
  return (await modelIndex())[k] ?? null;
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
