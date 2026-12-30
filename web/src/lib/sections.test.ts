import { describe, expect, it } from "vitest";
import settings from "../components/Customize.svelte?raw";
import credits from "../assets/sections/CREDITS.md?raw";
import en from "../lang/en.json";
import uex from "../../../shared/starglance_shared/uex.py?raw";
import { categorySaid, drawing, DRAWINGS, MATERIALS, SECTIONS, shortLabel } from "./sections";

const files = import.meta.glob("../assets/sections/*.svg", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
/** The credits' lines: file, title, page, author, section. */
const lines = [...credits.matchAll(/^\| `([^`]+)\.svg` \| \[([^\]]+)\]\((\S+)\) \| ([^|]+) \| ([^|]+) \|$/gm)].map((m) => m.slice(1));

describe("a section's tile", () => {
  it("has a drawing and a label of its own for every section we know", () => {
    const all = Object.keys(SECTIONS);
    for (const s of all) expect(drawing(s), s).toMatch(/^M[-\d]/);
    expect(new Set(all.map(drawing)).size).toBe(all.length);
    expect(new Set(all.map(shortLabel)).size).toBe(all.length);
  });
  it("is a label made from the name, with no drawing, for one we don't", () => {
    for (const s of ["9 New-Things", "Other", "constructor", ""]) expect(drawing(s), s).toBe(null);
    expect(["Ships and vehicles", "9 New-Things", "constructor", ""].map(shortLabel)).toEqual(["SHIP", "NEW", "CON", ""]);
  });
});

describe("the drawings' credit", () => {
  it("has every file, with its section, and nothing else", () => {
    expect(lines.map((l) => l[0]).sort()).toEqual(Object.keys(DRAWINGS).sort());
    expect(Object.fromEntries(lines.map((l) => [l[4], l[0]]))).toEqual(Object.fromEntries(Object.entries(SECTIONS).map(([s, x]) => [s, x.icon])));
  });
  it("is in each file too, so every copy of the app carries it", () => {
    for (const [file, title, page, author] of lines) {
      const svg = files[`../assets/sections/${file}.svg`];
      expect(svg).toContain(`"${title}" by ${author}, ${page}, CC BY 3.0, https://creativecommons.org/licenses/by/3.0/`);
      expect(page).toBe(`https://game-icons.net/1x1/${author.toLowerCase()}/${file}.html`);
    }
  });
  it("names every author in the settings", () => {
    // The names are the page's own and go into the sentence as a value, in every language.
    const said = /ICON_AUTHORS = \[([^\]]+)\]/.exec(settings)?.[1] ?? "";
    for (const author of new Set(lines.map((l) => l[3]))) expect(said).toContain(`"${author}"`);
    expect(settings).toContain('id="settings.credit.icons" values={{ authors: listed(ICON_AUTHORS) }}');
    expect(en["settings.credit.icons"]).toContain("{authors}");
  });
  it("covers files that are a shape in the page's color and nothing more", () => {
    for (const [path, svg] of Object.entries(files)) {
      expect(svg, path).toMatch(/^<!-- [^\n]+ -->\n<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg" viewBox="0 0 512 512"><path fill="currentColor" d="[^"<>]+"\/><\/svg>\n$/);
    }
  });
});

describe("the kinds of commodity", () => {
  it("have a word of the page's for each the agent sends, and only in their own section", () => {
    const kinds = [...(/^KINDS = \{([\s\S]*?)^\}/m.exec(uex)?.[1] ?? "").matchAll(/^ {4}"([^"]+)":/gm)].map((m) => m[1]);
    const words = Object.entries(en).filter(([k]) => k.startsWith("item.goods."));
    expect([...kinds, "Other"].sort()).toEqual(words.map(([, v]) => v).sort());
    for (const k of [...kinds, "Other"]) expect(categorySaid(MATERIALS, k)).toBe(k);
    expect(categorySaid(MATERIALS, "Something new")).toBe("Something new");
  });
});
