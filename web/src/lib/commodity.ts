// What a commodity is, as every tool says it (spec decision 484.1): to a player raw ore, refined metal, and
// any other goods are one kind of thing. It has the Market's name and group, and ore, refined, and
// mined by hand are labels beside the group.
import { maybe, t } from "./lang/lang.svelte";
import { categorySaid, MATERIALS } from "./sections";

/** The label's id: the records' kind for it, or `piece` for what's mined by hand. Any other
 * kind is goods with nothing more to say. */
const FORMS = ["ore", "refined", "piece"];
/** "Ore", "Refined", "Hand-mined", or "". */
export const formSaid = (form: string | null | undefined): string => (form && FORMS.includes(form) ? (maybe(`ledger.kind.${form}`) ?? "") : "");

/** "Metals · Ore". Without a group, as with no price lists: "Commodity · Ore". */
export const commoditySaid = (group: string | null | undefined, form: string | null | undefined): string => [group ? categorySaid(MATERIALS, group) : t("ledger.kind.commodity"), formSaid(form)].filter(Boolean).join(" · ");

/** Where the Market has something: "Systems › Shields", "Commodities › Metals · Ore". */
export function shelfSaid(section: string, category: string | null | undefined, form?: string | null): string {
  if (section === MATERIALS) return `${section} › ${commoditySaid(category, form)}`;
  return category && category !== section ? `${section} › ${category}` : section;
}
