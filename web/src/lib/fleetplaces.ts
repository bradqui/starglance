// A line about each part of Fleet, where a phone picks one (decision 358.1): what's there
// now, else what it's for.
import { opWhen, sortOps } from "./ops";
import type { MemberSummary, Op } from "./types";

type Line = { text: string; live: boolean };

/** "3 of 8 online". */
export function rosterLine(rows: MemberSummary[]): Line {
  return { text: `${rows.filter((r) => r.presence !== "offline").length} of ${rows.length} online`, live: false };
}

/** The live op, yours if you're on one; else the next, yours first; else what Ops is for. */
export function opsLine(ops: Op[], now: number, yours?: Op): Line {
  const { upcoming } = sortOps(ops);
  const live = yours?.state === "live" ? yours : upcoming.find((o) => o.state === "live");
  if (live) return { text: `Live now: ${live.title}`, live: true };
  const next = yours?.state === "posted" ? yours : upcoming[0];
  return { text: next ? `${next.title}, ${opWhen(next, now)}` : "What's planned, and signing up", live: false };
}
