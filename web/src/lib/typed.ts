// Numbers a player types (SCU, aUEC, a rate), read and written the way the language on show
// writes them. English, and a page nobody chose a language for, is read exactly as before:
// "." before the decimals, "," or a space between thousands, and "1,5" isn't a number (it
// could be 1.5 or 15). A language that writes 1,5 has "," before the decimals and "." or a
// space between thousands; there "12.5" is read too, as the game's own panels write it,
// because a "." that isn't followed by three digits can't be between thousands.
//
// One reader for every field, so what a field shows when it opens (`typedAmount`) is always
// something it reads back.

import { fixed, whole } from "./lang/lang.svelte";

/** What the language on show writes before a number's decimals: "." or ",". */
const point = (): string => fixed(0.5, 1).charAt(1);

const DOT = /^(\d+|\d{1,3}([, ]\d{3})+)(\.\d+)?$|^\.\d+$/;
const COMMA = /^(\d+|[1-9]\d{0,2}([.\s]\d{3})+)(,\d+)?$|^,\d+$/;
/** In a language of the comma: a number as the game writes it. */
const AS_THE_GAME = /^\d*\.\d+$/;

/** A typed amount: "4.4", "26,000", "26 000" (in French "4,4", "26 000", "26.000"). Null
 * for nothing typed, NaN when it isn't one. */
export function parseAmount(s: string): number | null {
  const typed = s.trim();
  if (!typed) return null;
  if (point() === ".") return DOT.test(typed) ? Number(typed.replace(/[, ]/g, "")) : NaN;
  if (COMMA.test(typed)) return Number(typed.replace(/[.\s]/g, "").replace(",", "."));
  return AS_THE_GAME.test(typed) ? Number(typed) : NaN;
}

/** A typed whole number of up to eight digits, with or without its thousands marked: "2151",
 * "1,853" (in French "1 853", "1.853"). Null for nothing typed, NaN when it isn't one. */
export function parseWhole(s: string): number | null {
  const typed = s.trim();
  if (!typed) return null;
  const digits = point() === "." ? typed.replace(/[,\s]/g, "") : /^[1-9]\d{0,2}([.\s]\d{3})+$/.test(typed) ? typed.replace(/[.\s]/g, "") : typed;
  if (!digits) return null;
  return /^\d{1,8}$/.test(digits) ? Number(digits) : NaN;
}

/** A number as it's typed in the language on show, for a field to start from: "4.4" ("4,4"). */
export function typedAmount(n: number): string {
  const s = String(n);
  const mark = point();
  return mark === "." ? s : s.replace(".", mark);
}

/** A whole number with its thousands marked, as an example of what to type: "26,000". */
export function typedExample(n: number): string {
  return point() === "." ? String(Math.round(n)).replace(/\B(?=(\d{3})+$)/g, ",") : whole(Math.round(n));
}
