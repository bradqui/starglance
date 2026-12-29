// Who in a fleet gets your layouts and themes (decision 307.1): one answer per fleet, kept by
// the PC (agent/starglance/looks.py has the same four). Nothing is sent until it's answered.
import { t } from "../lang/lang.svelte";

export type LooksLevel = "off" | "me" | "fleet" | "save";

/** A level's name in the language on show (`lookedit.fleet.me.label`). */
export const levelLabel = (level: LooksLevel): string => t(`lookedit.fleet.${level}.label`);
/** What a level means for this fleet, in the language on show. */
export const levelHint = (level: LooksLevel, fleet: string): string => t(`lookedit.fleet.${level}.hint`, { fleet });

/** The levels, in order. Their words are `lookedit.fleet.<id>.label` and `.hint`. */
export const LOOKS_LEVELS: { id: LooksLevel }[] = [{ id: "off" }, { id: "me" }, { id: "fleet" }, { id: "save" }];
/** The levels as a choice, named in the language on show. */
export const levelChoices = (): { id: LooksLevel; label: string }[] => LOOKS_LEVELS.map((l) => ({ id: l.id, label: levelLabel(l.id) }));
