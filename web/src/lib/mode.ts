// A ship's master mode, as pages show it. NAV and SCM come as `master_mode`; stealth
// (Star Citizen 5.0) comes apart, as `stealth`, because hubs and pages from before it know
// only NAV and SCM and would turn a snapshot with a third value away (decision 253.1).

import { t } from "./lang/lang.svelte";

export type Mode = "NAV" | "SCM" | "STEALTH";

type HasMode = { master_mode?: "NAV" | "SCM" | null; stealth?: boolean | null } | null | undefined;

export function modeOf(s: HasMode): Mode | null {
  return s?.master_mode ?? (s?.stealth ? "STEALTH" : null);
}

/** For a mode chip, which has room for three letters: its text and its colour class. */
export function modeChip(mode: Mode): { text: string; cls: string } {
  if (mode === "STEALTH") return { text: t("mode.stl"), cls: "scm" };
  return mode === "NAV" ? { text: t("mode.nav"), cls: "nav" } : { text: t("mode.scm"), cls: "scm" };
}

/** The chip for a ship's mode, or null when it has none. */
export function chipOf(s: HasMode): { text: string; cls: string } | null {
  const mode = modeOf(s);
  return mode ? modeChip(mode) : null;
}
