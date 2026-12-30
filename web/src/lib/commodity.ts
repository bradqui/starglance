// What a commodity is, as every tool says it (spec decision 484.1): to a player raw ore, refined metal, and
// any other goods are one kind of thing. It has the Market's name and group, and ore, refined, and
// mined by hand are labels beside the group. So is harvested: what's picked up one by one and is no
// mineral.
import { maybe, t } from "./lang/lang.svelte";
import { categorySaid, groupId, MATERIALS } from "./sections";

/** The label's id: the records' kind for it, or `piece` for what's mined by hand. Any other
 * kind is goods with nothing more to say. */
const FORMS = ["ore", "refined", "piece"];
/** Our groups (`item.goods.<id>`) of what grows, or is a part of an animal; and of what's mined. */
const GROWS = ["natural", "food", "medical"];
const MINED = ["minerals", "metals"];
/** "Ore", "Refined", "Hand-mined", "Harvested", or "". What's had by the piece and is neither
 * mined nor grown, as a gift or a drug, has no label. */
export function formSaid(form: string | null | undefined, group?: string | null): string {
  if (form === "piece" && group) {
    const id = groupId(group);
    if (GROWS.includes(id)) return t("ledger.kind.harvested");
    if (!MINED.includes(id)) return "";
  }
  return form && FORMS.includes(form) ? (maybe(`ledger.kind.${form}`) ?? "") : "";
}

/** "Metals · Ore". Without a group, as with no price lists: "Commodity · Ore". */
export const commoditySaid = (group: string | null | undefined, form: string | null | undefined): string => [group ? categorySaid(MATERIALS, group) : t("ledger.kind.commodity"), formSaid(form, group)].filter(Boolean).join(" · ");

/** Where the Market has something: "Systems › Shields", "Commodities › Metals · Ore". */
export function shelfSaid(section: string, category: string | null | undefined, form?: string | null): string {
  if (section === MATERIALS) return `${section} › ${commoditySaid(category, form)}`;
  return category && category !== section ? `${section} › ${category}` : section;
}
