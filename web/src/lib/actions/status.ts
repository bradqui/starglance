// How an action went, in the language on show (decision 374.4).
//
// Whoever answers an action says a status and, when it wasn't sent, an English sentence for
// it: the PC by its own table (actions.MESSAGES in the agent), a hub for the three things it
// answers itself (ACTION_MESSAGES in the hub's app.py). The page has each sentence under its
// status: `act.status.<status>` for the PC's, `act.hub.<status>` for a hub's own, both held
// to those tables word for word by tests/test_status_words.py. An answer from another
// version may have a status this page doesn't know, and then the sentence is said as it came.
//
// Whose words they are is told by who answered, never by reading them. Through a hub,
// "offline" and "timeout" are always the hub's own (no PC says them about itself), and
// "too fast" is the hub's when it came as a 429, which only the hub's own limit answers
// with: the PC's "too fast", passed on, is a 200. The app's Fleet view asks through this
// PC's agent, which doesn't pass the number on, so there "too fast" reads as the PC's.
import { maybe, wants, type Values } from "../lang/lang.svelte";
import type { Said } from "./said";

/** A status as the agent and the hub write one: `not_in_front`, `too_fast`. */
const STATUS = /^[a-z][a-z0-9_]{0,31}$/;
/** What only a hub says about an action that went through it. */
const HUB_ALONE = new Set(["offline", "timeout"]);
const TOO_MANY = 429;

/** Who answered: through a hub (the fleet's page, or the app's Fleet view), with which HTTP
 *  status, and the action's key from the catalog for the one sentence that names it. */
export interface From {
  hub: boolean;
  http: number;
  keys?: string | null;
}

/** What to say for an answer that has a sentence: its status's words. Null when it has no
 *  sentence (the caller has its own words for nothing said) or this page has none for the
 *  status, or lacks a value they ask for: the caller then says the sentence as it came. */
export function statusSaid(answer: { status?: unknown; message?: unknown }, from: From): Said | null {
  const { status, message } = answer;
  if (typeof status !== "string" || !STATUS.test(status) || typeof message !== "string" || !message) return null;
  const hubs = from.hub && (HUB_ALONE.has(status) || (status === "too_fast" && from.http === TOO_MANY));
  const key = hubs ? `act.hub.${status}` : `act.status.${status}`;
  const asked = wants(key);
  if (!asked) return null;
  const values: Values = from.keys ? { keys: from.keys } : {};
  if ([...asked].some((name) => !(name in values))) return null;
  return () => maybe(key, values) ?? message;
}
