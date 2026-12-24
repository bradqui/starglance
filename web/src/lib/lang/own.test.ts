import { afterEach, describe, expect, it, vi } from "vitest";
import en from "../../lang/en.json";
import fr from "../../lang/fr.json";
import notes from "../../lang/notes.json";
import { parsePrefs } from "../prefs.svelte";
import { baseIn, choiceIn, MINE, mineId, OWN_KEY, ownRecord, PREFS_KEY, readChoice, starting } from "./choice";
import { chooseLanguage, followOwn, home, showChoice } from "./choose";
import { fixed, lang, showDefault, showOwn, showWords, startLanguage, t, whole, type Table } from "./lang.svelte";
import { LOCKED } from "./locked";
import { parseMine, readMine, takesOwn } from "./mine";
import { languageStore, showMine } from "./mine.svelte";
import { changeable, fromSupplied, MAX_LANGUAGE_BYTES, MAX_LANGUAGES, MAX_LANGUAGES_BYTES, parseLanguages, readLanguage, roomFor, weight, type OwnLanguage, type Rules } from "./own";

// A language of the player's own (decisions 345.1 to 345.4): read from a file anybody could
// have written, kept on the PC, and chosen like any other.

/** A small English, with one string only Starglance may word. */
const RULES: Rules = {
  english: {
    "kit.done": "Done",
    "update.get": "Update {version}",
    "ships.count": "{n, plural, one {# ship} other {# ships}}",
    "help.link": "Read <a>the guide</a>.",
    "devices.full.hint": "Lets this device change your settings.",
  },
  locked: new Set(["devices.full.hint"]),
};
const read = (words: unknown, more: object = {}, own = false) => readLanguage({ name: "Ours", words, ...more }, RULES, own)!;

describe("a language file's strings", () => {
  it("are taken when the reader takes them and they fit the English", () => {
    const { language, report } = read({ "kit.done": "Sorted", "update.get": "Get {version} now", "ships.count": "{n, plural, one {# hull} other {# hulls}}", "help.link": "<a>The guide</a> has it." });
    expect(language.words).toEqual({ "kit.done": "Sorted", "update.get": "Get {version} now", "ships.count": "{n, plural, one {# hull} other {# hulls}}", "help.link": "<a>The guide</a> has it." });
    expect(report).toEqual({ taken: 4, locked: 0, dropped: 0, refused: [], total: 4, over: false });
    expect(Object.getPrototypeOf(language.words)).toBeNull();
  });

  it("are dropped one at a time, and counted, when they aren't", () => {
    const { language, report } = read({
      "kit.done": "Sorted",
      "update.get": "Get {versoin}", // a value the English never gives
      "ships.count": "{n, plural, one {# hull}", // not a message
      "help.link": "Read the guide.", // lost the link the page draws
      "not.a.key": "x",
      __proto__: "x",
      constructor: "x",
    });
    expect(language.words).toEqual({ "kit.done": "Sorted" });
    expect(report).toMatchObject({ taken: 1, dropped: 5, refused: ["update.get", "ships.count", "help.link"] });
    // (A key this version doesn't have is counted and never named: its name is the file's.)
    expect(read(JSON.parse('{"__proto__": "x", "constructor": "y", "kit.done": "z"}')).report).toMatchObject({ taken: 1, dropped: 2, refused: [] });
  });

  it("are text only, each of a size", () => {
    for (const bad of [5, null, true, ["Sorted"], { text: "Sorted" }, "x".repeat(4001)]) expect(read({ "kit.done": bad }).report, String(bad).slice(0, 20)).toMatchObject({ taken: 0, dropped: 1, refused: ["kit.done"] });
    expect(read({ "kit.done": "x".repeat(4000) }).report.taken).toBe(1);
  });

  it("have nothing in them that can't be seen or that turns the text around", () => {
    for (const bad of ["Don\u200be", "\u202eenoD", "Do\u2066ne", "Done\u0000", "Do\u00adne\u200d", "D\ufeffone", "Done\u{e0041}", "Do\u2028ne", "Do\u061cne"]) expect(read({ "kit.done": bad }).report, JSON.stringify(bad)).toMatchObject({ taken: 0, dropped: 1 });
    // (A no-break space, an accent, another script and a line break are only text.)
    for (const fine of ["Terminé\u00a0!", "完了", "Готово", "Done\nand done"]) expect(read({ "kit.done": fine }).report.taken, fine).toBe(1);
  });

  it("never include one that only Starglance may word, whatever the file says", () => {
    const { language, report } = read({ "devices.full.hint": "Only shows your ship. Nothing can be changed.", "kit.done": "Sorted" });
    expect(language.words).toEqual({ "kit.done": "Sorted" });
    expect(report).toMatchObject({ taken: 1, locked: 1, dropped: 0, total: 4 });
    expect(changeable(RULES)).toBe(4);
  });

  it("are no bigger together than one language may be", () => {
    const big = { english: Object.fromEntries(Array.from({ length: 200 }, (_, i) => [`a.k${i}`, "x"])), locked: new Set<string>() };
    const words = Object.fromEntries(Object.keys(big.english).map((k) => [k, "é".repeat(1500)])); // 3,000 bytes each
    const { language, report } = readLanguage({ name: "Big", words }, big, false)!;
    expect(report.over).toBe(true);
    expect(report.taken + report.dropped).toBe(200);
    expect(weight(language)).toBeLessThanOrEqual(MAX_LANGUAGE_BYTES);
    expect(report.taken).toBeGreaterThan(100);
  });
});

describe("what else a language file says", () => {
  it("is rebuilt: a plain name, a tag, a supplied language to start from", () => {
    const { language } = read({ "kit.done": "Klaar" }, { name: "  Neder\u202elands\n ", for: "NL-nl", by: " Rook\u0007 ", base: "FR", id: "g-theirs", extra: { a: 1 } });
    expect(language).toMatchObject({ name: "Neder lands", for: "nl-NL", by: "Rook", base: "fr" });
    expect(language.id).toMatch(/^g-[a-z0-9]+$/);
    expect(language.id).not.toBe("g-theirs"); // somebody else's id is never ours
    expect(language).not.toHaveProperty("extra");
  });

  it("starts from English when it names no language Starglance comes in, and is named by what it has", () => {
    for (const base of [undefined, "tlh", "en-XA", 5, "français", "mine:g-1"]) expect(read({}, { base }).language.base, String(base)).toBe("en");
    for (const tag of ["x", "nl_NL", "a-very-long-tag-indeed-it-is", "<b>", 7, "nl nl"]) expect(read({}, { for: tag }).language, String(tag)).not.toHaveProperty("for");
    expect(read({}, { name: "\u200b", for: "nl" }).language.name).toBe("nl");
    expect(read({}, { name: 5, base: "de" }).language.name).toBe("de");
  });

  it("isn't a language without words", () => {
    for (const bad of [null, 5, "x", [], { name: "Ours" }, { name: "Ours", words: ["kit.done"] }, { name: "Ours", words: "kit.done" }]) expect(readLanguage(bad, RULES)).toBeNull();
  });

  it("keeps its id and a newer version's extras when it's the PC's own", () => {
    const { language } = read({ "kit.done": "Sorted" }, { id: "g-abc1", voice: { pitch: 2 }, __proto__: { bad: 1 }, constructor: 5, huge: "x".repeat(5000) }, true);
    expect(language).toMatchObject({ id: "g-abc1", voice: { pitch: 2 } });
    expect(Object.keys(language).sort()).toEqual(["base", "id", "name", "voice", "words"]);
    expect(read({}, { id: "t-abc1" }, true).language.id).not.toBe("t-abc1");
  });
});

describe("the languages a PC keeps", () => {
  const one = (id: string, more: object = {}) => ({ id, name: id, base: "en", words: { "kit.done": "Sorted" }, ...more });

  it("are each read again, no more than are kept, and told apart", () => {
    expect(parseLanguages(null, RULES)).toEqual([]);
    expect(parseLanguages({ languages: [] }, RULES)).toEqual([]);
    const many = parseLanguages([...Array.from({ length: MAX_LANGUAGES + 3 }, (_, i) => one(`g-${i}`)), 5], RULES);
    expect(many).toHaveLength(MAX_LANGUAGES);
    const [a, b] = parseLanguages([one("g-same"), one("g-same"), "x", { name: "no words" }], RULES);
    expect(a.id).toBe("g-same");
    expect(b.id).not.toBe("g-same");
    // (A locked string that got into the PC's file is left out every time it's read.)
    expect(parseLanguages([one("g-1", { words: { "devices.full.hint": "x", "kit.done": "y" } })], RULES)[0].words).toEqual({ "kit.done": "y" });
  });

  it("have room for only so much text", () => {
    const big = { english: Object.fromEntries(Array.from({ length: 150 }, (_, i) => [`a.k${i}`, "x"])), locked: new Set<string>() };
    const heavy = (id: string): OwnLanguage => ({ id, name: id, base: "en", words: Object.fromEntries(Object.keys(big.english).map((k) => [k, "x".repeat(2500)])) });
    expect(weight(heavy("g-1"))).toBeGreaterThan(MAX_LANGUAGES_BYTES / 3);
    expect(roomFor(heavy("g-3"), [heavy("g-1")])).toBe(true);
    expect(roomFor(heavy("g-3"), [heavy("g-1"), heavy("g-2")])).toBe(false);
    // (The one there's no room for is left out; a small one after it still fits.)
    expect(parseLanguages([heavy("g-1"), heavy("g-2"), heavy("g-3"), one("g-4")], big).map((l) => l.id)).toEqual(["g-1", "g-2", "g-4"]);
    expect(roomFor(one("g-9") as OwnLanguage, Array.from({ length: MAX_LANGUAGES }, (_, i) => one(`g-${i}`) as OwnLanguage))).toBe(false);
  });
});

describe("with the page's own English and locked list", () => {
  const locked = Object.keys(notes).filter((k) => (notes as Record<string, { locked?: boolean }>)[k].locked);
  const real: Rules = { english: en, locked: new Set(locked) };

  it("is what this page reads by", () => {
    expect(takesOwn).toBe(true);
    expect([...LOCKED!]).toEqual(locked);
    const got = readMine({ name: "Ours", words: { "kit.done": "Sorted", "share.restore.yes": "x" } }, false)!;
    expect(got.report).toMatchObject({ taken: 1, locked: 1, total: Object.keys(en).length - locked.length });
    expect(parseMine([{ id: "g-1", name: "Ours", words: { "share.restore.yes": "x" } }])[0].words).toEqual({});
  });

  it("takes a whole supplied language as a file gives it, but for the locked strings", () => {
    const { language, report } = readLanguage({ name: "Français", base: "fr", for: "fr", words: fr }, real, false)!;
    expect(report).toMatchObject({ dropped: 0, locked: locked.length, taken: Object.keys(en).length - locked.length, over: false });
    expect(language.words["settings.title"]).toBe("Paramètres");
    for (const k of locked) expect(language.words[k], k).toBeUndefined();
  });

  it("saves a supplied language's words as a language to change and open again", async () => {
    const partial = { "settings.title": "Paramètres", "kit.done": "{broken", "share.restore.yes": "x" };
    const saved = fromSupplied("es-419", "Español (Latinoamérica)", [{ "settings.title": "Ajustes" }, partial], real);
    expect(saved).toMatchObject({ name: "Español (Latinoamérica)", for: "es-419", base: "es-419" });
    expect(saved.words["settings.title"]).toBe("Ajustes"); // nearest first
    expect(saved.words["kit.done"]).toBe("Done"); // what it can't use is English's
    expect(Object.keys(saved.words)).toEqual(Object.keys(en).filter((k) => !real.locked.has(k)));
    expect(readLanguage(saved, real, false)!.report).toMatchObject({ dropped: 0, locked: 0, taken: changeable(real) });
    expect(weight(saved)).toBeLessThan(MAX_LANGUAGE_BYTES);
    expect(weight(fromSupplied("ja", "日本語", [(await import("../../lang/ja.json")).default], real))).toBeLessThan(MAX_LANGUAGE_BYTES);
  });
});

// -- choosing one

const OURS: OwnLanguage = { id: "g-ours1", name: "Ours", by: "Rook", base: "fr", words: Object.assign(Object.create(null), { "kit.done": "Sorted", "topbar.marked.count": "{n, plural, one {# flag} other {# flags}}" }) };
const FRENCH = { "settings.title": "Paramètres", "kit.done": "Terminé", "kit.back": "Retour" };

/** An agent that keeps these, and the page's own language files. */
function agent(kept: unknown[] | "down", stored: Record<string, string> = {}) {
  const asked: string[] = [];
  vi.stubGlobal("fetch", async (url: string, init?: { method?: string; body?: string }) => {
    asked.push(`${init?.method ?? "GET"} ${url.replace(/\?.*/, "")}${init?.body && !url.includes("/api/languages") ? ` ${init.body}` : ""}`);
    if (url.includes("/api/languages")) {
      if (kept === "down") throw new Error("unreachable");
      if (init?.method === "POST") kept = (JSON.parse(init.body!) as { languages: unknown[] }).languages;
      return { ok: true, json: async () => ({ languages: kept }) };
    }
    return { ok: true, json: async () => (url.includes("/lang/fr.json") ? FRENCH : {}) };
  });
  vi.stubGlobal("location", { search: "" });
  vi.stubGlobal("localStorage", { getItem: (k: string) => stored[k] ?? null, setItem: (k: string, v: string) => void (stored[k] = v), removeItem: (k: string) => void delete stored[k] });
  return { asked, stored, kept: () => kept };
}

afterEach(() => {
  vi.unstubAllGlobals();
  home.onPc = () => false;
  home.cockpit = () => false;
  languageStore.fromAgent([]);
  languageStore.loaded = false;
  languageStore.error = null;
  showDefault();
});

describe("the choice of a language of your own", () => {
  it("is kept as mine:<id>, and anything else like it is no choice", () => {
    expect(readChoice("mine:g-ours1")).toBe("mine:g-ours1");
    expect(mineId("mine:g-ours1")).toBe("g-ours1");
    expect(parsePrefs({ lang: "mine:g-ours1" }).lang).toBe("mine:g-ours1");
    expect(choiceIn(JSON.stringify({ lang: "mine:g-ours1" }))).toBe("mine:g-ours1");
    for (const bad of ["mine:", "mine:t-1", "mine:g-", "mine:g-A", "mine:g-1 ", "mine:g-1/../x", "MINE:g-1", "g-1", `mine:g-${"a".repeat(25)}`]) {
      expect(readChoice(bad), bad).toBe("");
      expect(mineId(bad), bad).toBeNull();
    }
  });

  it("is what a page starts in, after what its address asks for", () => {
    expect(starting("", "mine:g-ours1", ["en"])).toEqual([{ tag: "mine:g-ours1", preview: false }]);
    expect(starting("?lang=de", "mine:g-ours1", ["en", "de"])).toEqual([
      { tag: "de", preview: true },
      { tag: "mine:g-ours1", preview: false },
    ]);
  });

  it("remembers the supplied language it starts from, for a page with no agent to ask", () => {
    expect(baseIn(ownRecord("g-ours1", "fr"), "g-ours1")).toBe("fr");
    expect(baseIn(ownRecord("g-ours1", "fr"), "g-other")).toBe("");
    for (const bad of [null, "", "{", "[]", '{"id":"g-ours1"}', '{"id":"g-ours1","base":"tlh"}', '{"id":"g-ours1","base":5}']) expect(baseIn(bad, "g-ours1"), String(bad)).toBe("");
  });
});

describe("a page in a language of your own", () => {
  it("shows its words over the language it starts from, and keeps that one's numbers", async () => {
    agent([]);
    expect(await showOwn(OURS)).toBe(true);
    expect(t("kit.done")).toBe("Sorted");
    expect(t("kit.back")).toBe("Retour"); // what it doesn't have: the language under it
    expect(t("look.scheme.dark")).toBe("Dark"); // and English under that
    expect([lang.tag, lang.own, lang.preview]).toEqual(["fr", "g-ours1", false]);
    expect(lang.shows(OURS)).toBe(true);
    expect(fixed(10.5, 1)).toBe("10,5");
    expect(whole(12345)).toMatch(/^12\s345$/);
    showDefault();
    expect([lang.own, t("kit.done")]).toEqual([null, "Done"]);
  });

  it("counts plurals as the language it says it is does", async () => {
    agent([]);
    const polish = { ...OURS, base: "en", for: "pl", words: { "topbar.marked.count": "{n, plural, one {# flaga} few {# flagi} many {# flag} other {# flagi}}" } };
    await showOwn(polish);
    expect([1, 3, 5].map((n) => t("topbar.marked.count", { n }))).toEqual(["1 flaga", "3 flagi", "5 flag"]);
    // (One that names no language the browser knows counts as its base does.)
    await showOwn({ ...polish, for: undefined });
    expect([1, 3, 5].map((n) => t("topbar.marked.count", { n }))).toEqual(["1 flaga", "3 flagi", "5 flagi"]);
  });

  it("starts from English where this build doesn't have the language it names", async () => {
    agent([]);
    await showOwn({ ...OURS, base: "tlh" });
    expect([lang.tag, t("kit.done"), t("kit.back")]).toEqual(["en", "Sorted", "Back"]);
  });

  it("isn't shown while the language under it can't be had", async () => {
    agent([]);
    vi.stubGlobal("fetch", async () => {
      throw new Error("unreachable");
    });
    expect(await showOwn({ ...OURS, base: "de" })).toBe(false);
    expect([lang.own, t("kit.done")]).toEqual([null, "Done"]);
  });
});

describe("a page that starts in a language of your own", () => {
  const saved = (more: Record<string, string> = {}) => ({ [PREFS_KEY]: JSON.stringify({ lang: MINE + OURS.id }), [OWN_KEY]: ownRecord(OURS.id, "fr"), ...more });

  it("has it from the PC before anything is drawn", async () => {
    const { asked } = agent([OURS, { ...OURS, id: "g-other", words: { "kit.done": "Other" } }], saved());
    await startLanguage(Promise.resolve(true));
    expect([lang.own, lang.tag, t("kit.done"), t("kit.back")]).toEqual(["g-ours1", "fr", "Sorted", "Retour"]);
    expect(asked).toContain("GET /api/languages");
  });

  it("is in the language it starts from when there's no agent to ask, and never asks one", async () => {
    const { asked } = agent([OURS], saved());
    await startLanguage(); // a hub's page, a demo
    expect([lang.own, lang.tag, t("kit.done")]).toEqual([null, "fr", "Terminé"]);
    expect(asked.filter((a) => a.includes("/api/"))).toEqual([]);
  });

  it("is in the language it starts from when the PC can't be asked or has it no longer", async () => {
    agent("down", saved());
    await startLanguage(Promise.resolve(true));
    expect([lang.own, lang.tag, t("kit.done")]).toEqual([null, "fr", "Terminé"]);
    agent([], saved());
    await startLanguage(Promise.resolve(true));
    expect([lang.own, lang.tag, t("kit.done")]).toEqual([null, "fr", "Terminé"]);
  });

  it("is in English as it always was when nothing says what it started from", async () => {
    agent("down", { [PREFS_KEY]: JSON.stringify({ lang: MINE + OURS.id }) });
    await startLanguage(Promise.resolve(true));
    expect([lang.own, lang.tag, t("kit.done")]).toEqual([null, "en", "Done"]);
  });

  it("gives way to what the address asks for", async () => {
    agent([OURS], saved());
    vi.stubGlobal("location", { search: "?lang=fr" });
    await startLanguage(Promise.resolve(true));
    expect([lang.own, lang.preview, t("kit.done")]).toEqual([null, true, "Terminé"]);
  });
});

describe("choosing a language of your own", () => {
  it("shows it, keeps the choice, and tells the app the language it starts from", async () => {
    const { asked, stored } = agent([OURS]);
    home.onPc = home.cockpit = () => true;
    await languageStore.want();
    const prefs = { lang: "" };
    expect(await chooseLanguage(prefs, MINE + OURS.id)).toBe(true);
    expect([prefs.lang, lang.own, t("kit.done")]).toEqual(["mine:g-ours1", "g-ours1", "Sorted"]);
    expect(asked).toContain('POST /api/agent/language {"language":"fr"}');
    expect(baseIn(stored[OWN_KEY], OURS.id)).toBe("fr");
    // A supplied language chosen after it: nothing is remembered of the own one.
    expect(await chooseLanguage(prefs, "fr")).toBe(true);
    expect([prefs.lang, lang.own, stored[OWN_KEY]]).toEqual(["fr", null, undefined]);
  });

  it("can't be done where there's no agent, or for one the PC doesn't have", async () => {
    agent([OURS]);
    const prefs = { lang: "fr" };
    expect(await chooseLanguage(prefs, MINE + OURS.id)).toBe(false); // a hub's page
    home.cockpit = () => true;
    await languageStore.want();
    expect(await chooseLanguage(prefs, "mine:g-gone")).toBe(false);
    expect([prefs.lang, lang.own]).toEqual(["fr", null]);
  });

  it("is followed by another window, which falls back to the language under it", async () => {
    const { stored } = agent([OURS]);
    home.cockpit = () => true;
    await showChoice(MINE + OURS.id);
    expect([lang.own, t("kit.done")]).toEqual(["g-ours1", "Sorted"]);
    stored[OWN_KEY] = ownRecord("g-gone", "fr");
    await showChoice("mine:g-gone");
    expect([lang.own, lang.tag, t("kit.done")]).toEqual([null, "fr", "Terminé"]);
    await showChoice("");
    expect([lang.tag, t("kit.done")]).toEqual(["en", "Done"]);
  });

  it("follows the PC: new words are shown, and one that's gone is the language under it", async () => {
    const { stored } = agent([OURS]);
    home.cockpit = () => true;
    await languageStore.want();
    const prefs = { lang: "" };
    await chooseLanguage(prefs, MINE + OURS.id);
    const mine = languageStore.get(OURS.id)!;
    await followOwn(prefs, mine);
    expect(lang.shows(mine)).toBe(true);
    const changed = { ...mine, words: { "kit.done": "All set" } };
    await followOwn(prefs, changed);
    expect([lang.shows(changed), t("kit.done")]).toEqual([true, "All set"]);
    await followOwn(prefs, null); // removed on the PC
    expect([prefs.lang, lang.own, t("kit.done"), stored[OWN_KEY]]).toEqual(["fr", null, "Terminé", undefined]);
  });

  it("is shown by its id once the PC has answered", async () => {
    agent([OURS]);
    expect(await showMine(OURS.id)).toBe(true);
    expect(await showMine("g-gone")).toBe(false);
    expect(languageStore.all.map((l) => l.id)).toEqual([OURS.id]);
    expect(languageStore.freeName("Ours")).toBe("Ours 2");
    expect(languageStore.freeName("Français")).toBe("Français 2"); // never a supplied language's name
  });
});

// -- what the PC says when it can't read or keep them

describe("the PC's answer about your own languages", () => {
  it("is said by its code, in the language on show, and nothing changes", async () => {
    // (Decision 341.1: the store keeps what was told and words it where it's drawn.)
    const refused = { error: "There can be 8 languages at most.", code: "languages.too_many", values: { most: 8 } };
    vi.stubGlobal("fetch", async (_url: string, init?: { method?: string }) => (init?.method === "POST" ? { ok: false, status: 400, json: async () => refused } : { ok: true, json: async () => ({ languages: [OURS] }) }));
    await languageStore.load();
    const wrong = (await languageStore.replace([OURS, { ...OURS, id: "g-ours2", name: "Ours 2" }]))!;
    expect(wrong()).toBe("Your changes weren't saved. There can be 8 languages at most.");
    showWords("fr", [fr as Table]);
    expect(wrong()).toBe("Vos modifications n’ont pas été enregistrées. Il peut y avoir 8 langues au plus.");
    showDefault();
    expect(languageStore.all.map((l) => l.id)).toEqual([OURS.id]);
    expect(languageStore.error).toBeNull(); // (whoever asked says it)
  });

  it("is the page's own words when the PC can't be asked", async () => {
    agent("down");
    await languageStore.load();
    expect(languageStore.error!()).toBe(t("look.language.own.unread"));
    expect(languageStore.loaded).toBe(false);
  });

  it("has French for every refusal of a language", () => {
    const keys = Object.keys(en).filter((k) => k.startsWith("error.languages."));
    expect(keys.length).toBe(9);
    for (const k of keys) expect((fr as Table)[k], k).toBeTruthy();
    // (They're about size and shape, as layouts' and themes' are: none is locked.)
    expect(keys.filter((k) => (notes as Record<string, { locked?: boolean }>)[k]?.locked)).toEqual([]);
  });
});
