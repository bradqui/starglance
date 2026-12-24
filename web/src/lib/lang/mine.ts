// The player's own languages, read by this page's rules (decision 345.1): the English file
// the page was built with, and the keys the build says no player's file may word. The
// reading itself is lib/lang/own.ts.
import en from "../../lang/en.json";
import { LOCKED } from "./locked";
import { changeable, fromSupplied, parseLanguages, readLanguage, type OwnLanguage, type Report, type Rules } from "./own";

/** Null on a page built without the list of locked keys: it takes no language of a
 *  player's own, since it couldn't tell which strings to leave alone. */
const RULES: Rules | null = LOCKED && { english: en, locked: LOCKED };

/** Can this page take a language of the player's own at all? */
export const takesOwn = RULES !== null;

/** One from a file (`own` false: somebody else's) or from the PC's own copy. */
export const readMine = (raw: unknown, own = true): { language: OwnLanguage; report: Report } | null => (RULES ? readLanguage(raw, RULES, own) : null);

/** The PC's own, each read. */
export const parseMine = (raw: unknown): OwnLanguage[] => (RULES ? parseLanguages(raw, RULES) : []);

/** How many strings a language of the player's own can change. */
export const ownTotal = (): number => (RULES ? changeable(RULES) : 0);

/** A supplied language's words, as a language of your own to change and open again. */
export const suppliedAsOwn = (tag: string, name: string, tables: readonly Readonly<Record<string, string>>[]): OwnLanguage | null => (RULES ? fromSupplied(tag, name, tables, RULES) : null);
