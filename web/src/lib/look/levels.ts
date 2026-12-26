// Who in a fleet gets your layouts and themes (decision 307.1): one answer per fleet, kept by
// the PC (agent/starglance/looks.py has the same four). Nothing is sent until it's answered.
import { t } from "../lang/lang.svelte";

export type LooksLevel = "off" | "me" | "fleet" | "save";

/** A level's name in the language on show (`lookedit.fleet.me.label`). */
export const levelLabel = (level: LooksLevel): string => t(`lookedit.fleet.${level}.label`);
/** What a level means for this fleet, in the language on show. */
export const levelHint = (level: LooksLevel, fleet: string): string => t(`lookedit.fleet.${level}.hint`, { fleet });

/** The levels, with their names in English for the pages not moved to keys yet (as
 *  `looksHint` is; look.test.ts holds them to the keys): new code uses `levelLabel` and
 *  `levelHint`. */
export const LOOKS_LEVELS: { id: LooksLevel; label: string }[] = [
  { id: "off", label: "Off" },
  { id: "me", label: "Only me" },
  { id: "fleet", label: "Can see" },
  { id: "save", label: "Can save" },
];

export function looksHint(level: LooksLevel, fleet: string): string {
  return {
    off: `This PC doesn't send them to ${fleet}.`,
    me: `${fleet}'s page looks the way yours does when you open it, but nobody else in the fleet gets them.`,
    fleet: "Everyone in the fleet sees your card and your page the way you made them.",
    save: "Everyone in the fleet sees them, and can save a copy of your layouts and themes for themselves.",
  }[level];
}
