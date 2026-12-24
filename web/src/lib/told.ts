// What the hub or the agent said went wrong, in the language on show (decision 341.1).
//
// Both answer with an English sentence, and beside it a code that names the sentence and the
// values that were filled in (decisions 331.1 and 336.1):
//
//   {"error": "At most 40 pages.", "code": "actions.too_many_pages", "values": {"most": 40}}
//
// The page has that code's words as the key `error.<code>` in every language file, held equal
// to the two lists of codes by tests/test_error_words.py. This is the one place an answer
// becomes words: by its code where the page has the key, and as the sentence came where it
// doesn't. An older hub or agent gives no code, and a newer one may give a code this page
// doesn't know, so old and new meet in every combination and always say something.
//
// What comes back is what to say, not text (`Said`, lib/actions/said.ts): the code, the
// values and the English are kept, and worded where they're drawn, so a message on screen
// follows the language.
import { asCame, type Said } from "./actions/said";
import { maybe, wants, type Values } from "./lang/lang.svelte";

/** A code's shape, as the hub and the agent make them: `invite.used`, `op.not_found`. */
const CODE = /^[a-z][a-z0-9]*(\.[a-z0-9_]+)+$/;

/** The values as text. A number is written as the server wrote it into its own sentence (a
 *  port, a status, a limit), never with the language's thousands: the page can't tell a
 *  count from a port. A plural still reads one as a number. */
function given(values: unknown): Values {
  const out: Values = {};
  if (!values || typeof values !== "object" || Array.isArray(values)) return out;
  for (const [name, v] of Object.entries(values)) if (typeof v === "string" || (typeof v === "number" && Number.isFinite(v))) out[name] = String(v);
  return out;
}

/** A sentence that came with a code and values: what to say. Null when there's no sentence. */
function worded(english: unknown, code: unknown, values: unknown): Said | null {
  if (typeof english !== "string" || !english) return null;
  if (typeof code !== "string" || code.length > 80 || !CODE.test(code)) return asCame(english);
  const key = `error.${code}`;
  const asked = wants(key);
  const got = given(values);
  // A code this page doesn't have, or one whose values didn't all come: as it came.
  if (!asked || [...asked].some((name) => !(name in got))) return asCame(english);
  return () => maybe(key, got) ?? english;
}

/** What an answer says went wrong: its `error`, by its `code` and `values` where the page has
 *  the words. With nothing said, `otherwise` (the page's own words for it), or null. */
export function told(body: unknown, otherwise: Said): Said;
export function told(body: unknown): Said | null;
export function told(body: unknown, otherwise: Said | null = null): Said | null {
  const b = (body && typeof body === "object" ? body : {}) as Record<string, unknown>;
  return worded(b.error, b.code, b.values) ?? otherwise;
}

/** A sentence that is one field of a status, where the code and values are beside it, named
 *  after the field: `message` with `message_code` and `message_values`, `check_error` with
 *  `check_error_code`. Null when the status says nothing there. */
export function beside(status: unknown, field: string): Said | null {
  const s = (status && typeof status === "object" ? status : {}) as Record<string, unknown>;
  return worded(s[field], s[`${field}_code`], s[`${field}_values`]);
}
