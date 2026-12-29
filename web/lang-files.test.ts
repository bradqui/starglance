import { existsSync, readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { NO_CAUTION } from "./src/lib/alerts";
import { DESIGNS } from "./src/lib/designs";
import { CATEGORIES } from "./src/lib/format";
import { PANEL_IDS, presetKey, PRESETS, SPANS } from "./src/lib/panels";
import { CLOCKWISE } from "./src/lib/shields";
import { THEMES } from "./src/lib/themes";
import { LIGHT_KEYS } from "./src/lib/types";
import en from "./src/lang/en.json";
import notes from "./src/lang/notes.json";
import { lockedKeys } from "./lang";
import { hidden } from "./src/lib/lang/hidden";
import { KEY } from "./src/lib/lang/lang.svelte";
import { LOCKED } from "./src/lib/lang/locked";
import { language, LANGUAGES } from "./src/lib/lang/languages";
import { asks, fits, parse, pluralCases } from "./src/lib/lang/message";

// Every language file is held to the English one (decision 326.1): a key English has, a
// message the reader takes, the same values and tags, plurals that language really has, the
// room a short word is given, and nothing in it but text.
const DIR = resolve(__dirname, "src/lang");
const english = en as Record<string, string>;
const about = notes as Record<string, { note?: string; max?: number; locked?: boolean; same?: boolean }>;
const tags = readdirSync(DIR).filter((f) => f.endsWith(".json") && f !== "notes.json").map((f) => f.slice(0, -5));
const read = (tag: string) => JSON.parse(readFileSync(resolve(DIR, `${tag}.json`), "utf8")) as Record<string, unknown>;
const length = (s: string) => [...new Intl.Segmenter().segment(s)].length;
// (What never belongs in a string, the project's or a player's own: lib/lang/hidden.ts.)

describe("the English file", () => {
  it("has keys of one shape, none the start of another", () => {
    const keys = Object.keys(english);
    expect(keys.length).toBeGreaterThan(150);
    expect(keys.filter((k) => !KEY.test(k))).toEqual([]);
    // (So the file can always be turned into a nested one for a translation site.)
    const starts = new Set<string>();
    for (const k of keys) for (let dot = k.indexOf("."); dot > 0; dot = k.indexOf(".", dot + 1)) starts.add(k.slice(0, dot));
    expect(keys.filter((k) => starts.has(k))).toEqual([]);
  });

  it("has only messages the reader takes, within the room they're given", () => {
    for (const [k, text] of Object.entries(english)) {
      expect(typeof text === "string" && parse(text) !== null, k).toBe(true);
      expect(hidden(text), k).toBe(false);
      expect(text, k).toBe(text.trim());
      const max = about[k]?.max;
      if (max) expect(length(text), `${k} is longer than ${max}`).toBeLessThanOrEqual(max);
    }
  });

  it("has notes only for keys there are", () => {
    expect(Object.keys(about).filter((k) => !(k in english))).toEqual([]);
    for (const [k, n] of Object.entries(about)) expect(Object.keys(n).every((f) => ["note", "max", "locked", "same"].includes(f)), k).toBe(true);
  });

  it("has the words of every table that holds only ids", () => {
    // (No table carries words: they're looked up by id where they're drawn, and one without
    // its key would show nothing, or the key itself.)
    const missing: string[] = [];
    const need = (key: string) => {
      if (!english[key]) missing.push(key);
    };
    for (const d of DESIGNS) for (const part of ["name", "blurb"]) need(`design.${d.id}.${part}`);
    for (const th of THEMES) need(`theme.${th.id.toLowerCase()}.tagline`);
    for (const c of CATEGORIES) need(`activity.category.${c.id}`);
    for (const role of ["copilot", "engineer", "captain", "custom"]) need(`crew.role.${role}`);
    for (const id of PANEL_IDS) for (const part of ["title", "blurb"]) need(`panel.${id}.${part}`);
    for (const face of [...CLOCKWISE, "all"]) need(`shield.face.${face}`);
    for (const light of Object.keys(NO_CAUTION)) need(`warn.no_caution.${light}`);
    for (const p of PRESETS) for (const part of ["title", "blurb"]) need(`preset.${presetKey(p.id)}.${part}`);
    for (const s of SPANS) need(`span.${s.span}`);
    for (const light of LIGHT_KEYS) for (const part of ["code", "name"]) need(`warn.${part}.${light}`);
    for (const light of LIGHT_KEYS) need(`light.${light}`);
    for (const seat of ["pilot", "copilot", "gunner", "crew"]) need(`role.${seat}`);
    expect(missing).toEqual([]);
  });
});

describe("the strings only a supplied language may word", () => {
  // A language of the player's own never changes them (decision 345.1). The page knows
  // which they are from the build (web/lang.ts, `__LOCKED__`), not from the notes, which
  // aren't shipped.
  const locked = Object.keys(about).filter((k) => about[k].locked);

  it("are handed to the page by the build, every one and nothing else", () => {
    expect(locked.length).toBeGreaterThan(400);
    expect(lockedKeys()).toEqual(locked);
    expect(LOCKED && [...LOCKED]).toEqual(locked);
    for (const config of ["vite.config.ts", "vite.showcase.config.ts"]) expect(readFileSync(resolve(__dirname, config), "utf8"), config).toMatch(/plugins: \[[^\]]*\blang\(\)/);
  });

  it("include everything the dialog that opens a player's language file says about it", () => {
    // (No file can reword the dialog that checks it, the line that says whose it is, or
    // the question that removes it.)
    for (const k of ["language.open.title", "language.open.base.hint", "language.open.covers.hint", "language.open.locked", "language.open.dropped", "language.open.dropped_why", "language.open.nothing", "language.open.add", "share.open.name.by", "look.language.hint.own", "look.language.hint.own_unnamed", "look.language.own.remove_ask", "look.language.own.remove_yes"])
      expect(locked, k).toContain(k);
  });
});

// A name is said the same in every language (decision 422.1): the tools' names, marked
// `same` in the notes. Alone it's the English word, and a sentence whose English writes one
// out has it too.
const same = Object.keys(about).filter((k) => about[k].same);
const names = [...new Set(same.map((k) => english[k]))];
const says = (text: string, name: string) => new RegExp(`\\b${name}\\b`).test(text);
// English that has one of those words and means something else, so it's translated.
const NOT_THE_NAME = new Set([
  "refinery.new.place.label", // A refinery in the game: the place a job is at.
  "ledger.name.job", // A job at one of them.
]);

describe("a name every language says as English does", () => {
  it("is every tool's, and nothing that isn't a name", () => {
    expect(Object.keys(english).filter((k) => /^tool\.[a-z]+\.name$/.test(k))).toEqual(expect.arrayContaining(same));
    expect(Object.keys(english).filter((k) => /^tool\.[a-z]+\.name$/.test(k) && !about[k]?.same)).toEqual([]);
    // (One word, or a few, with nothing a sentence has: no values, no tags, no full stop.)
    for (const k of same) expect(english[k], k).toMatch(/^[A-Z][A-Za-z]*( [A-Z][A-Za-z]*)*$/);
    for (const k of NOT_THE_NAME) expect(names.some((name) => says(english[k] ?? "", name)), k).toBe(true);
  });
});

describe("every other language's file", () => {
  it("is one of the languages Starglance comes in", () => {
    expect(tags).toContain("en");
    expect(tags.filter((tag) => !language(tag))).toEqual([]);
    for (const l of LANGUAGES) if (l.base) expect(existsSync(resolve(DIR, `${l.base}.json`)) || !tags.includes(l.tag), l.tag).toBe(true);
  });

  for (const tag of tags.filter((x) => x !== "en")) {
    describe(tag, () => {
      const words = read(tag);
      const categories = (ordinal: boolean) => new Intl.PluralRules(tag, { type: ordinal ? "ordinal" : "cardinal" }).resolvedOptions().pluralCategories;

      it("has only keys English has", () => {
        expect(Object.keys(words).filter((k) => !(k in english))).toEqual([]);
      });

      it("says how many strings it still lacks", () => {
        // A string a language lacks is shown in English and fails nothing (decision 375.2;
        // docs/LANGUAGES.md): this only says so, where whoever runs the tests reads it. A
        // language that starts from another holds only what it says differently, so the
        // two together lack nothing.
        const base = language(tag)?.base;
        const lacks = base ? [] : Object.keys(english).filter((k) => !(k in words));
        if (lacks.length) console.warn(`${tag}: ${lacks.length} to translate, in English until then (uv run python tools/words.py missing ${tag})`);
      });

      it("says a name as English does, alone and in a sentence", () => {
        const wrong: string[] = [];
        for (const k of same) if (k in words && words[k] !== english[k]) wrong.push(`${k}: a name, so "${english[k]}" here too`);
        for (const [k, text] of Object.entries(words)) {
          if (!(k in english) || same.includes(k) || NOT_THE_NAME.has(k) || typeof text !== "string") continue;
          for (const name of names) if (says(english[k], name) && !says(text, name)) wrong.push(`${k}: the English names ${name}, a tool, and this doesn't`);
        }
        expect(wrong).toEqual([]);
      });

      it("has messages that fit the English ones", () => {
        const wrong: string[] = [];
        for (const [k, text] of Object.entries(words)) {
          if (!(k in english)) continue;
          const m = typeof text === "string" ? parse(text) : null;
          const e = parse(english[k])!;
          if (m === null) wrong.push(`${k}: not a message`);
          else if (!fits(m, e)) wrong.push(`${k}: uses a value or a tag the English doesn't have`);
          else if ([...asks(e).tags].some((x) => !asks(m).tags.has(x))) wrong.push(`${k}: lost a tag the English has`);
          else if (hidden(text as string)) wrong.push(`${k}: has a character that can't be seen`);
          else if (text !== (text as string).trim()) wrong.push(`${k}: starts or ends with a space`);
          else if (about[k]?.max && length(text as string) > about[k].max!) wrong.push(`${k}: longer than ${about[k].max}`);
          else for (const p of pluralCases(m)) for (const c of p.cases) if (!categories(p.ordinal).includes(c)) wrong.push(`${k}: ${tag} has no plural "${c}"`);
        }
        expect(wrong).toEqual([]);
      });
    });
  }
});
