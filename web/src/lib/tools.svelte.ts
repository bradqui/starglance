// Tools (spaceport product/tools.md; spec decisions 271.1 and 271.2): your own records over
// hours and days, kept on the PC. The agent sends their state in the live feed (`tools`
// messages); changing them is the PC's (POST /api/tools/session), except that any paired
// device may start and end a session (decision 271.4: the same route on its own server).

import type { Snippet } from "svelte";
import { asCame, sayOf, Told, type Said } from "./actions/said";
import { ownWindow } from "./appwin.svelte";
import { didSay, didSayAll, type Sentence } from "./didsay";
import { listed, maybe, t, when as whenIn } from "./lang/lang.svelte";
import { beside, told } from "./told";
import type { AboardTold, MTotals } from "./mining";
import type { Prefs } from "./prefs.svelte";

export interface ToolSpan {
  value: string;
  start: number;
  end: number | null;
}

export interface ToolSession {
  id: string;
  activity: string;
  label: string;
  whose: string | null;
  started: number;
  ended: number | null;
  ended_how: "player" | "idle" | string | null;
  source: "live" | "entered" | string;
  /** Active time in closed spans; add now − active_since while one is open. */
  active_ms: number;
  active_since: number | null;
  ships: ToolSpan[];
  places: ToolSpan[];
  /** Time in the activity's mode (mining mode), in ms. */
  mode_ms?: number;
  /** What a mining session mined, from its records (272.1). */
  totals?: MTotals | null;
}

export interface ToolsState {
  /** The records were changed by a newer Starglance: shown, never written (271.1). */
  newer: boolean;
  /** Kept on this PC (false: a replay, kept in memory only). */
  kept: boolean;
  /** Whose records these are, when they aren't LIVE's: "PTU". */
  universe?: string | null;
  /** The records were damaged, so new ones were started: the damaged file's name. */
  set_aside?: string | null;
  activities: { id: string; label: string }[];
  /** You're doing an activity and no session runs: the quiet Start (271.2). */
  offer: string | null;
  /** The game closed while a session ran: offer to end it. */
  end_offer: boolean;
  /** Ships of yours the game's log says were destroyed, with something in one that could be it:
   * asked about (decision 380.3). Absent from an agent before it. */
  destroyed?: LostShip[];
  running: ToolSession | null;
  recent: ToolSession[];
  /** Ore names and quality bands, the same for every tool. */
  materials: Materials;
  /** The screenshots the game took for Starglance, still there, never the player's own (50A.1).
   * Absent from an agent before it. */
  captures?: Captures;
  /** Each tool's own part, by its id: it comes by itself, and only when it changed (318.1). */
  parts: Record<string, ToolPart>;
}

export interface Captures {
  count: number;
  bytes: number;
  auto_delete: boolean;
}

export interface LostShip {
  id: string;
  t: number;
  /** Its model, as the records call it. */
  what: string;
  /** How many of that model are yours: with more than one, the game can't say which. */
  of: number;
  /** Those with something in them, and what, in a few words. */
  ships: { id: string; name: string; aboard: string; aboard_told?: AboardTold }[];
}

export interface Materials {
  /** How qualities are grouped to show them, each from its lowest quality. */
  bands: { id: string; label: string; from: number }[];
  ores: string[];
  inert: string;
}

export interface ToolPart {
  id: string;
  /** What its page draws: its own shape (Mining's is `MiningState`). */
  state?: unknown;
  /** It can't be shown, in the agent's words: the other tools carry on. */
  error?: string;
  /** The same by its code, for a page in another language (decision 336.1). */
  error_code?: string;
  error_values?: Record<string, unknown>;
}

/** Why a tool's part can't be shown, as what to say: by its code where the page has the
 * words, else as the agent said it. Null when it can. The sentence names the tool (`{tool}`,
 * the agent's English name for it): the page says its own name for the tool, by its id. */
export function partSaid(part: ToolPart | null | undefined): Said | null {
  const said = beside(part, "error");
  if (!said || !part?.error_values || !("tool" in part.error_values)) return said;
  // (Its name is looked up when it's said, so it follows the language like the rest.)
  return () => (beside({ ...part, error_values: { ...part.error_values, tool: toolName(part.id) } }, "error") ?? said)();
}

/** What the Tools view gives every tool's page (318.1): one object, so a new tool gets what the
 * others do. */
export interface ToolHostInfo {
  now: number;
  /** Where you are, as one text that changes only when you get somewhere else. */
  where: string;
  /** Whether the agent is there: a page that asks it for things waits for this. */
  socket: "connecting" | "open" | "closed";
  materials: Materials;
  /** What this browser or window is set to. */
  prefs: Prefs;
  /** The page fills the screen: only its columns scroll (decision 293.4). */
  framed: boolean;
  /** This page may change the tool: the PC, or a device with Full control. */
  writes: boolean;
  /** The same of any tool: whether a way into it leads somewhere (Mining's Refine ›). */
  may: (tool: ToolId) => boolean;
  /** Another tool's own part, for a way into it (the Market's + Add): none while it can't be
   * shown. */
  part: (tool: ToolId) => unknown;
  /** The tool's sessions, for one that has them. */
  session: {
    running: boolean;
    /** In a line ("Mining · Aaron Halo · 2h 14m · Prospector"), or why there's none. */
    line: string;
    /** The game closed with one running: say it can be ended. */
    endOffer: boolean;
    /** Start or end it, where this page may (decision 271.4); absent: it can't. */
    start?: () => void;
    end?: () => void;
    busy: boolean;
    /** Why starting or ending one didn't work, as what to say. */
    error: Said | null;
    /** The ones kept, for the tool's settings. */
    history: Snippet;
  };
}

/** The tools in the Tool pick list: in the agent's order (toolregistry.py). A tool's name is a
 * place and only what's shown (`tool.<id>.name`, with what it's for in `tool.<id>.sub`:
 * `toolName` and `toolSub`); its id is what everything is kept under, and never changes. */
export type ToolId = "mining" | "refinery" | "finder" | "shopping" | "spacedock" | "cargo";
export const TOOLS: { id: ToolId; icon: string }[] = [
  {
    id: "mining",
    // A pickaxe: the handle and a two-pointed head.
    icon: "M2.5 14 11 5.5 M5.5 2.5Q12.5 4 14 11Q11.8 7.2 10.55 5.95Q9.3 4.7 5.5 2.5z",
  },
  {
    id: "refinery",
    // A works: its floor, its roof and its door.
    icon: "M2.5 13.5h11 M4 13.5V7.5l4-3.5 4 3.5v6 M6.5 13.5v-3h3v3",
  },
  {
    id: "finder",
    // A market stall: its awning, its posts and its counter.
    icon: "M3.5 2.5h9l1.5 4H2z M2 6.5a2 2 0 0 0 4 0a2 2 0 0 0 4 0a2 2 0 0 0 4 0 M3.5 8.5v5 M12.5 8.5v5 M3.5 11h9",
  },
  {
    id: "shopping",
    // A clipboard: its board, its clip and its lines.
    icon: "M5.5 3.5h-2v10.5h9V3.5h-2 M5.5 2h5v3h-5z M6 8h4 M6 11h4",
  },
  {
    id: "spacedock",
    // A ship seen from above, between a dock's two arms.
    icon: "M8 2.5 10.2 8.5 8 11.5 5.8 8.5z M2.5 3v10.5H5 M13.5 3v10.5H11 M5.8 8.5H2.5 M10.2 8.5h3.3",
  },
  {
    id: "cargo",
    // An open book: its two pages and the fold between them.
    icon: "M8 4.6Q5.4 2.9 1.8 3.2v9Q5.4 11.9 8 13.6Q10.6 11.9 14.2 12.2v-9Q10.6 2.9 8 4.6z M8 4.6v9",
  },
];

/** What else uses an entry than the tool that shows it: other tools' details on it, and what
 * counts on it (`Ledger.others` in the agent). */
export interface Also {
  tools: string[];
  claims: string[];
}
/** Whose each kind of claim is. */
const CLAIMS: Record<string, string> = { need: "shopping" };

/** "Requisitions uses it too.", "" when nothing else does: beside "Do you still have it?". */
export function alsoSaid(also: Also | undefined): string {
  if (!also || !(also.tools.length || also.claims.length)) return "";
  const ids = [...also.tools, ...also.claims.map((c) => CLAIMS[c] ?? "")];
  const names = [...new Set(ids.map((id) => maybe(`tool.${id}.name`) ?? t("tools.also.other")))];
  return t("tools.also.said", { n: names.length, names: listed(names) });
}

/** What a tool is called, in the language on show. */
export const toolName = (id: string): string => maybe(`tool.${id}.name`) ?? t("view.tools.name");
/** What a tool is for, in a line. */
export const toolSub = (id: ToolId): string => t(`tool.${id}.sub`);

const MAIN_KEY = "sg.tool";
/** The Tools window's own pick (decision 382.2), so the two windows can be on different tools. */
const WINDOW_KEY = "sg.tool.window";
const PICK_KEY = ownWindow === "tools" ? WINDOW_KEY : MAIN_KEY;
function savedTool(): ToolId {
  try {
    const v = localStorage.getItem(PICK_KEY) ?? localStorage.getItem(MAIN_KEY);
    if (TOOLS.some((x) => x.id === v)) return v as ToolId;
  } catch {
    /* storage unavailable */
  }
  return TOOLS[0].id;
}
/** The tool picked last (a saved preference: no Auto, it never follows what you do). */
export const toolPick = $state<{ id: ToolId }>({ id: savedTool() });
/** What's typed on the tool's page and not saved, in a word or two ("Update contents"): its page
 * says so, and picking another tool asks first (318.1). */
export const unsaved = $state<{ what: string | null; next: ToolId | null; leave: (() => void) | null }>({
  what: null,
  next: null,
  leave: null,
});
/** Leave the tools for another view; with something unsaved, ask first (382.2). */
export function leaveTools(go: () => void): void {
  if (unsaved.what) unsaved.leave = go;
  else go();
}
/** The answer was to go. */
export function leaveAnyway(): void {
  const { next, leave } = unsaved;
  unsaved.what = unsaved.next = unsaved.leave = null;
  if (leave) leave();
  else if (next) pickTool(next, true);
}
/** Pick a tool; with something unsaved, ask first. `sure`: asked, and the answer was to go. */
export function pickTool(id: ToolId, sure = false): void {
  if (unsaved.what && !sure && id !== toolPick.id) {
    unsaved.next = id;
    return;
  }
  unsaved.what = unsaved.next = null;
  toolPick.id = id;
  try {
    localStorage.setItem(PICK_KEY, id);
  } catch {
    /* storage unavailable: fine */
  }
}

/** The Tools window opens on the tool shown here, or goes to it if it's open. */
export function showInWindow(): void {
  try {
    localStorage.setItem(WINDOW_KEY, toolPick.id);
  } catch {
    /* storage unavailable: it opens on its own pick */
  }
}
/** In the Tools window: go where the main window sends it, asking first as any pick does. */
export function followPick(): () => void {
  if (ownWindow !== "tools") return () => {};
  const on = (e: StorageEvent) => {
    const to = TOOLS.find((x) => e.key === WINDOW_KEY && x.id === e.newValue);
    if (to) pickTool(to.id);
  };
  addEventListener("storage", on);
  return () => removeEventListener("storage", on);
}

/** A line about a tool where one is picked: the session it has running, else what it's for. */
export function toolLine(tool: { id: string; sub: string }, running: ToolSession | null, now: number): { text: string; live: boolean } {
  if (running?.activity !== tool.id) return { text: tool.sub, live: false };
  return { text: t("tools.line.running", { time: duration(activeMs(running, now)) }), live: true };
}

/** Why your tool records can't be opened, in the agent's words. */
export interface ToolsProblem {
  problem: string;
  /** The same by its code (decision 336.1). */
  problem_code?: string;
  problem_values?: Record<string, unknown>;
  /** They're another build's: new ones can be started beside them, on the PC (317.1). */
  can_start_new?: boolean;
}

/** Why they can't, as what to say: by its code where the page has the words. */
export const problemSaid = (p: ToolsProblem): Said => beside(p, "problem") ?? asCame(p.problem);

/** Start new records, keeping the file that can't be used beside them. */
export async function startNewRecords(): Promise<void> {
  await post("records", { action: "new" });
}

async function post(path: string, body: Record<string, unknown>): Promise<Record<string, unknown>> {
  const r = await fetch(`/api/tools/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  // What the agent said went wrong, by its code where the page has the words (decision 341.1).
  if (!r.ok) {
    const status = String(r.status);
    throw new Told(told(data, () => t("kit.said.agent", { status })));
  }
  return data;
}

/** Ask something of the screenshots the game took for Starglance (50A.1): what it did, by the line. */
export const shotsCall = (body: { action: "delete" } | { action: "auto"; on: boolean }) => post("shots", body) as Promise<{ lines: string[]; lines_told?: Sentence[][] }>;

/** Ask a tool to do something (its `do_<action>`): its answer, or an error that knows what to
 * say (`Told`: `sayOf` gives it). */
export async function toolCall<T = unknown>(tool: ToolId, body: Record<string, unknown>): Promise<T> {
  return (await post(tool, body)).result as T;
}

/** What a tool's last change did, with the number to undo it by, or why it couldn't be made.
 * Kept as what to say (`Said`), so the line follows the language while it's on the page. */
export interface ChangeSaid {
  say: Said;
  undo: number | null;
  error: boolean;
}

/** A change's answer, as the agent gives one: the English line, and beside it its sentences
 * as codes (`said_told`, decision 336.1; an older agent sends none). */
export interface Changed {
  said: string;
  said_told?: Sentence[];
  undo: number | null;
}
/** The last change that can still be undone, in a tool's state. */
export interface UndoState {
  rev: number;
  said: string;
  said_told?: Sentence[];
}

/** What a change did, for the result line. */
export const changeSaid = (out: Changed): ChangeSaid => ({ say: didSay(out.said_told, out.said), undo: out.undo, error: false });
/** The same for a tool that writes its lines on its own page (`ToolResult`), where something of its was
 * answered on another's: that page has the Undo. */
export const linesSaid = (out: ToolResult): ChangeSaid => ({ say: () => didSayAll(out.lines, out.lines_told)
    .map((line) => line())
    .join(" "), undo: null, error: false });
/** Why one couldn't be made. */
export const changeFailed = (e: unknown): ChangeSaid => ({ say: sayOf(e), undo: null, error: true });
/** What Undo would take back, for its button's title. */
export const undoSaid = (undo: UndoState): string => didSay(undo.said_told, undo.said)();

/** What a tool's last change wrote: its lines, and beside them each line's sentences as codes
 * (`lines_told`; an older agent sends none). */
export interface ToolResult {
  t: number;
  lines: string[];
  lines_told?: Sentence[][];
}

export async function sessionCall(body: Record<string, unknown>): Promise<ToolSession | null> {
  return (await post("session", body)).session as ToolSession | null;
}

/** Active time now: closed spans plus the open one. */
export function activeMs(s: ToolSession, now: number): number {
  return s.active_ms + (s.active_since != null ? Math.max(0, now - s.active_since) : 0);
}

/** 1h 31m; 4m; under a minute, 0m. */
export function duration(ms: number): string {
  const m = Math.floor(ms / 60000);
  const h = Math.floor(m / 60);
  // (As text: a long session's minutes are written as they always were, with no thousands.)
  return h ? t("tools.duration.hours", { h: String(h), m: String(m % 60) }) : t("tools.duration.minutes", { m: String(m) });
}

/** The distinct values of a session's spans, in order: "MISC Prospector, Anvil Liberator". */
export function spanNames(spans: ToolSpan[]): string {
  const seen: string[] = [];
  for (const s of spans) if (!seen.includes(s.value)) seen.push(s.value);
  return seen.join(", ");
}

/** "Sun 20 Dec, 18:02" (today: "18:02"). */
export function when(at: number, now = Date.now()): string {
  const d = new Date(at);
  const time = whenIn(d, { hour: "2-digit", minute: "2-digit" });
  if (new Date(now).toDateString() === d.toDateString()) return time;
  return t("tools.when.day", { date: whenIn(d, { weekday: "short", day: "numeric", month: "short" }), time });
}
