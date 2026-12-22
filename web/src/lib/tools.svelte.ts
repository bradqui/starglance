// Tools (spaceport product/tools.md; spec decisions 271.1 and 271.2): your own records over
// hours and days, kept on the PC. The agent sends their state in the live feed (`tools`
// messages); changing them is the PC's (POST /api/tools/session), except that any paired
// device may start and end a session (decision 271.4: the same route on its own server).

import type { MiningState, MTotals } from "./mining";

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
  activities: { id: string; label: string }[];
  /** You're doing an activity and no session runs: the quiet Start (271.2). */
  offer: string | null;
  /** The game closed while a session ran: offer to end it. */
  end_offer: boolean;
  running: ToolSession | null;
  recent: ToolSession[];
  /** The Mining tool's ships, bags and what's in them (272.2). */
  mining?: MiningState;
}

/** The tools in the Tool pick list: the activities, then the standing tools. */
export type ToolId = "mining" | "finder" | "shopping";
export const TOOLS: { id: ToolId; name: string; sub: string; icon: string }[] = [
  {
    id: "mining",
    name: "Mining",
    sub: "Your mining runs",
    // A pickaxe: the handle and the head.
    icon: "M3 13.5 10 6.5 M6.5 3.5c3 -1 5.5 -0.5 7 2 M9 4.5l2.5 2.5",
  },
  {
    id: "finder",
    name: "Finder",
    sub: "Where items and ships are sold",
    icon: "M7 2.5a4.5 4.5 0 1 0 0 9a4.5 4.5 0 0 0 0 -9 M10.5 10.5l3 3",
  },
  {
    id: "shopping",
    name: "Shopping",
    sub: "Lists of what you want, and where to go",
    icon: "M2 3h2l1.6 7h6.6l1.3-5H4.6 M6.5 13h.01 M11.5 13h.01",
  },
];

const PICK_KEY = "sg.tool";
function savedTool(): ToolId {
  try {
    const v = localStorage.getItem(PICK_KEY);
    if (TOOLS.some((t) => t.id === v)) return v as ToolId;
  } catch {
    /* storage unavailable */
  }
  return TOOLS[0].id;
}
/** The tool picked last (a saved preference: no Auto, it never follows what you do). */
export const toolPick = $state<{ id: ToolId }>({ id: savedTool() });
export function pickTool(id: ToolId): void {
  toolPick.id = id;
  try {
    localStorage.setItem(PICK_KEY, id);
  } catch {
    /* storage unavailable: fine */
  }
}

export async function sessionCall(body: Record<string, unknown>): Promise<{ session: ToolSession | null; tools: ToolsState }> {
  const r = await fetch("/api/tools/session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error ?? `The agent said ${r.status}.`);
  return data;
}

/** Active time now: closed spans plus the open one. */
export function activeMs(s: ToolSession, now: number): number {
  return s.active_ms + (s.active_since != null ? Math.max(0, now - s.active_since) : 0);
}

/** 1h 31m; 4m; under a minute, 0m. */
export function duration(ms: number): string {
  const m = Math.floor(ms / 60000);
  const h = Math.floor(m / 60);
  return h ? `${h}h ${m % 60}m` : `${m}m`;
}

/** The distinct values of a session's spans, in order: "MISC Prospector, Anvil Liberator". */
export function spanNames(spans: ToolSpan[]): string {
  const seen: string[] = [];
  for (const s of spans) if (!seen.includes(s.value)) seen.push(s.value);
  return seen.join(", ");
}

/** "Sun 20 Dec, 18:02" (today: "18:02"). */
export function when(t: number, now = Date.now()): string {
  const d = new Date(t);
  const time = d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  if (new Date(now).toDateString() === d.toDateString()) return time;
  return `${d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" })}, ${time}`;
}
