import { describe, expect, it } from "vitest";
import { readyDeck } from "../actions/defaults";
import type { DeckPage } from "../actions/model";
import { iconFor, shortName } from "../actions/info";
import { MAX_LAYOUTS, SCREEN_IDS, type CustomLayout } from "../custom/model";
import { STARTERS, starter } from "../custom/starters";
import { buildTheme } from "../look/build";
import { READY } from "../look/ready";
import { parseTheme } from "../look/model";
import { defaultPrefs, parsePrefs } from "../prefs.svelte";
import { actionsIn, coverLayout, coverPage, plainButtons } from "./buttons";
import { fileName, FORMAT, fromText, MAX_PACKED, MAX_PICTURE, MAX_TEXT, openFile, pack, toText, unpack, type Doc } from "./file";
import { compare, lookFor, merge, type Choice, type Made } from "./restore";
import { rooted } from "./shot";

const doc = (d: Partial<Doc>): Doc => ({ kind: "backup", version: "1.7.0", layouts: [], themes: [], pages: [], look: null, ...d });
const blob = async (text: string) => new Blob([await pack(text)]);
const raw = (d: object) => JSON.stringify({ starglance: "layout", format: FORMAT, version: "1.7.0", ...d });
const button = (o: object) => ({ id: "b", kind: "action", button: "button", action: null, x: 0, y: 0, w: 4, h: 3, ...o });
const page = (id: string, name: string, items: object[] = []): DeckPage => ({ id, name, cols: 6, rows: 4, items: items as DeckPage["items"] });
const themes = () => READY.map((t, i) => parseTheme({ ...t, id: `t-mine${i}` })!);

describe("a file there and back", () => {
  it("holds a layout whole, and nothing about whose it is", async () => {
    for (const s of STARTERS)
      for (const screen of SCREEN_IDS) {
        const l = { ...starter(s.id, screen, { fleet: true }), hidden: true, mood: "newer" } as CustomLayout;
        const back = await openFile(await blob(toText(doc({ kind: "layout", layouts: [l], by: " Rook " }))));
        expect(back).toMatchObject({ kind: "layout", by: "Rook", dropped: 0, look: null, pages: [] });
        const got = back.layouts[0];
        expect(got.parts.map(({ id: _, in: _in, ...p }) => p)).toEqual(l.parts.map(({ id: _, in: _in, ...p }) => p));
        expect(got.parts.map((p) => !!p.in)).toEqual(l.parts.map((p) => !!p.in));
        expect(got).not.toHaveProperty("hidden");
        expect(got).not.toHaveProperty("mood");
        // (Ids are made from the time.)
        expect(got.id).toBe("l1");
        for (const p of l.parts) expect(JSON.stringify(got)).not.toContain(`"${p.id}"`);
      }
  });
  it("never has the look settings, the Actions pages or a date in a shared one", () => {
    const text = toText(doc({ kind: "theme", themes: [themes()[0]], look: defaultPrefs(), pages: [page("p", "Mine")], made: 5 }));
    expect(Object.keys(JSON.parse(text)).sort()).toEqual(["format", "starglance", "themes", "version"]);
  });
  it("holds a theme that draws the same", async () => {
    for (const t of themes()) {
      const [back] = (await openFile(await blob(toText(doc({ kind: "theme", themes: [t] }))))).themes;
      // (`rev` counts the themes built.)
      const drawn = (x: typeof t) => JSON.stringify({ ...buildTheme(x), id: "", mine: { ...buildTheme(x).mine, rev: "" } });
      expect(drawn(back)).toBe(drawn(t));
    }
  });
  it("holds a backup of everything, a newer version's settings too", async () => {
    const all = doc({ made: 1_797_980_000_000, layouts: [{ ...starter("flight", "desktop"), mood: "newer" } as CustomLayout], themes: themes(), pages: readyDeck().pages, look: parsePrefs({ ...defaultPrefs(), speedUnit: "kmh" }) });
    const back = await openFile(await blob(toText(all)));
    expect(back).toEqual({ ...all, dropped: 0 });
  });
  it("is small, and gets a name Windows takes", async () => {
    expect((await pack(toText(doc({ layouts: STARTERS.map((s) => starter(s.id, "desktop")), themes: themes() })))).length).toBeLessThan(12_000);
    expect(fileName('  Rook\'s <"best">: a/b\\c|? ', "layout")).toBe("Rook's best a b c layout.starglance");
    expect(fileName("...", "theme")).toBe("Starglance theme.starglance");
    expect(fileName("", "backup", new Date(2026, 0, 5))).toBe("Starglance backup 2026-01-05.starglance");
  });
});

describe("a file made to do harm", () => {
  const refused = async (data: BlobPart, why: RegExp) => expect(openFile(new Blob([data]))).rejects.toThrow(why);
  it("is refused when it's something else, cut off or damaged", async () => {
    const good = await pack(raw({ layouts: [starter("flight", "desktop")] }));
    for (const junk of ["", "hello", "{", "[]", "null", "1", '"x"', "{}", '{"starglance":"exe","format":1}', raw({}), raw({ layouts: "x" }), raw({ layouts: [null] }), raw({ format: "1", layouts: [starter("flight", "desktop")] })])
      await refused(junk, /isn't a Starglance file/);
    await refused(good.slice(0, good.length >> 1), /isn't a Starglance file/);
    const bent = good.slice();
    bent[bent.length >> 1] ^= 0xff;
    await refused(bent, /isn't a Starglance file/);
    await refused(new Uint8Array([0x4d, 0x5a, 0x90, 0, 0xff, 0xfe]), /isn't a Starglance file/);
    await refused('{"starglance":"backup","format":1}', /nothing in this backup/);
  });
  it("says so when it's from a newer Starglance", () => refused(raw({ format: FORMAT + 1 }), /newer version/));
  it("isn't read past the limits, packed or unpacked", async () => {
    await refused(new Uint8Array(MAX_PACKED + 1), /too big/);
    // Half a gigabyte of zeros would pack this small too: it stops at the limit.
    const bomb = await pack(" ".repeat(MAX_TEXT + 10));
    expect(bomb.length).toBeLessThan(10_000);
    await expect(unpack(bomb)).rejects.toThrow(/too big/);
  });
  it("isn't followed down however deep it goes", () => {
    const deep = "[".repeat(1_000_000) + "]".repeat(1_000_000);
    expect(() => fromText(`${raw({}).slice(0, -1)},"layouts":${deep}}`)).toThrow(/isn't a Starglance file/);
    expect(() => fromText(raw({ by: '\\"[[[['.repeat(40), layouts: [starter("flight", "desktop")] }))).not.toThrow();
  });
  it("puts nothing on the page but values the page knows", () => {
    const bad = `"><img src=x onerror=alert(1)><script>alert(1)</script>`;
    const got = fromText(
      raw({
        version: bad,
        by: `\u202e${bad}\u0000`,
        layouts: [{ id: bad, name: bad, screen: bad, when: bad, css: bad, parts: [button({ id: bad, title: bad, icon: bad, action: bad, treatment: bad, style: bad, onclick: bad }), { kind: "html", html: bad }] }],
        themes: [{ id: bad, name: bad, design: "glass", base: bad, css: bad, fonts: { display: bad }, dark: { colors: { bg: bad, accent: "url(https://example.org)" }, page: { fill: { kind: "linear", stops: [bad, bad] }, pattern: { id: bad, color: bad } } }, light: 4 }],
        pages: [page("x", bad)],
        look: { theme: bad },
      }),
    );
    expect(got).toMatchObject({ version: "", pages: [], look: null, dropped: 1 });
    // Its words are the only text left, as plain text of a set length.
    const { name, parts, ...layout } = got.layouts[0];
    const [{ title, ...part }] = parts;
    for (const words of [name, title!, got.by!, got.themes[0].name]) expect([...words].length).toBeLessThanOrEqual(40);
    expect(JSON.stringify([layout, part, { ...got.themes[0], name: "" }])).not.toMatch(/img|script|url|alert/);
    expect(part).toMatchObject({ action: null, button: "button" });
  });
  it("can't pass off the language's own names as ours", () => {
    const got = fromText(`{"starglance":"layout","format":1,"__proto__":{"own":1},"layouts":[{"name":"X","parts":[${JSON.stringify(button({ action: "constructor", icon: "constructor" }))}]}]}`);
    expect(({} as { own?: number }).own).toBeUndefined();
    expect(shortName("constructor")).toBe("constructor");
    expect(iconFor("constructor", "constructor")).toBe("dot");
    expect(actionsIn(got.layouts[0], () => undefined, false)[0].says).toBe("constructor");
  });
  it("keeps to the limits on how many", () => {
    const many = fromText(JSON.stringify({ starglance: "backup", format: 1, layouts: Array.from({ length: 90 }, (_, i) => ({ ...starter("flight", "desktop"), id: `l${i}` })), themes: Array.from({ length: 90 }, () => themes()[0]), pages: Array.from({ length: 90 }, (_, i) => page(`p${i}`, "P")) }));
    expect([many.layouts.length, many.themes.length, many.pages.length, many.dropped]).toEqual([40, 40, 40, 150]);
    expect(fromText(raw({ layouts: Array.from({ length: 9 }, () => starter("flight", "desktop")) })).layouts).toHaveLength(1);
  });
});

describe("the buttons in someone's layout", () => {
  const layout = (parts: object[]) => fromText(raw({ layouts: [{ name: "X", parts }] })).layouts[0];
  it("have a cover for what can't be undone, whatever the file says", () => {
    const l = coverLayout(
      layout([
        button({ action: "v_eject", title: "Lights", treatment: "tap" }),
        button({ button: "toggle", action: "respawn", x: 5 }),
        button({ button: "rocker", action: "v_lights_on", action2: "v_eject", x: 10 }),
        button({ button: "guarded", action: "v_eject", x: 15 }),
        button({ action: "v_lights", x: 20, treatment: "arm" }),
      ]),
    );
    expect(l.parts.map((p) => p.kind === "action" && [p.button, p.action, p.action2, p.treatment])).toEqual([
      ["guarded", "v_eject", undefined, undefined],
      ["guarded", "respawn", undefined, undefined],
      ["guarded", "v_eject", undefined, undefined],
      ["guarded", "v_eject", undefined, undefined],
      ["button", "v_lights", undefined, "arm"],
    ]);
    const items = coverPage(page("p", "P", [button({ kind: "button", action: "v_eject", treatment: "tap" }), button({ kind: "button", action: "v_lights" })])).items;
    expect(items.map((i) => i.kind)).toEqual(["guarded", "button"]);
  });
  it("are listed by the game's names, with what the sender called them", () => {
    const l = layout([button({ action: "v_eject", title: "Lights" }), button({ action: "v_eject", title: "Doors", x: 5 }), button({ button: "rocker", action: "v_lights_on", action2: "v_gone", x: 10 })]);
    const game = new Map([["v_eject", { label: "Eject" }], ["v_lights_on", { label: "Lights On" }]]);
    const used = actionsIn(l, (n) => game.get(n) as never, true);
    expect(used.map((a) => [a.says, a.called, a.guarded, a.unknown])).toEqual([
      ["Eject", ["Lights", "Doors"], true, false],
      ["Lights On", [], false, false],
      ["v_gone", [], false, true],
    ]);
    expect(JSON.stringify(plainButtons(l))).not.toMatch(/Lights"|Doors/);
  });
});

describe("the picture in a shared file", () => {
  const picture = "data:image/jpeg;base64,/9j/4AAQ";
  const both = () => doc({ kind: "layout", layouts: [starter("flight", "desktop")], themes: [themes()[0]], picture });
  it("goes with a layout and its theme, for bots, and is never read here", () => {
    const text = toText(both());
    expect(JSON.parse(text).picture).toBe(picture);
    const back = fromText(text);
    expect([back.layouts.length, back.themes.length, back.dropped]).toEqual([1, 1, 0]);
    expect("picture" in back).toBe(false);
  });
  it("isn't in a backup, or there at all when it's too big", () => {
    expect(JSON.parse(toText({ ...both(), kind: "backup" }))).not.toHaveProperty("picture");
    expect(JSON.parse(toText({ ...both(), picture: picture.padEnd(MAX_PICTURE + 1, "A") }))).not.toHaveProperty("picture");
  });
  it("draws with the rules for the page's root too", () => {
    expect(rooted("html,body{a:b}html.fx .x{}@media print{html:not(.fx) .y{}}")).toBe("svg:where(:root),body{a:b}svg:where(:root).fx .x{}@media print{svg:where(:root):not(.fx) .y{}}");
    expect(rooted(".html{}.a-html .b{}[x=html]{}#html{}")).toBe(".html{}.a-html .b{}[x=html]{}#html{}");
  });
});

describe("restoring a backup", () => {
  const here = (m: Partial<Made> = {}): Made => ({ layouts: [], themes: [], pages: [], ...m });
  const flight = () => ({ ...starter("flight", "desktop"), id: "l-flight" });
  const all = (c: Choice) => () => c;

  it("brings everything to a new PC, by the ids it had", () => {
    const file = here({ layouts: [flight()], themes: themes(), pages: [page("p1", "Ship")] });
    const c = compare(file, here());
    const m = merge(c, here(), all("mine"));
    expect(m).toMatchObject({ layouts: file.layouts, themes: file.themes, pages: file.pages, replaced: 0, left: [] });
    expect(m.added).toEqual({ layouts: 1, themes: themes().length, pages: 1 });
    expect(compare(file, m).layouts[0].same).toBe(true);
    // Twice is once.
    expect(merge(compare(file, m), m, all("both")).added).toEqual({ layouts: 0, themes: 0, pages: 0 });
  });
  it("knows the same one under other ids, or with its parts in another order", () => {
    const l = flight();
    const again = { ...l, id: "l-other", parts: [...l.parts].reverse().map((p) => ({ ...p, id: `x${p.id}`, ...(p.in ? { in: `x${p.in}` } : {}) })) };
    const [it] = compare(here({ layouts: [again] }), here({ layouts: [l] })).layouts;
    expect(it.same).toBe(true);
  });
  it("asks about a different one, and does what's said", () => {
    const mine = here({ layouts: [flight()], pages: [page("p1", "Ship")] });
    const changed = { ...flight(), parts: flight().parts.slice(1) };
    const file = here({ layouts: [changed], pages: [page("zz", "Ship", [button({ kind: "button", action: "v_lights" })])] });
    const c = compare(file, mine);
    expect([c.layouts[0].same, c.layouts[0].mine?.id, c.pages[0].mine?.id]).toEqual([false, "l-flight", "p1"]);
    expect(merge(c, mine, all("mine"))).toMatchObject({ ...mine, replaced: 0 });
    const took = merge(c, mine, all("file"));
    expect(took).toMatchObject({ replaced: 2, layouts: [{ id: "l-flight" }], pages: [{ id: "p1" }] });
    expect(took.layouts[0].parts).toHaveLength(changed.parts.length);
    const both = merge(c, mine, all("both"));
    expect(both.layouts.map((l) => l.name)).toEqual(["Flight", "Flight 2"]);
    expect(both.pages.map((p) => p.name)).toEqual(["Ship", "Ship 2"]);
    expect(new Set(both.layouts.map((l) => l.id)).size).toBe(2);
    expect(both.ids.get("l-flight")).toBe(both.layouts[1].id);
  });
  it("never offers one that's here already against another", () => {
    const a = flight();
    const b = { ...flight(), id: "l-b", name: "Other", parts: [] };
    const c = compare(here({ layouts: [{ ...b, id: a.id }, a] }), here({ layouts: [a, b] })).layouts;
    expect(c.map((i) => [i.same, i.mine?.id])).toEqual([[true, "l-b"], [true, "l-flight"]]);
  });
  it("says what there's no room for", () => {
    const full = here({ layouts: Array.from({ length: MAX_LAYOUTS }, (_, i) => ({ ...flight(), id: `l${i}`, name: `L${i}` })) });
    const m = merge(compare(here({ layouts: [{ ...flight(), name: "One more" }] }), full), full, all("both"));
    expect(m.layouts).toEqual(full.layouts);
    expect(m.left).toEqual(["One more"]);
  });
  it("covers what can't be undone here too", () => {
    const m = merge(compare(here({ pages: [page("p", "P", [button({ kind: "button", action: "v_eject" })])] }), here()), here(), all("both"));
    expect(m.pages[0].items[0].kind).toBe("guarded");
  });
  it("shows what it showed, and never says yes to FleetYards", () => {
    const mine = here({ layouts: [flight()], themes: [themes()[0]] });
    const file = here({ layouts: [{ ...flight(), parts: [] }], themes: [{ ...themes()[0], radius: 31 }] });
    const m = merge(compare(file, mine), mine, all("both"));
    const now = defaultPrefs();
    const was = { ...now, layout: "custom" as const, custom: "l-flight", theme: themes()[0].id, shipModels: "real" as const, itemPictures: "on" as const };
    expect(lookFor(was, now, m)).toMatchObject({ layout: "custom", custom: m.layouts[1].id, theme: m.themes[1].id, shipModels: "ask", itemPictures: "ask" });
    expect(lookFor({ ...was, theme: "t-gone" }, now, m).theme).toBe(now.theme);
    expect(lookFor(was, { ...now, shipModels: "real" }, m)).toMatchObject({ shipModels: "real", itemPictures: "ask" });
    // The language is each browser's own choice: a file never changes it (decision 344.1).
    expect(lookFor({ ...was, lang: "de", langAsked: true }, { ...now, lang: "fr" }, m)).toMatchObject({ lang: "fr", langAsked: false });
    expect(lookFor({ ...was, lang: "de" }, now, m).lang).toBe("");
  });
});
