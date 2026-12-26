import { afterEach, describe, expect, it } from "vitest";
import { ago, auec, clock, lightName, num, roleName, speedIn } from "../format";
import { chipOf } from "../mode";
import { chain, firstOf, LANGUAGES, MADE_UP, nearest } from "./languages";
import { fixed, lang, listed, listedOr, maybe, parts, showDefault, showLanguage, showWords, t, table, when, whole } from "./lang.svelte";

afterEach(showDefault);

describe("the page's language", () => {
  it("is English until another is shown", () => {
    expect(lang.tag).toBe("en");
    expect(t("settings.title")).toBe("Settings");
    expect(t("update.get", { version: "1.7.0" })).toBe("Update 1.7.0");
    expect(t("topbar.marked.count", { n: 3 })).toBe("3 marked");
  });

  it("shows another language's words, and English for what it doesn't have", () => {
    showWords("fr", [{ "settings.title": "Paramètres", "update.get": "Mettre à jour {version}" }]);
    expect(lang.tag).toBe("fr");
    expect(t("settings.title")).toBe("Paramètres");
    expect(t("update.get", { version: "1.7.0" })).toBe("Mettre à jour 1.7.0");
    expect(t("kit.done")).toBe("Done");
  });

  it("fills a language's gaps from the one it's based on, before English", () => {
    showWords("es-419", [{ "kit.done": "Listo" }, { "kit.done": "Hecho", "settings.title": "Ajustes" }]);
    expect(t("kit.done")).toBe("Listo");
    expect(t("settings.title")).toBe("Ajustes");
    expect(t("look.scheme.dark")).toBe("Dark");
  });

  it("takes the next in line for a string it can't use, one string at a time", () => {
    showWords("fr", [
      {
        "update.get": "Mettre à jour {versoin}", // a value English never gives
        "settings.title": "{broken", // not a message
        "notconnected.also": "Lancez <a>starglance cockpit</a>.", // a tag the page doesn't draw there
        "kit.done": "Terminé",
        "not.a.key": "x",
      },
    ]);
    expect(t("update.get", { version: "1.7.0" })).toBe("Update 1.7.0");
    expect(t("settings.title")).toBe("Settings");
    expect(t("notconnected.also")).toContain("You can also run");
    expect(t("kit.done")).toBe("Terminé");
    expect(maybe("not.a.key")).toBeNull();
  });

  it("uses the language's own plurals", () => {
    showWords("fr", [{ "topbar.marked.count": "{n, plural, one {# marqué} other {# marqués}}" }]);
    expect(t("topbar.marked.count", { n: 0 })).toBe("0 marqué");
    expect(t("topbar.marked.count", { n: 2 })).toBe("2 marqués");
  });

  it("gives a message with a bold word in pieces", () => {
    expect(parts("notconnected.how", { open: t("tray.open_browser") })[1]).toEqual({ tag: "b", text: "Open in browser" });
    expect(parts("settings.title")).toEqual([{ tag: null, text: "Settings" }]);
  });

  it("looks up a key that came as data, and says when there's none", () => {
    expect(maybe("light.pwr")).toBe("Power");
    expect(maybe("light.nope")).toBeNull();
    expect(maybe("constructor")).toBeNull();
    expect(lightName("qdrv")).toBe("Quantum drive");
    expect(lightName("new")).toBe("NEW");
    expect(roleName("gunner")).toBe("Gunner");
    expect(roleName("navigator")).toBe("navigator");
  });

  it("writes numbers, dates and lists as the language does, with the digits 0 to 9", () => {
    showWords("en", []);
    expect([whole(12345), fixed(10.46, 1), fixed(3, 0)]).toEqual(["12,345", "10.5", "3"]);
    expect(listed(["Flight", "Combat", "Ops"])).toBe("Flight, Combat, and Ops");
    expect(listedOr(["382", "392", "802"])).toBe("382, 392, or 802");
    const noon = Date.UTC(2026, 11, 23, 12, 0, 0);
    expect(when(noon, { dateStyle: "long", timeZone: "UTC" })).toBe("December 23, 2026");
    showWords("de", []);
    expect([whole(12345), fixed(10.46, 1), num(-0.04, 1), auec(45200)]).toEqual(["12.345", "10,5", "0,0", "45,2k"]);
    expect(when(noon, { dateStyle: "long", timeZone: "UTC" })).toBe("23. Dezember 2026");
    showWords("fr", []);
    expect(whole(12345).replace(/\s/g, " ")).toBe("12 345");
    // A plain no-break space, which every typeface of the page has: not the narrow one
    // `Intl` writes, which none has (decision 343.1). In a count inside a message too.
    expect(whole(12345)).toBe("12\u00a0345");
    expect(t("quantum.distance.km", { n: 1234567 })).toBe("1\u00a0234\u00a0567 km");
    expect(listed(["Vol", "Combat", "Ops"])).toBe("Vol, Combat et Ops");
    expect(listedOr(["382", "392", "802"])).toBe("382, 392 ou 802");
    showWords("ar", []);
    expect(whole(12345)).toMatch(/^12.345$/);
    showWords("not a language", []);
    expect(whole(12345)).toBe("12,345");
  });

  it("leaves a page nobody chose a language for exactly as it was", () => {
    // Thousands and dates as the browser writes them, and a point in decimals (decision 326.4).
    const browser = new Intl.NumberFormat().format(12345);
    expect([whole(12345), fixed(10.46, 1)]).toEqual([browser, "10.5"]);
    expect(when(0, { hour: "2-digit", minute: "2-digit" })).toBe(new Date(0).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }));
    expect([num(1234.5, 1), num(-0.04, 1), auec(9850), auec(1_240_000), speedIn(210, "ms"), ago(0, 65_000)]).toEqual([
      "1234.5", "0.0", "9,850", "1.24M", { value: "210", unit: "m/s" }, "1m ago",
    ]);
    expect(clock(Date.UTC(2026, 0, 1, 13, 5, 9))).toMatch(/^\d\d:05:09/);
    expect(chipOf({ master_mode: "NAV" })).toEqual({ text: "NAV", cls: "nav" });
    expect(chipOf({ stealth: true })).toEqual({ text: "STL", cls: "scm" });
  });

  it("has a made-up language that shows what's cut off and what was never a key", async () => {
    expect(await showLanguage(MADE_UP)).toBe(true);
    expect(lang.tag).toBe(MADE_UP);
    expect(t("settings.title")).toBe("[Séttíñgs····]");
    expect(t("mode.nav")).toBe("ÑÁV"); // three letters of room: only accented
    expect(t("update.get", { version: "1.7.0" })).toBe("[Üþðáté 1.7.0····]");
    expect(whole(12345)).toBe("12,345");
  });

  it("stays as it was for a language it doesn't come in", async () => {
    expect(await showLanguage("tlh")).toBe(false);
    expect(await showLanguage("<script>")).toBe(false);
    expect(lang.tag).toBe("en");
  });
});

describe("a language file's contents", () => {
  it("are rebuilt: keys with text, and nothing else", () => {
    const made = table({ "settings.title": "Paramètres", "Bad Key": "x", "a.b": 5, "c.d": { e: "f" }, __proto__: { "x.y": "z" }, "e.f": "x".repeat(5000) })!;
    expect(Object.keys(made)).toEqual(["settings.title"]);
    expect(Object.getPrototypeOf(made)).toBeNull();
    for (const bad of [null, "text", 5, ["a"], undefined]) expect(table(bad)).toBeNull();
  });
});

describe("the languages Starglance comes in", () => {
  it("are English and the ten the game has", () => {
    expect(LANGUAGES.map((l) => l.tag)).toEqual(["en", "de", "fr", "it", "es", "es-419", "pt-BR", "ja", "ko", "zh-Hans", "zh-Hant"]);
    for (const l of LANGUAGES) expect(Intl.getCanonicalLocales(l.tag)[0], l.tag).toBe(l.tag);
    expect(new Set(LANGUAGES.map((l) => l.game)).size).toBe(LANGUAGES.length);
  });

  it("finds the nearest to what a browser asks for", () => {
    const tag = (asked: string) => nearest(asked)?.tag ?? null;
    expect(["fr", "fr-CA", "FR_fr", "de-AT", "pt", "pt-PT", "pt-BR", "it-CH"].map(tag)).toEqual(["fr", "fr", "fr", "de", "pt-BR", "pt-BR", "pt-BR", "it"]);
    expect(["es", "es-ES", "es-MX", "es-419", "es-US"].map(tag)).toEqual(["es", "es", "es-419", "es-419", "es-419"]);
    expect(["zh", "zh-CN", "zh-TW", "zh-HK", "zh-Hant", "zh-Hans-TW", "zh-SG"].map(tag)).toEqual(["zh-Hans", "zh-Hans", "zh-Hant", "zh-Hant", "zh-Hant", "zh-Hans", "zh-Hans"]);
    expect(["nl", "", "../etc", "en-GB"].map(tag)).toEqual([null, null, null, "en"]);
    expect(firstOf(["nl-NL", "fr-BE", "en"])?.tag).toBe("fr");
    expect(firstOf(["nl"])).toBeNull();
  });

  it("reads a language's gaps from the one it's based on", () => {
    expect([chain("es-419"), chain("fr"), chain("en"), chain("xx")]).toEqual([["es-419", "es"], ["fr"], [], []]);
  });
});
