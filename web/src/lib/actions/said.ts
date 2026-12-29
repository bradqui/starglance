// Words about something that happened: why an action wasn't sent, what was wrong with a
// file, where one was saved. They're kept as what to say and not as text, because `t()`
// follows the page's language only while it's drawing (docs/UI.md, "Words in other
// languages"): the page calls them where it shows them.
//
// What the hub or the agent said went wrong becomes one of these in lib/told.ts: by its
// code where the page has the words, and as it came where it doesn't (decision 341.1).

/** Says it, in the language on show. */
export type Said = () => string;

/** Words that came from the agent, a hub or the app: said as they came. */
export const asCame =
  (text: string): Said =>
  () =>
    text;

/** An error that knows what to say. Its `message` is the same words as they were when it
 * happened, for a log or a test. */
export class Told extends Error {
  constructor(readonly say: Said) {
    super(say());
  }
}

/** What an error says. */
export const sayOf = (e: unknown): Said => (e instanceof Told ? e.say : asCame(e instanceof Error ? e.message : String(e)));
