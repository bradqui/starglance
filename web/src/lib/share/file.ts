// Files people share or keep (issues 249, 252 and 324): one layout, one theme, one language
// of their own, or a backup of everything they made. One format for all of them,
// `.starglance`: a compressed JSON document that is a list of properties and never code.
//
// A file comes from anyone, so nothing in it is used as it came. Its size, depth and kind are
// checked before it's parsed, and then every value is rebuilt by the readers the PC's own
// copies go through (custom/model.ts, look/model.ts, actions/model.ts, prefs.svelte.ts,
// lang/own.ts).
import { MAX_LAYOUTS, cleanText, parseLayout, parseLayouts, type CustomLayout } from "../custom/model";
import { english, parseDeck, type DeckPage } from "../actions/model";
import { Told } from "../actions/said";
import { t, type Key } from "../lang/lang.svelte";
import { parseMine, readMine } from "../lang/mine";
import { bare, MAX_LANGUAGES, type OwnLanguage, type Report } from "../lang/own";
import { MAX_THEMES, parseTheme, parseThemes, type CustomTheme } from "../look/model";
import { parsePrefs, type Prefs } from "../prefs.svelte";

export const EXT = ".starglance";
/** Raised only when an older version couldn't make sense of the file at all: what it merely
 * doesn't know is left out (a shared file) or kept (a backup) without that. */
export const FORMAT = 1;
export type FileKind = "layout" | "theme" | "language" | "backup";

/** As it's stored, and unpacked. What the agent keeps in all fits (kept.py, actions.py). */
export const MAX_PACKED = 2_000_000;
export const MAX_TEXT = 4_000_000;
/** The deepest a real one goes is about 8. */
export const MAX_DEPTH = 24;
export const MAX_PAGES = 40;
/** Of a shared file's picture, as text. */
export const MAX_PICTURE = 400_000;

/** Why a file can't be opened, in words for whoever opened it (`say`, where it's shown). */
export class FileError extends Told {
  constructor(key: Key) {
    super(() => t(key));
  }
}
const NOT_OURS: Key = "share.file.not_ours";
const TOO_BIG: Key = "share.file.too_big";

export interface Doc {
  kind: FileKind;
  /** The Starglance that made it. */
  version: string;
  /** Only when they typed one. */
  by?: string;
  /** A backup's: when it was made. */
  made?: number;
  layouts: CustomLayout[];
  themes: CustomTheme[];
  pages: DeckPage[];
  /** The player's own languages (decision 345.1): one in a `language` file, all in a backup. */
  languages: OwnLanguage[];
  look: Prefs | null;
  /** A shared file's: what it looks like, a JPEG as a `data:` address, for bots that post
   * files. Only ever written. Starglance draws its own from what's in the file, so one that
   * shows something else fools nobody here (decision 304.4). */
  picture?: string;
}
export interface Opened extends Doc {
  /** Things in it this version couldn't use. */
  dropped: number;
  /** A `language` file's: what reading its strings found (taken, left out, turned down). */
  words?: Report;
  /** A backup from before languages were kept: it says nothing about them. */
  older?: true;
}

const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);

// -- writing one

/** The document as it goes in a file. A shared one holds only what this version knows about
 * it, and nothing about who made it or their PC. */
export function toText(d: Doc): string {
  const shared = d.kind !== "backup";
  // A language goes by itself: its words, what it's for and what it starts from. A string
  // to a line, because this file is for changing in any text editor.
  if (d.kind === "language")
    return JSON.stringify({ starglance: d.kind, format: FORMAT, version: d.version, ...(d.by ? { by: cleanText(d.by) } : {}), languages: d.languages.slice(0, 1).map(bare) }, null, 2);
  return JSON.stringify({
    starglance: d.kind,
    format: FORMAT,
    version: d.version,
    ...(d.by ? { by: cleanText(d.by) } : {}),
    ...(!shared && d.made ? { made: d.made } : {}),
    ...(d.layouts.length ? { layouts: shared ? d.layouts.map(bareLayout) : d.layouts } : {}),
    ...(d.themes.length ? { themes: shared ? d.themes.map((t, i) => ({ ...parseTheme(t, false)!, id: `t-${i + 1}` })) : d.themes } : {}),
    ...(!shared && d.pages.length ? { pages: d.pages } : {}),
    // (Always in a backup, even none: one without the list is from before they were kept.)
    ...(!shared ? { languages: d.languages } : {}),
    ...(!shared && d.look ? { look: d.look } : {}),
    ...(shared && d.picture && d.picture.length <= MAX_PICTURE ? { picture: d.picture } : {}),
  });
}

/** Ids are made from the time, so a shared layout gets plain ones. */
function bareLayout(l: CustomLayout, i: number): CustomLayout {
  const { hidden: _, ...clean } = parseLayout(l, false)!;
  const ids = new Map(clean.parts.map((p, n) => [p.id, `p${n + 1}`]));
  return { ...clean, id: `l${i + 1}`, parts: clean.parts.map((p) => ({ ...p, id: ids.get(p.id)!, ...(p.in ? { in: ids.get(p.in)! } : {}) })) };
}

const through = (data: Uint8Array<ArrayBuffer>, by: GenericTransformStream): ReadableStream<Uint8Array> => new Blob([data]).stream().pipeThrough(by as ReadableWritablePair<Uint8Array, Uint8Array<ArrayBuffer>>);

/** Compressed; plain text in a browser that can't (the reader takes both). */
export async function pack(text: string): Promise<Uint8Array<ArrayBuffer>> {
  const plain = new TextEncoder().encode(text);
  if (typeof CompressionStream === "undefined") return plain;
  return new Uint8Array(await new Response(through(plain, new CompressionStream("gzip"))).arrayBuffer());
}

/** A document as its file's bytes: compressed, except a language, which is saved as the
 * text it is so that it can be changed in any editor (the reader takes both). */
export async function fileOf(d: Doc): Promise<Uint8Array<ArrayBuffer>> {
  return d.kind === "language" ? new TextEncoder().encode(toText(d)) : pack(toText(d));
}

/** Without what a file's name can't have. */
const safeName = (name: string): string => name.replace(/[<>:"/\\|?*]/g, " ").replace(/\s+/g, " ").replace(/^[. ]+|[. ]+$/g, "");

/** What to call it: its name without what a file's name can't have. The words around it are
 * in the language the page is in when the file is saved. (`both`: a layout with its theme.) */
export function fileName(name: string, kind: FileKind | "both", now = new Date()): string {
  if (kind === "language") return `${safeName(t("share.file.name.language", { name: safeName(cleanText(name)) || "Starglance" }))}${EXT}`;
  if (kind === "backup") {
    const two = (n: number) => String(n).padStart(2, "0");
    const date = `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
    return `${safeName(t("share.file.name.backup", { date }))}${EXT}`;
  }
  const safe = safeName(cleanText(name)) || "Starglance";
  const named = kind === "layout" ? t("share.file.name.layout", { name: safe }) : kind === "theme" ? t("share.file.name.theme", { name: safe }) : t("share.file.name.both", { name: safe });
  return `${safeName(named)}${EXT}`; // (again: a language's own words may have a colon in them)
}

// -- reading one

/** The text in a file, unpacked no further than the limit whatever it claims to hold. */
export async function unpack(data: Uint8Array<ArrayBuffer>): Promise<string> {
  if (data.length > MAX_PACKED) throw new FileError(TOO_BIG);
  let bytes = data;
  if (data[0] === 0x1f && data[1] === 0x8b) {
    if (typeof DecompressionStream === "undefined") throw new FileError("share.file.old_browser");
    const parts: Uint8Array[] = [];
    let got = 0;
    const reader = through(data, new DecompressionStream("gzip")).getReader();
    try {
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        got += value.length;
        if (got > MAX_TEXT) throw new FileError(TOO_BIG);
        parts.push(value);
      }
    } catch (e) {
      void reader.cancel().catch(() => undefined);
      throw e instanceof FileError ? e : new FileError(NOT_OURS);
    }
    bytes = new Uint8Array(got);
    let at = 0;
    for (const p of parts) {
      bytes.set(p, at);
      at += p.length;
    }
  }
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    throw new FileError(NOT_OURS);
  }
}

/** No deeper than anything of ours goes: read off the text, before anything is built. */
export function shallow(text: string): boolean {
  let depth = 0;
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text.charCodeAt(i);
    if (quoted) {
      if (c === 92) i++; // \ and what it escapes
      else if (c === 34) quoted = false;
    } else if (c === 34) quoted = true;
    else if (c === 123 || c === 91) {
      if (++depth > MAX_DEPTH) return false;
    } else if (c === 125 || c === 93) depth--;
  }
  return true;
}

const list = (v: unknown, most: number): unknown[] => (Array.isArray(v) ? v.slice(0, most) : []);
const count = (v: unknown): number => (Array.isArray(v) ? v.length : 0);

/** Actions pages, checked as the PC's own are, and their words as plain as a layout's. */
export function pagesOf(raw: unknown): DeckPage[] {
  const pages = parseDeck({ pages: list(raw, MAX_PAGES) })?.pages ?? [];
  return pages.map((p) => ({
    ...p,
    name: cleanText(p.name) || english("actions.page.unnamed"),
    items: p.items.map(({ label, ...i }) => {
      const words = cleanText(label);
      return words ? { ...i, label: words } : i;
    }),
  }));
}

/** What's in a file's text, every value rebuilt. */
export function fromText(text: string): Opened {
  if (!shallow(text)) throw new FileError(NOT_OURS);
  let raw: unknown;
  try {
    raw = JSON.parse(text);
  } catch {
    throw new FileError(NOT_OURS);
  }
  if (!record(raw)) throw new FileError(NOT_OURS);
  const kind = (["layout", "theme", "language", "backup"] as const).find((k) => k === raw.starglance);
  if (!kind || typeof raw.format !== "number") throw new FileError(NOT_OURS);
  if (raw.format > FORMAT) throw new FileError("share.file.newer");
  const out: Opened = {
    kind,
    version: typeof raw.version === "string" && /^[\w.+-]{1,40}$/.test(raw.version) ? raw.version : "",
    layouts: [],
    themes: [],
    pages: [],
    languages: [],
    look: null,
    dropped: 0,
  };
  const by = cleanText(raw.by);
  if (by) out.by = by;
  if (kind === "backup") {
    if (typeof raw.made === "number" && raw.made > 0 && raw.made < 8.64e15) out.made = raw.made;
    out.layouts = parseLayouts(raw.layouts);
    out.themes = parseThemes(raw.themes);
    out.pages = pagesOf(raw.pages);
    out.languages = parseMine(raw.languages);
    if (!Array.isArray(raw.languages)) out.older = true;
    out.look = record(raw.look) ? parsePrefs(raw.look) : null;
    out.dropped = count(raw.layouts) + count(raw.themes) + count(raw.pages) + count(raw.languages) - out.layouts.length - out.themes.length - out.pages.length - out.languages.length;
  } else if (kind === "language") {
    // Somebody's words: every string read, the locked ones never taken (lang/own.ts).
    const [g] = list(raw.languages, 1);
    const read = g === undefined ? null : readMine(g, false);
    if (!read) throw new FileError(NOT_OURS);
    if (read.report.over) throw new FileError(TOO_BIG);
    out.languages = [read.language];
    out.words = read.report;
    out.dropped = read.report.dropped;
  } else {
    // Someone else's: only what this version knows. (`own` keeps a newer version's extras,
    // which are for the PC they came from.)
    const [l] = kind === "layout" ? list(raw.layouts, 1) : [];
    const layout = l === undefined ? null : parseLayout(l, false);
    if (layout) {
      out.layouts = [layout];
      out.dropped = count((l as { parts?: unknown }).parts) - layout.parts.length;
    }
    const [t] = list(raw.themes, 1);
    const theme = t === undefined ? null : parseTheme(t, false);
    if (theme) out.themes = [theme];
  }
  if (!(out.layouts.length || out.themes.length || out.pages.length || out.languages.length || out.look)) throw new FileError(kind === "backup" ? "share.file.empty_backup" : NOT_OURS);
  if (kind === "layout" && !out.layouts.length) throw new FileError(NOT_OURS);
  return out;
}

export async function openFile(f: Blob): Promise<Opened> {
  if (f.size > MAX_PACKED) throw new FileError(TOO_BIG);
  let data: ArrayBuffer;
  try {
    data = await f.arrayBuffer();
  } catch {
    throw new FileError("share.file.unreadable");
  }
  return fromText(await unpack(new Uint8Array(data)));
}

export { MAX_LANGUAGES, MAX_LAYOUTS, MAX_THEMES };
