import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import en from "./src/lang/en.json";
import notes from "./src/lang/notes.json";
import { showDefault, showWords, type Table } from "./src/lib/lang/lang.svelte";
import { asks, parse } from "./src/lib/lang/message";
import { beside, told } from "./src/lib/told";

// The page says what the hub or the agent said went wrong by its code (decision 341.1):
// the key `error.<code>` of the language on show. tests/test_error_words.py holds the
// English file to the two lists of codes, text against text. This is the same from the
// page's side, through the reader: every code's message, filled in, is the sentence the
// server made from its template, so a page nobody chose a language for reads as before.
const ROOT = resolve(__dirname, "..");
const list = (path: string) => JSON.parse(readFileSync(resolve(ROOT, path), "utf8")) as Record<string, string>;
const codes: Record<string, string> = { ...list("hub/starglance_hub/error_codes.json"), ...list("agent/starglance/error_codes.json") };
const english = en as Record<string, string>;
const about = notes as Record<string, { note?: string; locked?: boolean }>;

/** A template's fields, as Python's `str.format` names them. */
const fields = (template: string) => [...template.matchAll(/\{([A-Za-z_][A-Za-z0-9_]*)\}/g)].map((m) => m[1]);
/** A value for each: words and numbers, a big one too, and what a message could trip on. */
function sample(template: string, how: number): Record<string, string | number> {
  const kinds: (string | number)[] = ["Example Org", 8742, 40, "it's {here} <b>", 1234567];
  return Object.fromEntries(fields(template).map((name, i) => [name, kinds[(i + how) % kinds.length]]));
}
/** A value as the server writes it into its own sentence: a number by what its name ends in
 *  (agent/starglance/errors.py: `scu` to two places, `1` to one, `auec` and `rep` in
 *  thousands), and anything else as it is. */
function written(name: string, v: string | number): string {
  if (typeof v === "string") return v;
  if (name.endsWith("scu")) return v.toFixed(2);
  if (name.endsWith("1")) return v.toFixed(1);
  if (name.endsWith("auec") || name.endsWith("rep")) return v.toLocaleString("en-US");
  return String(v);
}
/** The sentence as the server makes it. */
const filled = (template: string, values: Record<string, string | number>) => template.replace(/\{([A-Za-z_][A-Za-z0-9_]*)\}/g, (_, name: string) => written(name, values[name]));

describe("an error's words (lib/told.ts)", () => {
  it("has a key for every code, and a code behind every key", () => {
    expect(Object.keys(codes).length).toBeGreaterThan(400);
    expect(Object.keys(codes).filter((code) => !(`error.${code}` in english))).toEqual([]);
    expect(Object.keys(english).filter((k) => k.startsWith("error.") && !(k.slice(6) in codes))).toEqual([]);
  });

  it("says each one in English exactly as the server does", () => {
    showDefault();
    const wrong: string[] = [];
    for (const [code, template] of Object.entries(codes)) {
      const m = parse(english[`error.${code}`] ?? "");
      if (m === null) {
        wrong.push(`${code}: not a message`);
        continue;
      }
      if ([...asks(m).values].sort().join() !== [...new Set(fields(template))].sort().join()) wrong.push(`${code}: asks for other values than the template`);
      for (const how of [0, 1, 2, 3, 4]) {
        const values = sample(template, how);
        const error = filled(template, values);
        const said = told({ error, code, values })?.() ?? null;
        if (said !== error) wrong.push(`${code}: "${said}" for "${error}"`);
      }
    }
    expect(wrong).toEqual([]);
  });

  it("says it in the language on show, and follows it", () => {
    const french: Table = { "error.invite.used": "Cette invitation a expiré.", "error.op.too_many_slots": "Jusqu’à {most} postes." };
    const one = told({ error: "This invite has expired or was already used.", code: "invite.used" })!;
    const two = told({ error: "Up to 60 slots.", code: "op.too_many_slots", values: { most: 60 } })!;
    expect(one()).toBe("This invite has expired or was already used.");
    showWords("fr", [french]);
    expect(one()).toBe("Cette invitation a expiré."); // (the same thing told, worded again)
    expect(two()).toBe("Jusqu’à 60 postes.");
    // A string this language doesn't have is English's, as any key's is.
    expect(told({ error: "no such op", code: "op.not_found" })!()).toBe("no such op");
    showDefault();
    expect(two()).toBe("Up to 60 slots.");
  });

  it("writes a number as the server wrote it", () => {
    // (A port or a status is a number too, and the page can't tell it from a count.)
    showWords("fr", []);
    expect(told({ error: "Port 8742 (HTTPS) is in use or blocked.", code: "device.https_port_blocked", values: { port: 8742 } })!()).toBe("Port 8742 (HTTPS) is in use or blocked.");
    showDefault();
  });

  it("writes an amount as the server wrote it, by its value's name", () => {
    // An error's value may be an amount: `scu` is one in SCU, which the agent's English has
    // to two places (9.00) and JSON carries as a number (9.0, which is 9 to a page).
    const has = { error: "Prospector has 9.00 SCU of Gold 640.", code: "tools.ship_has", values: { ship: "Prospector", scu: 9.0, what: "Gold 640" } };
    const only = { error: "You have 2.50 SCU of Quartz there.", code: "refinery.have_only", values: { scu: 2.5, what: "Quartz" } };
    for (const show of [showDefault, () => showWords("en", [])]) {
      show();
      expect(told(has)!()).toBe(has.error);
      expect(told(only)!()).toBe(only.error);
      expect(told({ ...only, values: { scu: 1234.5, what: "Quartz" } })!()).toBe("You have 1234.50 SCU of Quartz there.");
    }
    // In another language the amount has that language's decimal sign, and no thousands.
    showWords("fr", [{ "error.tools.ship_has": "{ship} a {scu}\u00a0SCU de {what}." }]);
    expect(told(has)!()).toBe("Prospector a 9,00\u00a0SCU de Gold 640.");
    expect(told({ ...has, values: { ...has.values, scu: 1234.5 } })!()).toBe("Prospector a 1234,50\u00a0SCU de Gold 640.");
    showDefault();
    // The hub makes no such value, and names none that way: a number of its own is as it is.
    for (const [code, template] of Object.entries(list("hub/starglance_hub/error_codes.json"))) for (const name of fields(template)) expect(/(scu|1|auec|rep)$/.test(name), `${code}: {${name}}`).toBe(false);
  });

  it("shows what it can't say by a code as it came", () => {
    const came = "Something a newer hub says.";
    // An older hub or agent: no code.
    expect(told({ error: came })!()).toBe(came);
    // A newer one: a code this page doesn't have.
    expect(told({ error: came, code: "later.unknown", values: { n: 1 } })!()).toBe(came);
    // Not a code at all, or values that aren't values.
    expect(told({ error: came, code: "__proto__" })!()).toBe(came);
    expect(told({ error: came, code: 7 })!()).toBe(came);
    expect(told({ error: "Up to 60 slots.", code: "op.too_many_slots", values: "60" })!()).toBe("Up to 60 slots.");
    // A known code whose values didn't all come: never a `{name}` on the page.
    expect(told({ error: "Up to 60 slots.", code: "op.too_many_slots" })!()).toBe("Up to 60 slots.");
    expect(told({ error: "Up to 60 slots.", code: "op.too_many_slots", values: { most: { toString: 1 } } })!()).toBe("Up to 60 slots.");
  });

  it("says nothing where nothing was said", () => {
    for (const body of [null, undefined, "no", 404, [], {}, { error: "" }, { error: null }, { error: 5 }, { code: "invite.used" }]) expect(told(body)).toBeNull();
    const own = () => "The page's own words.";
    expect(told({}, own)).toBe(own);
    expect(told({ error: "no such op", code: "op.not_found" }, own)()).toBe("no such op");
  });

  it("reads a status's sentence with its code beside it", () => {
    showWords("fr", [{ "error.state.connection_lost": "Connexion au jeu perdue ({status})", "error.notice.changed_layouts": "a modifié vos dispositions" }]);
    const state = { message: "Game connection lost (UNAVAILABLE)", message_code: "state.connection_lost", message_values: { status: "UNAVAILABLE" } };
    expect(beside(state, "message")!()).toBe("Connexion au jeu perdue (UNAVAILABLE)");
    expect(beside({ text: "changed your layouts", text_code: "notice.changed_layouts" }, "text")!()).toBe("a modifié vos dispositions");
    // An older agent's status, and one that says nothing.
    expect(beside({ message: "Waiting for the game" }, "message")!()).toBe("Waiting for the game");
    expect(beside({ error: null, error_code: "update.failed" }, "error")).toBeNull();
    expect(beside(null, "message")).toBeNull();
    // (`code` beside an `error` belongs to an answer, not to a status's field.)
    expect(beside({ error: "Something else.", code: "invite.used" }, "error")!()).toBe("Something else.");
    showDefault();
  });

  it("locks the words about who is trusted with what", () => {
    // (Sign-in, pairing, linking, keys, who may do what, suspension and deleting: a language
    // somebody made must not be able to reword these. Decision 341.1.)
    const locked = Object.keys(codes).filter((code) => about[`error.${code}`]?.locked);
    expect(locked.length).toBeGreaterThan(80);
    for (const code of ["admin.required", "invite.used", "signin.needed", "key.scope", "pc.token_unknown", "member.suspended", "device.needs_secure", "op.end_not_allowed", "link.expired", "member.deleted"])
      expect(locked, code).toContain(code);
    // Every "… not allowed" is one of them.
    expect(Object.keys(codes).filter((code) => code.endsWith("_not_allowed") && !locked.includes(code))).toEqual([]);
  });

  it("says what a value is where a translator couldn't guess", () => {
    // A list of options or a shape is data from the code, shown as it is.
    for (const [code, template] of Object.entries(codes))
      if (/\{(options|shape)\}/.test(template)) expect(about[`error.${code}`]?.note, code).toMatch(/as it is|as they are/);
    // A sentence that is only somebody else's words.
    for (const [code, template] of Object.entries(codes)) if (/^\{[a-z_]+\}$/.test(template)) expect(about[`error.${code}`]?.note, code).toBeTruthy();
  });
});
