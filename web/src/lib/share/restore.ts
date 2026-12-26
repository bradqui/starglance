// Restoring a backup: what's in it beside what this PC has (issue 249). It only ever adds,
// skips what's the same, and asks about what has the same name and is different. Nothing here
// changes anything: `merge` says what there would be, and lib/share/pc.ts puts it there.
import { newId as newPageId, type DeckPage } from "../actions/model";
import { copyFor, MAX_LAYOUTS, type CustomLayout } from "../custom/model";
import { MAX_LANGUAGES, newLanguageId, roomFor, type OwnLanguage } from "../lang/own";
import { MAX_THEMES, newThemeId, type CustomTheme } from "../look/model";
import type { Prefs } from "../prefs.svelte";
import { coverLayout, coverPage } from "./buttons";
import { MAX_PAGES } from "./file";

export interface Made {
  layouts: CustomLayout[];
  themes: CustomTheme[];
  pages: DeckPage[];
  /** The player's own languages (decision 345.5). */
  languages: OwnLanguage[];
}
export type What = keyof Made;
/** About one that's here too, but different: keep mine, the file's in its place, or both. */
export type Choice = "mine" | "file" | "both";

export interface Item<T = CustomLayout | CustomTheme | DeckPage | OwnLanguage> {
  key: string;
  theirs: T;
  /** The one here it's like. */
  mine: T | null;
  same: boolean;
}
export interface Compared {
  layouts: Item<CustomLayout>[];
  themes: Item<CustomTheme>[];
  pages: Item<DeckPage>[];
  languages: Item<OwnLanguage>[];
}

/** A value as text that's the same whatever order its keys came in. */
function steady(v: unknown): string {
  if (Array.isArray(v)) return `[${v.map(steady).join(",")}]`;
  if (v && typeof v === "object")
    return `{${Object.entries(v)
      .filter(([, x]) => x !== undefined)
      .sort(([a], [b]) => (a < b ? -1 : 1))
      .map(([k, x]) => `${JSON.stringify(k)}:${steady(x)}`)
      .join(",")}}`;
  return JSON.stringify(v) ?? "null";
}
/** What it is, without the ids it happens to have here or there, or the order of its parts. */
const layoutText = ({ id: _, parts, ...l }: CustomLayout) =>
  steady({ ...l, parts: parts.map(({ id: _id, in: _in, ...p }) => steady(p)).sort() });
const themeText = ({ id: _, ...t }: CustomTheme) => steady(t);
const pageText = ({ id: _, items, ...p }: DeckPage) => steady({ ...p, items: items.map(({ id: _id, ...i }) => steady(i)).sort() });
const languageText = ({ id: _, ...l }: OwnLanguage) => steady(l);

function match<T extends { id: string; name: string }>(what: What, theirs: T[], mine: T[], text: (x: T) => string, alike: (a: T, b: T) => boolean): Item<T>[] {
  const left = new Set(mine);
  const mineText = new Map(mine.map((m) => [m, text(m)]));
  const found = new Map<T, { mine: T | null; same: boolean }>();
  const take = (find: (t: T, m: T) => boolean, same: boolean) => {
    for (const t of theirs) {
      if (found.has(t)) continue;
      const m = [...left].find((x) => find(t, x));
      if (!m) continue;
      left.delete(m);
      found.set(t, { mine: m, same });
    }
  };
  // The same first, so one that's here already is never offered against another.
  const theirText = new Map(theirs.map((t) => [t, text(t)]));
  take((t, m) => theirText.get(t) === mineText.get(m), true);
  take((t, m) => t.id === m.id, false);
  take(alike, false);
  return theirs.map((t, i) => ({ key: `${what}-${i}`, theirs: t, ...(found.get(t) ?? { mine: null, same: false }) }));
}

export function compare(file: Made, here: Made): Compared {
  return {
    layouts: match("layouts", file.layouts, here.layouts, layoutText, (a, b) => a.name === b.name && a.screen === b.screen),
    themes: match("themes", file.themes, here.themes, themeText, (a, b) => a.name === b.name),
    pages: match("pages", file.pages, here.pages, pageText, (a, b) => a.name === b.name),
    languages: match("languages", file.languages, here.languages, languageText, (a, b) => a.name === b.name),
  };
}

export interface Merged extends Made {
  added: Record<What, number>;
  replaced: number;
  /** Names of what there was no room for. */
  left: string[];
  /** The same for languages, which have a room of their own: fewer, and only so much text. */
  leftWords: string[];
  /** A layout's or theme's id in the file, and the one it has here. */
  ids: Map<string, string>;
}

const unlike = (name: string, taken: Set<string>): string => {
  if (!taken.has(name)) return name;
  for (let n = 2; ; n++) if (!taken.has(`${name} ${n}`)) return `${name} ${n}`;
};

/** What there is here with the file's put in. `choice` is asked about the different ones. */
export function merge(c: Compared, here: Made, choice: (key: string) => Choice): Merged {
  const out: Merged = {
    layouts: [...here.layouts],
    themes: [...here.themes],
    pages: [...here.pages],
    languages: [...here.languages],
    added: { layouts: 0, themes: 0, pages: 0, languages: 0 },
    replaced: 0,
    left: [],
    leftWords: [],
    ids: new Map(),
  };

  function go<T extends { id: string; name: string }>(what: What, items: Item<T>[], most: number, add: (t: T, list: T[]) => T, cover: (t: T) => T, room: (t: T, list: T[]) => boolean = () => true, left = out.left): void {
    const list = out[what] as unknown as T[];
    for (const it of items) {
      if (it.mine && (it.same || choice(it.key) === "mine")) {
        out.ids.set(it.theirs.id, it.mine.id);
      } else if (it.mine && choice(it.key) === "file") {
        const at = list.findIndex((x) => x.id === it.mine!.id);
        if (!room(it.theirs, list.filter((_, i) => i !== at))) {
          left.push(it.theirs.name); // (bigger than the one it would replace: mine stays)
          continue;
        }
        list[at] = { ...cover(it.theirs), id: it.mine.id };
        out.ids.set(it.theirs.id, it.mine.id);
        out.replaced++;
      } else if (list.length >= most || !room(it.theirs, list)) {
        left.push(it.theirs.name);
      } else {
        const t = add(cover(it.theirs), list);
        list.push(t);
        out.ids.set(it.theirs.id, t.id);
        out.added[what]++;
      }
    }
  }
  go("layouts", c.layouts, MAX_LAYOUTS, (l, list) => {
    const name = unlike(l.name, new Set(list.filter((x) => x.screen === l.screen).map((x) => x.name)));
    // Its own id where nothing here has it: what a window was showing is then still that one.
    return { ...l, name, id: list.some((x) => x.id === l.id) ? copyFor(l, l.screen).layout.id : l.id };
  }, coverLayout);
  go("themes", c.themes, MAX_THEMES, (t, list) => ({ ...t, name: unlike(t.name, new Set(list.map((x) => x.name))), id: list.some((x) => x.id === t.id) ? newThemeId() : t.id }), (t) => t);
  go("pages", c.pages, MAX_PAGES, (p, list) => ({ ...p, name: unlike(p.name, new Set(list.map((x) => x.name))), id: list.some((x) => x.id === p.id) ? newPageId("p") : p.id }), coverPage);
  // Its own id where nothing here has it, so a window that had chosen it still has.
  go(
    "languages",
    c.languages,
    MAX_LANGUAGES,
    (l, list) => ({ ...l, name: unlike(l.name, new Set(list.map((x) => x.name))), id: list.some((x) => x.id === l.id) ? newLanguageId() : l.id }),
    (l) => l,
    roomFor,
    out.leftWords,
  );
  return out;
}

/** The look settings in a backup, for this window: the layout and theme it was showing by the
 * ids they have here. Asking FleetYards for ship models or for pictures is something you say
 * yes to in each browser, so a file never does, and the language is each browser's own choice
 * too (decision 344.1), a language of the player's own that the backup brought included
 * (decision 345.5). */
export function lookFor(file: Prefs, now: Prefs, m: Merged): Prefs {
  const themeHere = m.ids.get(file.theme) ?? file.theme;
  return {
    ...file,
    theme: file.theme.startsWith("t-") && !m.themes.some((t) => t.id === themeHere) ? now.theme : themeHere,
    custom: m.ids.get(file.custom) ?? file.custom,
    shipModels: file.shipModels === "real" ? now.shipModels : file.shipModels,
    itemPictures: file.itemPictures === "on" ? now.itemPictures : file.itemPictures,
    lang: now.lang,
    langAsked: now.langAsked,
  };
}
