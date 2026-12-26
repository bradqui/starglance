import { existsSync, readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { NO_CAUTION } from "./src/lib/alerts";
import { DESIGNS } from "./src/lib/designs";
import { CATEGORIES, LIGHT_NAMES, ROLE_NAMES } from "./src/lib/format";
import { ROLE_NAMES as CREW_ROLES } from "./src/lib/actions/crew";
import { COMPACT_PRESETS, PANEL_IDS, PANELS, presetKey, PRESETS, SPANS } from "./src/lib/panels";
import { FACE_LABEL } from "./src/lib/shields";
import { THEMES } from "./src/lib/themes";
import { LIGHT_KEYS } from "./src/lib/types";
import en from "./src/lang/en.json";
import notes from "./src/lang/notes.json";
import { KEY } from "./src/lib/lang/lang.svelte";
import { language, LANGUAGES } from "./src/lib/lang/languages";
import { asks, fits, parse, pluralCases } from "./src/lib/lang/message";

// Every language file is held to the English one (decision 326.1): a key English has, a
// message the reader takes, the same values and tags, plurals that language really has, the
// room a short word is given, and nothing in it but text.
const DIR = resolve(__dirname, "src/lang");
const english = en as Record<string, string>;
const about = notes as Record<string, { note?: string; max?: number; locked?: boolean }>;
const tags = readdirSync(DIR).filter((f) => f.endsWith(".json") && f !== "notes.json").map((f) => f.slice(0, -5));
const read = (tag: string) => JSON.parse(readFileSync(resolve(DIR, `${tag}.json`), "utf8")) as Record<string, unknown>;
const length = (s: string) => [...new Intl.Segmenter().segment(s)].length;
/** What never belongs in a string: control characters, ones that turn the text's direction
 *  around, and ones that can't be seen. (A no-break space is fine: French needs it.) */
const HIDDEN = /[\u0000-\u0008\u000B-\u001F\u007F-\u009F\u200B-\u200F\u202A-\u202E\u2060-\u2069\uFEFF]/;

describe("the English file", () => {
  it("has keys of one shape, none the start of another", () => {
    const keys = Object.keys(english);
    expect(keys.length).toBeGreaterThan(150);
    expect(keys.filter((k) => !KEY.test(k))).toEqual([]);
    // (So the file can always be turned into a nested one for a translation site.)
    expect(keys.filter((k) => keys.some((o) => o.startsWith(`${k}.`)))).toEqual([]);
  });

  it("has only messages the reader takes, within the room they're given", () => {
    for (const [k, text] of Object.entries(english)) {
      expect(typeof text === "string" && parse(text) !== null, k).toBe(true);
      expect(HIDDEN.test(text), k).toBe(false);
      expect(text, k).toBe(text.trim());
      const max = about[k]?.max;
      if (max) expect(length(text), `${k} is longer than ${max}`).toBeLessThanOrEqual(max);
    }
  });

  it("has notes only for keys there are", () => {
    expect(Object.keys(about).filter((k) => !(k in english))).toEqual([]);
    for (const [k, n] of Object.entries(about)) expect(Object.keys(n).every((f) => ["note", "max", "locked"].includes(f)), k).toBe(true);
  });

  it("says what the tables say, until their last reader is moved to keys", () => {
    for (const d of DESIGNS) expect([english[`design.${d.id}.name`], english[`design.${d.id}.blurb`]], d.id).toEqual([d.name, d.blurb]);
    for (const th of THEMES) expect(english[`theme.${th.id.toLowerCase()}.tagline`], th.id).toBe(th.tagline);
    for (const [k, name] of Object.entries(LIGHT_NAMES)) expect(english[`light.${k}`], k).toBe(name);
    for (const c of CATEGORIES) expect(english[`activity.category.${c.id}`], c.id).toBe(c.label);
    for (const [role, name] of Object.entries(CREW_ROLES)) expect(english[`crew.role.${role}`], role).toBe(name);
    for (const [k, name] of Object.entries(ROLE_NAMES)) expect(english[`role.${k}`], k).toBe(name);
    for (const id of PANEL_IDS) expect([english[`panel.${id}.title`], english[`panel.${id}.blurb`]], id).toEqual([PANELS[id].title, PANELS[id].blurb]);
    for (const [face, name] of Object.entries(FACE_LABEL)) expect(english[`shield.face.${face}`], face).toBe(name);
    for (const light of Object.keys(NO_CAUTION)) expect(english[`warn.no_caution.${light}`], light).toBeTruthy();
  });

  it("has the words of every table that holds only ids", () => {
    // (These tables' words are looked up by id where they're drawn: one without its key
    // would show nothing, or the key itself.)
    const missing: string[] = [];
    const need = (key: string) => {
      if (!english[key]) missing.push(key);
    };
    for (const p of [...PRESETS, ...COMPACT_PRESETS]) for (const part of ["title", "blurb"]) need(`preset.${presetKey(p.id)}.${part}`);
    for (const s of SPANS) need(`span.${s.span}`);
    for (const light of LIGHT_KEYS) for (const part of ["code", "name"]) need(`warn.${part}.${light}`);
    expect(missing).toEqual([]);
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

      it("has messages that fit the English ones", () => {
        const wrong: string[] = [];
        for (const [k, text] of Object.entries(words)) {
          if (!(k in english)) continue;
          const m = typeof text === "string" ? parse(text) : null;
          const e = parse(english[k])!;
          if (m === null) wrong.push(`${k}: not a message`);
          else if (!fits(m, e)) wrong.push(`${k}: uses a value or a tag the English doesn't have`);
          else if ([...asks(e).tags].some((x) => !asks(m).tags.has(x))) wrong.push(`${k}: lost a tag the English has`);
          else if (HIDDEN.test(text as string)) wrong.push(`${k}: has a character that can't be seen`);
          else if (text !== (text as string).trim()) wrong.push(`${k}: starts or ends with a space`);
          else if (about[k]?.max && length(text as string) > about[k].max!) wrong.push(`${k}: longer than ${about[k].max}`);
          else for (const p of pluralCases(m)) for (const c of p.cases) if (!categories(p.ordinal).includes(c)) wrong.push(`${k}: ${tag} has no plural "${c}"`);
        }
        expect(wrong).toEqual([]);
      });
    });
  }
});
