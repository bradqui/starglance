// Doing what was decided about the page's language (decisions 344.1 to 344.4, and 345.4 for
// a language of the player's own): choosing one in Settings or by the question's Yes,
// remembering Not now, and telling the Windows app, whose own menus follow. The deciding is
// in choice.ts.
import type { Prefs } from "../prefs.svelte";
import { baseIn, MINE, mineId, OWN_KEY, ownRecord } from "./choice";
import { baseOf, lang, showDefault, showLanguage, showOwn, type OwnWords } from "./lang.svelte";
import { language } from "./languages";

/** Where the page is (main.ts sets these). */
export const home = {
  /** The agent's own page on this PC. Only it says anything to the agent: a hub's page and
   *  a paired device have their own language and no say over the PC's menus, and the demos
   *  have no agent at all. */
  onPc: (): boolean => false,
  /** A page of the agent's, on the PC or on a paired device: it can read the player's own
   *  languages (decision 345.2). A hub's page and the demos have none to offer. */
  cockpit: (): boolean => false,
};

/** The Windows app's tray menu and boxes take this language (`POST /api/agent/language`,
 *  127.0.0.1 only). Quietly: with no app listening, the page is still in the language. */
function tellApp(tag: string): void {
  if (!home.onPc()) return;
  void fetch("/api/agent/language", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ language: tag }) }).catch(() => {});
}

/** This browser remembers which supplied language its own one starts from, for a page that
 *  starts with no agent to ask (choice.ts, `OWN_KEY`). */
function remember(own: OwnWords | null): void {
  try {
    if (own) localStorage.setItem(OWN_KEY, ownRecord(own.id, baseOf(own)));
    else localStorage.removeItem(OWN_KEY);
  } catch {
    /* storage unavailable: such a page starts in English, then */
  }
}

/** The supplied language this browser remembers the player's own one starting from. */
function remembered(id: string): string {
  try {
    return baseIn(localStorage.getItem(OWN_KEY), id);
  } catch {
    return "";
  }
}

/** The player's own languages, where this page can have them. (Asked for only when one is
 *  wanted: they're not part of a hub's page or of a page in a supplied language.) */
const mineOnPc = async () => (home.cockpit() ? (await import("./mine.svelte")).languageStore : null);

/** Puts the page in a language this build has, or in one of the player's own (`mine:<id>`),
 *  at once and with no reload, and keeps the choice in this browser's preferences. False,
 *  and nothing changes, when it can't be shown. */
export async function chooseLanguage(prefs: Pick<Prefs, "lang">, choice: string): Promise<boolean> {
  const id = mineId(choice);
  if (id) {
    const own = (await mineOnPc())?.get(id);
    if (!own || !(await showOwn(own))) return false;
    prefs.lang = MINE + own.id;
    remember(own);
    // The app's menus are in the project's own words, in the language this one starts from.
    tellApp(baseOf(own));
    return true;
  }
  const l = language(choice);
  if (!l || !lang.supplied.includes(l.tag) || !(await showLanguage(l.tag))) return false;
  prefs.lang = l.tag;
  remember(null);
  tellApp(l.tag);
  return true;
}

/** Shows a choice that was made somewhere else (another window of this browser): a supplied
 *  language, one of the player's own, or none. One of the player's own that can't be had is
 *  the supplied language it starts from. Nothing is saved here. */
export async function showChoice(choice: string): Promise<void> {
  const id = mineId(choice);
  if (id) {
    const store = await mineOnPc();
    await store?.want();
    const own = store?.get(id);
    if (own && (await showOwn(own))) return;
    const base = remembered(id);
    if (base && lang.supplied.includes(base) && (await showLanguage(base))) return;
  } else if (choice && lang.supplied.includes(choice)) {
    await showLanguage(choice); // (can't be had just now: the page stays as it was)
    return;
  }
  showDefault();
}

/** Keeps the page in step with the player's own language it chose, once the PC's are known:
 *  its words as they are now (they may have been replaced on the PC), and when the PC has
 *  it no longer (removed in another window), the supplied language it started from, which
 *  becomes this browser's choice. `own`: the chosen one as the PC has it, or null. */
export async function followOwn(prefs: Pick<Prefs, "lang">, own: OwnWords | null): Promise<void> {
  const id = mineId(prefs.lang);
  if (!id || lang.preview) return; // a preview in the address stays
  if (own) {
    if (!lang.shows(own) && (await showOwn(own))) remember(own);
    return;
  }
  const base = remembered(id);
  if (base && (await chooseLanguage(prefs, base))) return;
  showDefault();
  prefs.lang = "";
  remember(null);
}

/** The question's Not now: never asked again in this browser (decision 344.2). */
export function notNow(prefs: Pick<Prefs, "langAsked">): void {
  prefs.langAsked = true;
}
