// Two things by one name (spec decision 440.1): the game has a few, such as a helmet it calls by its
// torso piece's name. Where another kind of thing shares its name, what a thing is stands beside it,
// as the game's files or the price lists sort it.
import { t } from "./lang/lang.svelte";

/** A category that's a piece of armor, and the word for one of them. */
const PIECES = { Helmets: "helmet", Torso: "torso", Arms: "arms", Legs: "legs", Backpacks: "backpack", Undersuits: "undersuit" } as const;

export const pieceSaid = (category: string): string => (Object.hasOwn(PIECES, category) ? t(`item.piece.${PIECES[category as keyof typeof PIECES]}`) : category);

/** Its name, with what it is where that's needed. */
export const nameSaid = (name: string, category: string | undefined, twin: boolean | undefined): string =>
  twin && category ? t("item.twin", { name, what: pieceSaid(category) }) : name;

/** Whether one of these has the name and is another kind of thing. */
export const hasTwin = (name: string, category: string, among: { what: string; category: string }[]): boolean => {
  const low = name.toLowerCase();
  return among.some((x) => x.category !== category && x.what.toLowerCase() === low);
};
