// Pictures of items and ships, from FleetYards (spec decision 354.1): one is looked up when
// it's opened, by the page and never the agent, and only once this browser said yes. Nothing
// is stored: the browser keeps the files in its own cache, and we keep which item has which
// picture, or none, until the page closes.
//
// Never a guess: a ship part is found by the game's own id, a ship by its whole name and its
// maker, and anything else by its exact name, when one thing has it.

import { askFleetYards, failed, fileAt, FILES, FY, getJSON, nameWords, paused } from "./holo/models";
import { SHIPS } from "./sections";

export interface Pictured {
  /** The game's own id for it, or its source's number with the source's name in front
   * ("uex-i12") where the game's isn't known (decision 287.4). */
  id: string;
  name: string;
  section: string;
  maker: string;
  /** Another kind of thing has this name too, so the name alone never says which picture (440.1). */
  twin?: boolean;
}

interface Maker {
  name?: string | null;
  longName?: string | null;
  shortName?: string | null;
  code?: string | null;
}
interface Picture {
  smallUrl?: string | null;
}
interface File {
  url?: string | null;
}
interface Row {
  slug?: string | null;
  name?: string | null;
  scRef?: string | null;
  manufacturer?: Maker | null;
  media?: { storeImage?: Picture | null; holo?: File | null; holoLite?: File | null } | null;
  storeImage?: Picture | null;
}

export { SHIPS };
type List = "components" | "equipment";
/** Which of FleetYards' lists has a section's things. Any other section is gear. */
const LISTS: Record<string, List[]> = {
  "Vehicle Weapons": ["components"],
  Systems: ["components"],
  Propulsion: ["components"],
  Avionics: ["components"],
  Module: ["components"],
  Liveries: ["components"],
  // Some of both: the second is asked only when the first hasn't it.
  Utility: ["components", "equipment"],
  Miscellaneous: ["equipment", "components"],
  Other: ["equipment", "components"],
};
export function listsFor(section: string): List[] {
  return Object.hasOwn(LISTS, section) ? LISTS[section] : ["equipment"];
}

/** An item's name, and as FleetYards writes a magazine's ("(30 Cap)" there is "(30 cap)"). */
export function spellings(name: string): string[] {
  return [...new Set([name, name.replace(/ Cap\)$/, " cap)")])];
}

const GAME_ID = /^[\da-f]{8}(-[\da-f]{4}){3}-[\da-f]{12}$/i;

/** The one of FleetYards' answers that is this item. The game's id settles it; without one on
 * both sides it's the exact name, if a single thing has it. */
export function sameItem(item: Pictured, rows: Row[]): Row | null {
  const id = GAME_ID.test(item.id) ? item.id.toLowerCase() : "";
  const byId = id && rows.find((r) => r.scRef?.toLowerCase() === id);
  if (byId) return byId;
  if (item.twin) return null;
  const names = spellings(item.name);
  const named = rows.filter((r) => names.includes(r.name ?? ""));
  return named.length === 1 && !(id && named[0].scRef) ? named[0] : null;
}

/** Words that only say what kind of ship it is, which FleetYards leaves out of its names
 * ("C2 Hercules Starlifter", "Ares Star Fighter Ion", "Nova Tank", "C8R Pisces Rescue"). */
const KIND = /\b(?:Starlifter|Star Fighter|Tank|Rescue)\b/g;
const tidy = (s: string) => s.replace(/\s+/g, " ").trim();

/** What a ship may be called at FleetYards, which leaves the maker out: its name without the
 * first word, without the first two, and so on. */
export function shipNames(name: string): string[] {
  const out = new Set<string>();
  for (const n of [tidy(name), tidy(name.replace(KIND, ""))]) {
    const words = n.split(" ");
    for (let i = 0; i < words.length; i++) out.add(words.slice(i).join(" "));
  }
  return [...out];
}

/** The model that is this ship: its whole name, and before it only its maker. ("Cutlass
 * Black" isn't in "Drake Cutlass Red", and an "MPUV" isn't an "MPUV Tractor".) */
export function sameShip(ship: Pictured, rows: Row[]): Row | null {
  const plain = (s: string | null | undefined) => nameWords(s).join(" ");
  const whole = [plain(ship.name), plain(ship.name.replace(KIND, ""))];
  const fits = rows.filter((r) => {
    const name = plain(r.name);
    const m = r.manufacturer ?? {};
    const makers = [m.name, m.longName, m.shortName, m.code].map(plain);
    return (
      !!name &&
      whole.some((w) => {
        if (w === name) return true;
        if (!w.endsWith(` ${name}`)) return false;
        const before = w.slice(0, -name.length - 1);
        // Its maker's name, or one word for it ("C.O.") when the maker is the same.
        return makers.includes(before) || (!before.includes(" ") && !!ship.maker && makers.includes(plain(ship.maker)));
      })
    );
  });
  return fits.length === 1 ? fits[0] : null;
}

async function ask(list: List | "models", names: string[]): Promise<Row[]> {
  const q = new URLSearchParams(names.map((n) => ["q[nameIn][]", n]));
  const said = await askFleetYards<{ items?: Row[] } | Row[]>(`${FY}/${list}?${q}`);
  const rows = Array.isArray(said) ? said : said?.items;
  return Array.isArray(rows) ? rows : [];
}

/** One of FleetYards' files, at the address the page may load it from; null for anything else. */
export function fileOf(url: unknown): string | null {
  const at = typeof url === "string" ? fileAt(url) : "";
  return at.startsWith(FILES) ? at : null;
}

/** Its small picture's address (500 px at most), if that's where pictures come from. */
export function pictureIn(row: Row | null): string | null {
  return fileOf((row?.media?.storeImage ?? row?.storeImage)?.smallUrl);
}

/** Its 3D model's file, a ship's lighter one if there is one, from the same place. */
export function modelIn(row: Row | null): string | null {
  return fileOf((row?.media?.holoLite ?? row?.media?.holo)?.url);
}

/** Which of FleetYards' things an item with a picture turned out to be, for its model. */
const found = new Map<string, { list: List | "models"; row: Row }>();
async function find(item: Pictured): Promise<string | null> {
  const is = (list: List | "models", row: Row | null) => {
    const url = pictureIn(row);
    if (row && url) found.set(item.id, { list, row });
    return url;
  };
  if (item.section === SHIPS) return is("models", sameShip(item, await ask("models", shipNames(item.name))));
  for (const list of listsFor(item.section)) {
    const row = sameItem(item, await ask(list, spellings(item.name)));
    if (row) return is(list, row);
  }
  return null;
}

/** The 3D model of an item whose picture was found, or null for none (decision 389.1): the very
 * thing the picture is of, so never a model of something else. A ship's is in the answer its
 * picture came from; for the rest only the thing's own answer says, which is asked for once. */
export async function modelOf(item: Pictured): Promise<string | null> {
  const it = found.get(item.id);
  if (!it) return null;
  if (it.list === "models") return modelIn(it.row);
  return it.row.slug ? modelIn(await getJSON<Row>(`${FY}/${it.list}/${encodeURIComponent(it.row.slug)}`)) : null;
}

const known = new Map<string, Promise<string | null>>();
/** The items known to have none. */
const nones = new Set<string>();

/** Whether there's surely no picture to wait for: it has none, or FleetYards can't be asked
 * now. */
export const noneNow = (item: Pictured): boolean => nones.has(item.id) || paused();

/** An item's picture, or null for none, which is remembered too. It fails when FleetYards
 * can't be asked now, and that isn't remembered. */
export function pictureOf(item: Pictured): Promise<string | null> {
  if (paused()) return Promise.reject(new Error("FleetYards asked for a pause"));
  let p = known.get(item.id);
  if (!p) {
    p = find(item);
    p.then(
      (url) => void (url || nones.add(item.id)),
      () => known.delete(item.id),
    );
    known.set(item.id, p);
  }
  return p;
}

/** Looks an opened item's picture up and hands it over, or says there's none, unless the item
 * was closed first: what this returns closes it. */
export function lookUp(item: Pictured, show: (url: string) => void, none: () => void = () => {}): () => void {
  let open = true;
  pictureOf(item).then(
    (url) => {
      if (open) (url ? show : none)(url ?? "");
    },
    () => open && none(), // none now: it's asked for again another time
  );
  return () => {
    open = false;
  };
}

/** A picture didn't load: FleetYards is left alone for a while, as after any failure. */
export const didntLoad = failed;
