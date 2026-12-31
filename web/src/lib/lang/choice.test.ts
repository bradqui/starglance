import { afterEach, describe, expect, it, vi } from "vitest";
import { defaultPrefs, parsePrefs, PrefsStore } from "../prefs.svelte";
import { offer, PREFS_KEY, readChoice, starting } from "./choice";
import { chooseLanguage, home, notNow } from "./choose";
import { lang, showDefault, startLanguage, t, whole, wordsIn } from "./lang.svelte";
import { LANGUAGES } from "./languages";
import { keptPrefs } from "../saved";

// Choosing the page's language (decisions 344.1 to 344.4): what's kept, what a page starts
// in, the question asked once, and who tells the Windows app.

const ALL = LANGUAGES.map((l) => l.tag);
const FRENCH = { "settings.title": "Paramètres", "language.ask.text": "Starglance existe maintenant en français. L’utiliser ?" };

/** The page's own files, as its server gives them: French has words, the rest are empty. */
function serve(): string[] {
  const asked: string[] = [];
  vi.stubGlobal("fetch", async (url: string, init?: { method?: string; body?: string }) => {
    asked.push(`${init?.method ?? "GET"} ${url.replace(/\?.*/, "")}${init?.body ? ` ${init.body}` : ""}`);
    return { ok: true, json: async () => (url.includes("/lang/fr.json") ? FRENCH : {}) };
  });
  return asked;
}

/** A browser at an address, with what it has saved. */
function browser(search: string, saved: object | null): void {
  vi.stubGlobal("location", { search });
  vi.stubGlobal("localStorage", { getItem: (k: string) => (k === PREFS_KEY && saved ? JSON.stringify(saved) : null), setItem: () => {} });
}

afterEach(() => {
  vi.unstubAllGlobals();
  home.onPc = () => false;
  showDefault();
});

describe("the language kept in this browser", () => {
  it("is none until somebody chooses, and only ever one Starglance comes in", () => {
    expect(defaultPrefs()).toMatchObject({ lang: "", langAsked: false });
    expect(parsePrefs({})).toMatchObject({ lang: "", langAsked: false });
    expect(parsePrefs({ lang: "fr", langAsked: true })).toMatchObject({ lang: "fr", langAsked: true });
    expect(["FR", "pt-br", "zh-hant", "es-419"].map(readChoice)).toEqual(["fr", "pt-BR", "zh-Hant", "es-419"]);
    // Unknown, made up, near but not it, or not text: none, which is English as before.
    for (const bad of ["tlh", "en-XA", "fr-CA", "français", "", " fr", 7, null, undefined, ["fr"], { tag: "fr" }]) expect(readChoice(bad), String(bad)).toBe("");
    expect(parsePrefs({ lang: "tlh", langAsked: "yes" })).toMatchObject({ lang: "", langAsked: false });
  });

  it("is read from storage as it is there, whatever is there", () => {
    const from = (stored: string | null) => {
      vi.stubGlobal("localStorage", { getItem: (k: string) => (k === PREFS_KEY ? stored : null) });
      return readChoice(keptPrefs()?.lang);
    };
    expect(from(JSON.stringify({ lang: "de", theme: "SG" }))).toBe("de");
    for (const bad of [null, "", "not json", "null", "[]", '"fr"', '{"lang":5}']) expect(from(bad), String(bad)).toBe("");
  });

  it("keeps English chosen apart from nobody having chosen", () => {
    expect(readChoice("en")).toBe("en");
    expect(parsePrefs({ lang: "en" }).lang).not.toBe(parsePrefs({}).lang);
    // Chosen, the question is never asked; not chosen, it may be.
    const asks = (chosen: string) => offer({ chosen, asked: false, preview: false, browser: ["fr-FR"], supplied: ALL })?.tag ?? null;
    expect([asks(""), asks("en")]).toEqual(["fr", null]);
  });

  it("stays through Reset everything", () => {
    browser("", null);
    const store = new PrefsStore();
    Object.assign(store.value, { lang: "ja", langAsked: true, scheme: "light", effects: false });
    store.reset();
    expect(store.value).toMatchObject({ lang: "ja", langAsked: true, scheme: "dark", effects: true });
  });
});

describe("the language a page starts in", () => {
  it("is the address's, then the saved one, then none", () => {
    expect(starting("?lang=de", "fr", ALL)).toEqual([
      { tag: "de", preview: true },
      { tag: "fr", preview: false },
    ]);
    expect(starting("?customize", "fr", ALL)).toEqual([{ tag: "fr", preview: false }]);
    expect(starting("", "", ALL)).toEqual([]);
    expect(starting("?lang=", "", ALL)).toEqual([]);
    // What this build has no file for is never started in, whatever was saved.
    expect(starting("", "fr", ["en", "de"])).toEqual([]);
    expect(starting("", "nonsense", ALL)).toEqual([]);
  });

  it("has every language's file in this build", () => {
    expect(lang.supplied[0]).toBe("en");
    expect([...lang.supplied].sort()).toEqual([...ALL].sort());
  });

  it("shows what the address asks for, without it being the choice", async () => {
    serve();
    browser("?lang=fr", { lang: "de" });
    await startLanguage();
    expect([lang.tag, lang.preview, t("settings.title")]).toEqual(["fr", true, "Paramètres"]);
  });

  it("shows the saved choice when the address asks for nothing, or for nothing it knows", async () => {
    serve();
    browser("", { lang: "fr" });
    await startLanguage();
    expect([lang.tag, lang.preview, t("settings.title")]).toEqual(["fr", false, "Paramètres"]);
    showDefault();
    browser("?lang=tlh", { lang: "fr" });
    await startLanguage();
    expect([lang.tag, lang.preview]).toEqual(["fr", false]);
  });

  it("is English exactly as before when nothing was chosen", async () => {
    const asked = serve();
    for (const saved of [null, {}, { lang: "" }, { lang: "tlh" }, { theme: "SG" }]) {
      browser("?customize", saved);
      await startLanguage();
      expect([lang.tag, lang.preview, t("settings.title")]).toEqual(["en", false, "Settings"]);
      expect(whole(12345)).toBe(new Intl.NumberFormat().format(12345)); // the browser's way, as it was
    }
    expect(asked).toEqual([]); // and nothing was fetched
  });

  it("stays in English when storage can't be read", async () => {
    vi.stubGlobal("location", { search: "" });
    vi.stubGlobal("localStorage", {
      getItem: () => {
        throw new Error("blocked");
      },
    });
    await startLanguage();
    expect(lang.tag).toBe("en");
  });

  it("stays as it was when the language's file can't be had", async () => {
    vi.stubGlobal("fetch", async () => ({ ok: false, json: async () => ({}) }));
    browser("", { lang: "ko" });
    await startLanguage();
    expect([lang.tag, whole(12345)]).toEqual(["en", new Intl.NumberFormat().format(12345)]);
  });
});

describe("the question a new version asks once", () => {
  const ask = (o: Partial<Parameters<typeof offer>[0]>) => offer({ chosen: "", asked: false, preview: false, browser: ["fr-FR", "en"], supplied: ALL, ...o })?.tag ?? null;

  it("offers the browser's own language when Starglance comes in it", () => {
    expect(ask({})).toBe("fr");
    expect(ask({ browser: ["nl-NL", "de-AT", "fr"] })).toBe("de");
    expect(ask({ browser: ["es-MX"] })).toBe("es-419");
    expect(ask({ browser: ["zh-TW"] })).toBe("zh-Hant");
    expect(ask({ browser: ["pt-PT"] })).toBe("pt-BR");
  });

  it("never asks about English, or a language it doesn't come in", () => {
    expect(ask({ browser: ["en-US", "fr"] })).toBeNull(); // English first: that's what they read
    expect(ask({ browser: ["en-GB"] })).toBeNull();
    expect(ask({ browser: ["nl", "sv"] })).toBeNull();
    expect(ask({ browser: [] })).toBeNull();
  });

  it("never asks once a language is chosen, once it was answered, or over a preview", () => {
    expect(ask({ chosen: "fr" })).toBeNull();
    expect(ask({ chosen: "en" })).toBeNull();
    expect(ask({ asked: true })).toBeNull();
    expect(ask({ preview: true })).toBeNull();
  });

  it("offers only a language this build shipped", () => {
    expect(ask({ supplied: ["en", "de"] })).toBeNull();
    expect(ask({ supplied: ["en"] })).toBeNull();
    expect(ask({ supplied: ["en", "fr"] })).toBe("fr");
  });

  it("is worded in the language on offer, while the page stays in English", async () => {
    serve();
    const theirs = await wordsIn("fr");
    expect(theirs?.("language.ask.text", { language: "Français" })).toBe(FRENCH["language.ask.text"]);
    expect(theirs?.("kit.done")).toBe("Done"); // what it doesn't have comes from English
    expect([lang.tag, t("language.ask.text", { language: "Français" })]).toEqual(["en", "Starglance is now in Français. Use it?"]);
    expect(await wordsIn("tlh")).toBeNull();
  });

  it("remembers Not now, and Yes chooses", async () => {
    serve();
    const prefs = defaultPrefs();
    notNow(prefs);
    expect([prefs.langAsked, prefs.lang, lang.tag]).toEqual([true, "", "en"]);
    expect(await chooseLanguage(prefs, "fr")).toBe(true);
    expect([prefs.lang, lang.tag, t("settings.title")]).toEqual(["fr", "fr", "Paramètres"]);
  });
});

describe("choosing a language", () => {
  it("shows it at once and keeps it, and nothing else changes for one it doesn't come in", async () => {
    serve();
    const prefs = defaultPrefs();
    expect(await chooseLanguage(prefs, "fr")).toBe(true);
    expect([prefs.lang, lang.tag, lang.preview]).toEqual(["fr", "fr", false]);
    for (const bad of ["tlh", "en-XA", "", "<script>"]) expect(await chooseLanguage(prefs, bad)).toBe(false);
    expect([prefs.lang, lang.tag]).toEqual(["fr", "fr"]);
  });

  it("doesn't take a language whose file can't be had just now", async () => {
    vi.stubGlobal("fetch", async () => {
      throw new Error("offline");
    });
    const prefs = defaultPrefs();
    expect(await chooseLanguage(prefs, "it")).toBe(false);
    expect([prefs.lang, lang.tag]).toEqual(["", "en"]);
  });

  it("writes English's numbers once English is chosen, not the browser's", async () => {
    // A German browser: its own numbers on a page nobody chose a language for.
    const Real = Intl.NumberFormat;
    class German extends Real {
      constructor(locale?: string | string[], options?: Intl.NumberFormatOptions) {
        super(locale ?? "de", options);
      }
    }
    try {
      (Intl as { NumberFormat: unknown }).NumberFormat = German;
      showDefault();
      expect(whole(12345)).toBe("12.345");
      const prefs = defaultPrefs();
      expect(await chooseLanguage(prefs, "en")).toBe(true);
      expect([prefs.lang, lang.tag, whole(12345), t("settings.title")]).toEqual(["en", "en", "12,345", "Settings"]);
    } finally {
      (Intl as { NumberFormat: unknown }).NumberFormat = Real;
    }
  });

  it("tells the Windows app only from this PC's own page", async () => {
    const asked = serve();
    const told = () => asked.filter((a) => a.startsWith("POST"));
    const prefs = defaultPrefs();
    // A hub's page, a paired device, a demo: the page's language, and nobody is told.
    expect(await chooseLanguage(prefs, "fr")).toBe(true);
    expect(told()).toEqual([]);
    home.onPc = () => true;
    expect(await chooseLanguage(prefs, "de")).toBe(true);
    expect(await chooseLanguage(prefs, "en")).toBe(true);
    expect(told()).toEqual(['POST /api/agent/language {"language":"de"}', 'POST /api/agent/language {"language":"en"}']);
    expect(await chooseLanguage(prefs, "tlh")).toBe(false);
    expect(told()).toHaveLength(2);
  });

  it("is still chosen when no app answers", async () => {
    home.onPc = () => true;
    vi.stubGlobal("fetch", async (url: string) => {
      if (url.startsWith("/api/")) throw new Error("no agent");
      return { ok: true, json: async () => FRENCH };
    });
    const prefs = defaultPrefs();
    expect(await chooseLanguage(prefs, "fr")).toBe(true);
    expect(prefs.lang).toBe("fr");
  });
});
