// Who in a fleet gets your layouts and themes (decision 307.1): one answer per fleet, kept by
// the PC (agent/starglance/looks.py has the same four). Nothing is sent until it's answered.
export type LooksLevel = "off" | "me" | "fleet" | "save";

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
