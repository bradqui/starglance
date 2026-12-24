// Doing what was decided about the page's language (decisions 344.1 to 344.4): choosing
// one in Settings or by the question's Yes, remembering Not now, and telling the Windows
// app, whose own menus follow. The deciding is in choice.ts.
import type { Prefs } from "../prefs.svelte";
import { lang, showLanguage } from "./lang.svelte";
import { language } from "./languages";

/** Where the page is. Only the agent's own page on the PC says anything to the agent
 *  (main.ts sets it): a hub's page and a paired device have their own language and no say
 *  over the PC's menus, and the demos have no agent at all. */
export const home = {
  onPc: (): boolean => false,
};

/** The Windows app's tray menu and boxes take this language (`POST /api/agent/language`,
 *  127.0.0.1 only). Quietly: with no app listening, the page is still in the language. */
function tellApp(tag: string): void {
  if (!home.onPc()) return;
  void fetch("/api/agent/language", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ language: tag }) }).catch(() => {});
}

/** Puts the page in a language this build has, at once and with no reload, and keeps the
 *  choice in this browser's preferences. False, and nothing changes, when it can't be shown. */
export async function chooseLanguage(prefs: Pick<Prefs, "lang">, tag: string): Promise<boolean> {
  const l = language(tag);
  if (!l || !lang.supplied.includes(l.tag) || !(await showLanguage(l.tag))) return false;
  prefs.lang = l.tag;
  tellApp(l.tag);
  return true;
}

/** The question's Not now: never asked again in this browser (decision 344.2). */
export function notNow(prefs: Pick<Prefs, "langAsked">): void {
  prefs.langAsked = true;
}
