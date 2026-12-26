// A line about each part of Fleet, where a phone picks one (decision 358.1): what's there
// now, else what it's for.
import { t } from "./lang/lang.svelte";
import { opWhen, sortOps } from "./ops";
import type { MemberSummary, Op } from "./types";

type Line = { text: string; live: boolean };

/** "3 of 8 online". */
export function rosterLine(rows: MemberSummary[]): Line {
  return { text: t("fleetplaces.online", { on: rows.filter((r) => r.presence !== "offline").length, all: rows.length }), live: false };
}

/** The live op, yours if you're on one; else the next, yours first; else what Ops is for. */
export function opsLine(ops: Op[], now: number, yours?: Op): Line {
  const { upcoming } = sortOps(ops);
  const live = yours?.state === "live" ? yours : upcoming.find((o) => o.state === "live");
  if (live) return { text: t("fleetplaces.live", { title: live.title }), live: true };
  const next = yours?.state === "posted" ? yours : upcoming[0];
  return { text: next ? t("fleetplaces.next", { title: next.title, when: opWhen(next, now) }) : t("fleetplaces.ops"), live: false };
}
