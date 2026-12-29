// Members' own looks in the fleet's views (decision 307.2): what comes from other people is
// rebuilt, one kept to yourself is never in it, and a card always has its number.
import { describe, expect, it } from "vitest";
import { parseLayout, type CustomLayout } from "../custom/model";
import { starter } from "../custom/starters";
import { DISPLAYS, type DisplayId } from "../parts/displays";
import { defaultPrefs, parsePrefs, type Prefs } from "../prefs.svelte";
import { fromText, toText } from "../share/file";
import { PRESETS } from "../panels";
import { CARD_READINGS, cardParts, fitOn, memberLook, MOST_SHOWN, ownCard, pageLayout, parseCardLook, parsePageLook, showingOf, wordless } from "./card";
import { PcLook, wornOn } from "./hub.svelte";
import { levelHint, LOOKS_LEVELS } from "./levels";
import { blankTheme, parseTheme, type CustomTheme } from "./model";
import { asFile, parseTheirs } from "./theirs";

const flight: CustomLayout = { ...starter("flight", "desktop", { name: "Flight" }), id: "l-1", when: "flight" };
const foot: CustomLayout = { ...starter("foot", "desktop", { name: "On foot" }), id: "l-2", when: "foot" };
const red: CustomTheme = { ...blankTheme("Red", "DRAK", "instrument"), id: "t-red", dark: { colors: { accent: "#ff0000" } } };
const prefs = (more: Partial<Prefs> = {}): Prefs => ({ ...defaultPrefs(), layout: "custom", custom: "auto", theme: "t-red", design: "instrument", matchShip: false, ...more });

describe("what this PC says it's showing", () => {
  it("names the layouts that can come up, flying first, and one instrument per reading", () => {
    const s = showingOf(prefs(), [foot, flight], [red], "desktop");
    expect(s).toMatchObject({ follow: false, theme: "t-red", design: "instrument", layout: "custom", custom: "auto", shows: ["l-1", "l-2"] });
    const readings = s.card.map((p) => p.reading);
    expect(readings).toContain("speed");
    expect(new Set(readings).size).toBe(readings.length);
    expect(readings.every((r) => CARD_READINGS.includes(r))).toBe(true);
  });

  it("never has one kept to yourself in it", () => {
    const kept = { ...flight, private: true as const };
    const s = showingOf(prefs(), [kept, foot], [{ ...red, private: true }], "desktop");
    expect(s.theme).toBe("");
    expect(s.shows).toEqual(["l-2"]);
    expect(s.card).toEqual(cardParts([foot]));
    expect(showingOf(prefs({ custom: "l-1" }), [kept, foot], [red], "desktop")).toMatchObject({ shows: [], card: [] });
  });

  it("has no instruments while a ready-made layout is on", () => {
    expect(showingOf(prefs({ layout: "center" }), [flight], [red], "desktop")).toMatchObject({ shows: [], card: [] });
  });

  it("has Grid's arrangement while that's on", () => {
    const full = PRESETS[1].layout;
    expect(showingOf(prefs({ layout: "grid", full }), [], [], "desktop").grid).toEqual(full);
    expect(showingOf(prefs({ layout: "deck", full }), [], [], "desktop")).not.toHaveProperty("grid");
  });

  it("takes the biggest one of a reading", () => {
    const part = (id: string, display: DisplayId, w: number) => ({ id, kind: "reading" as const, reading: "speed" as const, display, x: 0, y: 0, w, h: 6 });
    const l = { ...flight, parts: [part("a", "digital", 6), part("b", "dial", 12)] } as CustomLayout;
    expect(cardParts([l])).toEqual([{ reading: "speed", display: "dial" }]);
  });
});

describe("a member's look, as the hub sent it", () => {
  it("is rebuilt: only what a card knows, once, and nothing that isn't a setting", () => {
    const look = parseCardLook({
      at: 5, follow: false, theme: { ...red, css: "x{}", dark: { colors: { accent: "url(https://example.org/x)" } } }, page: "yes", save: { layouts: 2, themes: -1 },
      card: [
        { reading: "speed", display: "dial", style: "position:fixed", color: "red;}" },
        { reading: "speed", display: "ring" },
        { reading: "speed", display: "<b>" },
        { reading: "clock", display: "clock" },
        "x", null,
      ],
    })!;
    expect([...look.card.values()]).toEqual([{ reading: "speed", display: "dial" }]);
    expect(look).toMatchObject({ page: false, save: { layouts: 2, themes: 0 } });
    expect(JSON.stringify(look.theme)).not.toMatch(/example\.org|x\{\}/);
  });

  it("isn't anything when it isn't one", () => {
    for (const bad of [null, "x", [], 3]) expect(parseCardLook(bad)).toBeNull();
    expect(parseCardLook({ theme: "constructor" })!.theme).toBeNull();
    for (const bad of [null, {}, { layouts: "x" }, { layouts: [] }]) expect(parsePageLook(bad)).toBeNull();
    expect(parsePageLook({ custom: 4, layouts: Array(30).fill(flight) })).toMatchObject({ custom: "auto", layouts: { length: MOST_SHOWN } });
  });

  it("has Grid as they arranged it, rebuilt, or the usual one from a version that doesn't say", () => {
    const [a, b] = PRESETS[1].layout;
    const page = parsePageLook({ layout: "grid", layouts: [], grid: [{ ...b, css: "x" }, a, { id: "no-panel", span: 4 }, null] })!;
    expect(page.grid!.slice(0, 2).map((s) => s.id)).toEqual([b.id, a.id]);
    expect(JSON.stringify(page.grid)).not.toMatch(/css|no-panel/);
    const mine = prefs({ full: PRESETS[2].layout });
    expect(pageLayout(mine, false, null, page)).toEqual({ mode: "grid", grid: page.grid, note: null });
    expect(pageLayout(mine, false, null, parsePageLook({ layout: "grid", layouts: [] })).grid).toEqual(PRESETS[0].layout);
    expect(pageLayout(mine, true, null, page)).toEqual({ mode: "custom", grid: PRESETS[2].layout, note: null });
  });

  it("wears their theme, their ship's maker when they follow it, or what it always did", () => {
    const mine = prefs({ theme: "SL", design: "bold", matchShip: true });
    const theirs = parseCardLook({ theme: red, follow: false });
    expect(memberLook(mine, "DRAK_Cutlass_Black", theirs)).toMatchObject({ design: "instrument", theme: { id: "t-red" } });
    const follows = parseCardLook({ theme: red, follow: true });
    expect(memberLook({ ...mine, matchShip: false }, "ORIG_m80", follows)).toMatchObject({ design: "glass", theme: { id: "ORIG" } });
    expect(memberLook(mine, null, follows).theme.id).toBe("t-red");
    // Following with a built-in theme is how everybody starts.
    const plain = parseCardLook({ theme: "SL", design: "precision", follow: true });
    expect(plain!.theme).toBeNull();
    expect(memberLook({ ...mine, matchShip: false }, "ORIG_m80", plain)).toMatchObject({ design: "bold", theme: { id: "SL" } });
  });

  it("shows your own card with your instruments", () => {
    expect(ownCard(showingOf(prefs(), [flight], [red], "desktop"))!.card.get("speed")).toBeTruthy();
    for (const none of [null, {}, { card: [] }, { card: "x" }]) expect(ownCard(none)).toBeNull();
  });
});

describe("an instrument on a card", () => {
  it("fits, or isn't used", () => {
    expect(fitOn("dial", 120, 120)).toMatchObject({ under: 120 });
    expect(fitOn("dial", 40, 40)).toBeNull();
    for (const d of ["trend", "heart-trace", "heading-tape"] as DisplayId[]) expect(fitOn(d, 400, 400)).toBeNull();
  });
  it("leaves room for the number where it has none", () => {
    for (const d of Object.keys(DISPLAYS) as DisplayId[]) {
      const f = fitOn(d, 200, 200);
      if (f) expect(f.under < 200, d).toBe(wordless(d));
    }
    expect(fitOn("bar", 200, 70)).toBeNull();
  });
});

describe("your own look on the hub's page", () => {
  const own = { showing: { follow: false, theme: "DRAK", design: "holo", layout: "deck", custom: "auto" } };
  it("takes only what this version knows", () => {
    expect(wornOn(own)).toEqual({ matchShip: false, theme: "DRAK", design: "holo", layout: "deck", custom: "auto" });
    expect(wornOn({ showing: { theme: "toString", design: "x", layout: 3, follow: "yes", custom: "x".repeat(41) } })).toBeNull();
    expect(wornOn(null)).toBeNull();
  });
  it("matches the PC until something is picked in the browser", () => {
    const p = { ...defaultPrefs(), likePc: true };
    const pc = new PcLook();
    pc.follow(p, own);
    expect(p).toMatchObject({ theme: "DRAK", design: "holo", layout: "deck", likePc: true });
    const next = { showing: { ...own.showing, theme: "ORIG" } };
    pc.follow(p, next);
    expect(p).toMatchObject({ theme: "ORIG", likePc: true });
    p.theme = "SL";
    pc.follow(p, next);
    expect(p).toMatchObject({ theme: "SL", likePc: false });
    pc.follow(p, own);
    expect(p.theme).toBe("SL");
  });
  it("is on for a browser that never picked a look, and off for one that did", () => {
    expect(parsePrefs(null).likePc).toBe(true);
    expect(parsePrefs({ theme: "DRAK", design: "holo", layout: "grid" }).likePc).toBe(false);
    expect(parsePrefs({ theme: "DRAK", likePc: true }).likePc).toBe(true);
    expect(parsePrefs({ theirCards: false, theirView: false })).toMatchObject({ theirCards: false, theirView: false });
  });
});

describe("copies", () => {
  it("go through the readers a shared file does", () => {
    const got = parseTheirs({ layouts: [{ ...flight, private: true, html: "<b>" }, "x"], themes: [red, {}] });
    expect(got.layouts).toHaveLength(1);
    expect(JSON.stringify(got)).not.toMatch(/html|private/);
    expect(got.themes.length).toBeGreaterThan(0);
    expect(parseTheirs(null)).toEqual({ layouts: [], themes: [] });
    const f = asFile("Rook", { layout: got.layouts[0], theme: got.themes[0] });
    expect(f.name).toMatch(/\.starglance$/);
    expect(fromText(toText(f.doc))).toMatchObject({ kind: "layout", by: "Rook", layouts: [{ name: "Flight" }], themes: [{ name: "Red" }] });
  });
  it("a file never says that one is kept to yourself", () => {
    expect(parseLayout({ ...flight, private: true })!.private).toBe(true);
    expect(parseTheme({ ...red, private: true })!.private).toBe(true);
    const f = asFile("Rook", { layout: { ...flight, private: true }, theme: { ...red, private: true } });
    const back = fromText(toText(f.doc));
    expect([back.layouts[0].private, back.themes[0].private]).toEqual([undefined, undefined]);
  });
  it("every answer has its words", () => {
    for (const l of LOOKS_LEVELS) expect(levelHint(l.id, "Example Org")).toMatch(/\.$/);
  });
});
