// Files on their way in and out of this page: saving one, reading what's on the PC for a
// backup, and putting one back (all of it, or none).
import { parseDeck, type ActionDeck } from "../actions/model";
import { appWindow } from "../appwin.svelte";
import { layoutStore } from "../custom/store.svelte";
import { themeStore } from "../look/store.svelte";
import type { Prefs } from "../prefs.svelte";
import { fromText, pack, toText, unpack, type Doc } from "./file";
import type { Made } from "./restore";

/** The Starglance this page comes from. */
export async function version(): Promise<string> {
  try {
    const r = await fetch("/api/mode", { cache: "no-store" });
    return String(((await r.json()) as { agent_version?: string }).agent_version ?? "");
  } catch {
    return ""; // (the demo)
  }
}

const base64 = (b: Uint8Array): string => {
  let s = "";
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
  return btoa(s);
};
const bytes = (s: string): Uint8Array<ArrayBuffer> => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

/** Save it where the player says: the app asks with Windows' own dialog, a browser downloads
 * it. What happened, in words; null when they changed their mind. */
export async function saveFile(d: Doc, name: string): Promise<string | null> {
  const data = await pack(toText(d));
  const api = appWindow.api;
  if (api?.save_file) {
    const r = await api.save_file(name, base64(data));
    if (r.error) throw new Error(r.error);
    return r.name ? `Saved as ${r.name}.` : null;
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([data], { type: "application/octet-stream" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 60_000);
  return `Saved as ${name}. It's wherever your browser puts its downloads.`;
}

// -- everything, for a backup

const DECK = "/api/actions/deck";
/** The player's Actions pages; null while they use the ready-made ones. */
async function deck(): Promise<ActionDeck | null> {
  const r = await fetch(DECK, { cache: "no-store" });
  if (!r.ok) throw new Error("Your Actions pages can't be read right now. Try again.");
  return parseDeck(((await r.json()) as { deck: unknown }).deck);
}
/** Undefined when it's kept, else why not. */
async function keepDeck(d: ActionDeck | null): Promise<string | undefined> {
  try {
    const r = await fetch(DECK, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ deck: d }) });
    return r.ok ? undefined : (((await r.json().catch(() => ({}))) as { error?: string }).error ?? `The agent turned them down (${r.status}).`);
  } catch {
    return "This page can't reach the agent.";
  }
}

/** What the player made, as it is on the PC now. */
export async function made(): Promise<Made> {
  await Promise.all([layoutStore.flush(), themeStore.flush()]);
  await Promise.all([layoutStore.load(), themeStore.load()]);
  const wrong = layoutStore.error ?? themeStore.error;
  if (wrong) throw new Error(wrong);
  return { layouts: layoutStore.all, themes: themeStore.all, pages: (await deck())?.pages ?? [] };
}

// -- putting it back

const BEFORE = "ft.before.v1";
/** There's something to undo now, or there isn't any longer (Settings -> Agent shows it). */
export const BEFORE_CHANGED = "sg:before";
/** What there was before the last time, for as long as the page is open, where the browser
 * has no room to keep it. */
let held: string | null = null;

async function put(next: Made): Promise<void> {
  const wrong =
    (await layoutStore.replace(next.layouts)) ??
    (await themeStore.replace(next.themes)) ??
    (await keepDeck(next.pages.length ? { v: 1, pages: next.pages } : null));
  if (wrong) throw new Error(wrong);
}

/** Put this in place of what's here, and keep a copy of that to go back to once. When any of
 * it is refused, everything is put back as it was. */
export async function replaceAll(next: Made, before: Made, prefs: Prefs, at: number): Promise<void> {
  const copy = base64(await pack(toText({ kind: "backup", version: "", made: at, ...before, look: prefs })));
  try {
    await put(next);
  } catch (e) {
    await put(before).catch(() => undefined);
    throw e;
  }
  held = copy;
  try {
    localStorage.removeItem(BEFORE); // an older one is never what Undo goes back to
    localStorage.setItem(BEFORE, copy);
  } catch {
    /* no room: until the page closes, then */
  }
  dispatchEvent(new Event(BEFORE_CHANGED));
}

const kept = (): string | null => {
  try {
    return localStorage.getItem(BEFORE) ?? held;
  } catch {
    return held;
  }
};

/** What there was before the last backup was put back, if that hasn't been undone. */
export async function before(): Promise<Doc | null> {
  const s = kept();
  if (!s) return null;
  try {
    return fromText(await unpack(bytes(s)));
  } catch {
    return null;
  }
}

/** Back to that, once. */
export async function undo(): Promise<Doc | null> {
  const d = await before();
  if (!d) return null;
  await put(d);
  held = null;
  try {
    localStorage.removeItem(BEFORE);
  } catch {
    /* it's gone with the page */
  }
  dispatchEvent(new Event(BEFORE_CHANGED));
  return d;
}
