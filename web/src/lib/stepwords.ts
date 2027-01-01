// A list's steps in words (decisions 530.1 and 533.1), the same in How and in the cockpit's panel.
// The words are looked up when these are called, so call them while drawing.

import { price, trust, type Offer } from "./finder.svelte";
import { parts, t, type Key } from "./lang/lang.svelte";
import { lootPlaceSaid } from "./loot";
import { andList } from "./mining";
import { who } from "./recipes";
import { boxesFor, forName, heldAt, isGoods, lineCost, much, oreComing, progress, type Held, type Line, type Material, type Stop, type Where } from "./shopping.svelte";
import type { Step } from "./steps";

/** A step's title; the verb is in <v>, where it isn't all of it. */
export const TITLES: Record<Step["way"], Key> = { buy: "req.step.buy", rent: "req.step.rent", own: "req.step.own", print: "req.step.print", loot: "req.loot.title", mine: "req.mine.title", craft: "req.craft.title" };
/** Some have more in them than the verb. */
export const tagged = (s: Step): boolean => !!s.stop || s.way === "own";
export const inTitle = (s: Step) => ({ place: s.stop?.place ?? "" });
/** The same as one text. */
export const plainTitle = (s: Step): string => (tagged(s) ? parts(TITLES[s.way], inTitle(s)).map((p) => p.text).join("") : t(TITLES[s.way]));
/** In a row of all of them: a stop by its place, the others by what they are. */
export const shortTitle = (s: Step): string => s.stop?.place ?? t(s.way === "own" ? "req.use.count" : s.way === "print" ? "ledger.blueprints.title" : TITLES[s.way]);

const RING_IDS = ["here", "planet", "system", "elsewhere"];
/** Whereabouts a stop is: its planet and system, and how near. */
function stopWhere(stop: Stop): string {
  const names = [stop.planet !== stop.place ? stop.planet : "", stop.system].filter(Boolean).join(", ");
  const ring = stop.ring == null ? "unknown" : RING_IDS[stop.ring];
  const where = names ? t("req.stop.where", { ring, names }) : stop.ring == null ? "" : t("req.stop.ring", { ring });
  return stop.away && where ? t("req.step.away", { where, gm: price(stop.away) }) : where;
}
/** What a step says beside its title. */
export function aside(s: Step, priced: boolean): string {
  if (s.stop) return stopWhere(s.stop);
  if (s.way === "own") return t("req.yours.note");
  if (s.way === "mine") return priced ? t("req.mine.note.priced") : t("req.mine.note.plain");
  if (s.way !== "craft") return "";
  if (!s.waits) return t("req.craft.ready");
  return s.after.length ? t("req.step.after", { n: s.after.length, steps: andList(s.after.map(String)) }) : "";
}
/** The same where there's little room: how far, or that you're there. */
export function near(s: Step): string {
  if (!s.stop) return s.way === "craft" ? aside(s, true) : "";
  if (s.stop.ring === 0) return t("req.stop.ring", { ring: "here" });
  return s.stop.away ? t("quantum.distance.gm", { n: price(s.stop.away) }) : s.stop.ring === 3 ? s.stop.system : "";
}

const GIVERS = 2;
/** Who gives a blueprint, the first few. */
export function givers(l: Line, known: Where | null): string {
  const how = known?.gives?.[l.id];
  if (!how) return "";
  const by = how.from.slice(0, GIVERS).map(who).join(" · ");
  if (by) return how.from.length > GIVERS ? t("req.print.givers", { who: by, n: String(how.from.length - GIVERS) }) : by;
  return how.event ? t("market.recipe.event") : t("market.recipe.nowhere");
}
/** Something of yours that would do: how much, how good and where. */
export const yoursSaid = (l: Line, h: Held): string =>
  t("req.yours.row", { amount: much(h.n, l.unit), has_quality: h.quality != null ? "yes" : "no", quality: String(h.quality), has_where: h.place || h.inside ? "yes" : "no", where: heldAt(h) });
/** Of yours on its way to a material, each in a line of its own while they're few. */
const FEW = 2;
export const eachComing = (m: Material) => (m.coming.length <= FEW ? m.coming : []);
export const forWhat = (m: Material): string => (!m.for.length ? "" : t("req.mine.for", { things: m.for.map(forName).join(", "), coming: m.coming.length > FEW ? "yes" : "no", ore: much(oreComing(m), "SCU") }));
/** What a row in a shop's step is for: a craft's material, with goods by its name on the list too. */
export const alsoFor = (l: Line, lines: Line[]): string => (l.unit === "SCU" && !isGoods(l) && lines.some((x) => isGoods(x) && x.what === l.what) ? forWhat(l as Material) : "");
/** How far along a material is, with the quality it needs. */
export const sofar = (m: Material): string => (m.quality ? t("req.mine.quality", { amount: progress(m), quality: String(m.quality) }) : progress(m));
/** "Boxes to buy: 1 × 4 SCU". */
export function boxesSaid(l: Line): string {
  const boxes = l.unit === "SCU" ? boxesFor(l.offer?.buys ?? 0, l.offer?.boxes) : "";
  return boxes ? t("req.boxes.buy", { boxes }) : "";
}
export const aged = (o: Offer, patch: string | null | undefined, now: number): string => trust(o, patch, now);
/** What a line costs at its stop: "49,600", or "9,200 a day". */
export const costSaid = (l: Line): string => (l.offer?.way === "rent" ? t("req.rent.a_day", { price: price(l.offer.price * l.left) }) : price(lineCost(l)));

/** A step's rows, each with where that is: the shop, or where it's looted or mined. */
export function rowsOf(s: Step): { l: Line; at: string }[] {
  if (s.stop) return s.stop.shops.flatMap((at) => at.lines.map((l) => ({ l, at: at.name !== s.stop!.place ? at.name : "" })));
  if (s.places) return s.places.flatMap(([at, ls]) => ls.map((l) => ({ l, at: s.way === "loot" ? (at ? lootPlaceSaid(at) : t("req.loot.anywhere")) : at })));
  return s.lines.map((l) => ({ l, at: "" }));
}
