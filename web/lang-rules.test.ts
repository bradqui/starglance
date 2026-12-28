import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { plainWords, wordy } from "./lang-scan";
import en from "./src/lang/en.json";
import notYet from "./lang-not-yet.json";
import { DESIGNS } from "./src/lib/designs";
import { asks, parse } from "./src/lib/lang/message";
import { FONT_IDS, fontName, fontOf } from "./src/lib/look/fonts";
import { READY } from "./src/lib/look/ready";
import { THEMES } from "./src/lib/themes";

// The page's words live in web/src/lang/en.json, and code shows them with t() (decisions
// 326.1 to 326.3; docs/UI.md, "Words in other languages"). What a test can hold of that:
// a file moved to keys has no words written into it, every key is used and is given the
// values its message asks for, and nothing draws a string as HTML.
//
// lang-not-yet.json lists the files from before this, not moved yet. It only gets shorter:
// take a file off it in the pull request that moves it. A new file never goes on it.
//
// Tools is the one exception, while it's still being built in other pull requests: its
// folder waits as a whole (the entry ending in "/"), new files in it too, and a tool's new
// file outside that folder (lib/<tool>.ts) may be added by name. All of Tools is moved in
// one pass, and the exception goes with it.
const SRC = resolve(__dirname, "src");
const files = (readdirSync(SRC, { recursive: true }) as string[])
  .map((f) => f.replaceAll("\\", "/"))
  .filter((f) => /\.(svelte|ts)$/.test(f) && !/\.(test|d)\.ts$/.test(f) && !f.startsWith("showcase/") && !f.startsWith("lang/"))
  .sort()
  .map((file) => ({ file, text: readFileSync(resolve(SRC, file), "utf8") }));

/** A table's names that the scanner reads as words: each kept as it is, and nothing else in its file. */
const named = (names: string[]): string[] => [...new Set(names)].filter(wordy);
const typefaces = (f: { display: string; body: string; mono: string }): string[] => [f.display, f.body, f.mono];
/** What a player's file holds in English today, as if they had typed it. */
const SAVED = "is saved into a player's file in English as if they had typed it, and what's saved is the maintainer's decision to make";

/** Words that stay as they're written, with why. A file's entry is how each one starts (`*` is
 *  the whole file), or `names`: a table's names, each kept whole. */
const KEPT: Record<string, { why: string; starts?: string[]; names?: string[] }> = {
  "components/Customize.svelte": {
    why: "the notice CIG asks fan sites to carry, in CIG's own words, the name of its badge, and the names of who drew the item icons",
    starts: ["This is an unofficial Star Citizen fan site", "Made by the Community", "Delapouite", "Lorc"],
  },
  "components/custom/Library.svelte": { why: `the title a new group or text block is given ${SAVED} (the library lists them by custom.part.group and custom.part.note)`, names: ["Group", "Text"] },
  "components/look/ThemeStage.svelte": { why: "a made-up ship's name in the theme editor's sample of a page: a ship's name is the game's, alike in every language", names: ["Cutlass Black"] },
  "lib/actions/crew.ts": {
    why: "a crew page's English name, which its id is built from (crew-flight) and its `name` holds, as a page in a player's file does: what ids and saved names hold is the maintainer's decision to make, and the page is shown by crew.page.<name>",
    names: ["Flight", "Power", "Shields", "More"],
  },
  "lib/actions/info.ts": { why: "SYNONYMS: English words a player may type when searching for an action, matched against the game's own English labels and never shown", names: ["push to talk", "flight / systems ready"] },
  "lib/cargo.ts": {
    why: "the agent's own name for the place of what you carry (agent/starglance/toolledger.py, ME), as a thing's `place` holds it: data that's compared and sent back, never shown (the page says ledger.me, through placeSaid)",
    names: ["On me"],
  },
  "lib/custom/model.ts": { why: `the name a layout with none is given ${SAVED}`, names: ["New layout", "Layout"] },
  "lib/custom/sample.ts": { why: "made-up game data for previews (a ship, places, contracts, an injury): the game's own words, which come from the game's files and aren't the page's to translate", starts: ["*"] },
  "lib/custom/starters.ts": {
    why: `a ready-made layout's name and its groups' titles, each of which ${SAVED}: the starters are shown by starter.<id>.name`,
    names: ["Flight", "Combat", "On foot", "Ship", "Hydrogen", "Quantum", "Ground", "Speed and G", "Vitals"],
  },
  "lib/designs.ts": { why: "typefaces' names, as their makers spell them and as CSS asks for them", names: named(DESIGNS.flatMap((d) => typefaces(d.fonts))) },
  "lib/holo/engine.ts": {
    why: "FleetYards' own names for kinds of hardpoint, which are compared and never shown, and two errors for whoever reads the console: every failure here is caught and the generic ship drawn (the player reads holo.note.*)",
    names: ["Turret", "Missile", "the worker stopped", "no landed model"],
  },
  "lib/holo/lean.ts": { why: "an option's name in the meshoptimizer library's own spelling", names: ["Permissive"] },
  "lib/holo/models.ts": { why: "an error for whoever reads the console: the engine catches it and draws the generic ship, and nothing shows its words", names: ["FleetYards asked for a pause"] },
  "lib/holo/paint.ts": {
    why: "an error for whoever reads the console: the engine catches it and says the painted ship didn't load, and nothing shows its words (the player reads spacedock.unpainted.failed and spacedock.livery.note.failed)",
    names: ["no hull to paint"],
  },
  "lib/holo/spots.ts": {
    why: "the game's own words for kinds of ship part, as the agent sends them (agent/starglance/shipfacts.py, KINDS): ids that say which parts are outside the hull, compared and never shown (the page says spacedock.kind.<it>)",
    names: ["Turret", "Missile", "Bomb", "Container"],
  },
  "lib/lang/languages.ts": { why: "each language's name, in its own language and in English for the project's lists", starts: ["*"] },
  "lib/loot.ts": {
    why: `what a line of a list keeps for a kind of place to loot at (spec decisions 369.3 and 379.2: the text is kept), which ${SAVED}: the page shows them by market.loot.kind.<id> and market.loot.one.<id> (lootPlaceSaid)`,
    names: ["Contested zones", "Distribution centers", "Onyx Facilities", "Orbital laser platforms", "Farro Data Centers", "Lazarus complexes", "QV Breaker Stations", "QV Extraction Stations", "QV Logistics Stations", "Siege of Orison", "Contested zone, "],
  },
  "lib/look/fonts.ts": { why: "typefaces' names, as their makers spell them, as CSS asks for them and as the picker lists them", names: named(FONT_IDS.flatMap((id) => [fontOf(id).family, fontName(id)])) },
  "lib/look/model.ts": { why: `the name a theme with none is given ${SAVED}`, names: ["Theme"] },
  "lib/look/ready.ts": { why: "the ready-made themes' names, which are names like a built-in theme's and become the name of the theme a player makes from one", names: named(READY.map((r) => r.name)) },
  "lib/pictures.ts": { why: "an error for whoever reads the console, as lib/holo/models.ts has it: the page catches it and shows the section's tile, and nothing shows its words", names: ["FleetYards asked for a pause"] },
  "lib/sections.ts": {
    why: "two of the price lists' sections by the names the agent sends them under (shared/starglance_shared/prices.py): data, which a section is found by and never the page's own words",
    names: ["Ships and vehicles", "Commodities"],
  },
  "lib/spacedock.ts": {
    why: "the game's own words for kinds of ship part, as the agent sends them (agent/starglance/shipfacts.py, KINDS), and the one it gives a livery beside them (agent/starglance/spacedock.py): ids a mount is grouped and compared by and never shown (the page says spacedock.kind.<it>)",
    names: ["Turret", "Missile", "Bomb", "Shield", "Cooler", "Radar", "Container", "Module", "Livery"],
  },
  "lib/themes.ts": { why: "themes' names and short names (Starglance's own and the game's ship makers'), and typefaces' names: names, alike in every language", names: named(THEMES.flatMap((th) => [th.name, th.short, ...typefaces(th.fonts)])) },
};

const found = files.map(({ file, text }) => {
  const kept = KEPT[file];
  return { file, words: plainWords(file, text).filter((w) => !kept?.starts?.some((k) => k === "*" || w.text.startsWith(k)) && !kept?.names?.includes(w.text)) };
});
const waiting = new Set(notYet as string[]);
/** Whether a file is still waiting. Only whole files, by name: no folder waits (Tools' did until it was moved, decision 375.1). */
const waits = (file: string) => waiting.has(file);

describe("the page's words (docs/UI.md)", () => {
  it("finds the page's files", () => {
    expect(files.length).toBeGreaterThan(250);
  });

  it("tells words from code", () => {
    for (const s of ["Offline", "Log only", "Click to see the fleet.", "sending as Rook", "Start a … session", "Not started: try again"]) expect(wordy(s), s).toBe(true);
    for (const s of ["conn.live", "set-btn danger", "top left", "Escape", "M2 4h7M13 4h1", "Content-Type", "application/json", "/api/agent/update", "translateZ(0)", "0 0 16 16", "https://example.org/a b", "color: var(--text);"])
      expect(wordy(s), s).toBe(false);
  });

  it("has no words written into a file that was moved to keys", () => {
    const again = found.filter((f) => !waits(f.file) && f.words.length).map((f) => `${f.file}: ${f.words.map((w) => `[${w.where}] ${w.text}`).join(" | ")}`);
    expect(again, "put these in src/lang/en.json and show them with t()").toEqual([]);
  });

  it("lists as waiting only files that are, and only real ones", () => {
    const names = new Set(files.map((f) => f.file));
    expect([...waiting].filter((f) => !names.has(f)), "gone or renamed, or a folder: take it off lang-not-yet.json").toEqual([]);
    const done = found.filter((f) => waiting.has(f.file) && !f.words.length).map((f) => f.file);
    expect(done, "moved to keys: take it off lang-not-yet.json").toEqual([]);
    expect([...waiting]).toEqual([...waiting].sort());
  });

  it("keeps nothing that's gone", () => {
    for (const [file, { starts, names, why }] of Object.entries(KEPT)) {
      const words = plainWords(file, files.find((f) => f.file === file)!.text);
      expect(why.length, file).toBeGreaterThan(20);
      for (const s of starts ?? []) expect(words.some((w) => s === "*" || w.text.startsWith(s)), `${file}: ${s}`).toBe(true);
      for (const n of names ?? []) expect(words.some((w) => w.text === n), `${file}: ${n}`).toBe(true);
    }
  });

  it("never draws a string as HTML", () => {
    // A language file can come from anybody, so no string is ever markup (decision 326.2).
    expect(files.filter((f) => f.text.includes("{@html")).map((f) => f.file)).toEqual([]);
    // (The hologram's engine sets its own fixed canvas and loading bar, with no words in them.)
    expect(files.filter((f) => /\.innerHTML\b|insertAdjacentHTML|\.outerHTML\s*=/.test(f.text)).map((f) => f.file)).toEqual(["lib/holo/engine.ts"]);
  });

  // Keys in code: "a.key" written out, or built from a few choices (`conn.${state}`).
  const all = files.map((f) => f.text).join("\n");
  const written = new Set(all.match(/(?<=["'`])[a-z][a-z0-9]*(?:\.[a-z0-9_]+)+(?=["'`])/g));
  const built = [...all.matchAll(/`((?:[a-z0-9_.]|\$\{[^`{}]*(?:\{[^`{}]*\}[^`{}]*)*\})+)`/g)]
    .map((m) => m[1])
    .filter((s) => s.includes("${") && /^[a-z]/.test(s) && s.includes("."))
    .map((s) => new RegExp(`^${s.split(/\$\{[^`{}]*(?:\{[^`{}]*\}[^`{}]*)*\}/).map((part) => part.replaceAll(".", "\\.")).join("[a-z0-9_]+")}$`));

  // An error's key is built from the code the hub or the agent sent (`error.${code}`,
  // lib/told.ts), and a code has dots of its own, which a built key's pattern doesn't take
  // for one part. Such a key is used when one of the two lists of codes has its code, and
  // only then (decision 341.1; tests/test_error_words.py and lang-errors.test.ts hold the
  // rest), so an `error.` key nothing sends is still found here.
  const sent = new Set(["hub/starglance_hub", "agent/starglance"].flatMap((dir) => Object.keys(JSON.parse(readFileSync(resolve(__dirname, "..", dir, "error_codes.json"), "utf8")) as Record<string, string>)));
  const coded = (k: string) => k.startsWith("error.") && sent.has(k.slice("error.".length)) && all.includes("`error.${code}`");

  // The Windows app's tray menu, window titles and boxes say keys too (decision 344.5), and
  // so do the pages written in Python: the pairing page (the same list) and the hub's
  // message pages (decision 374.2). agent/starglance/words.py and hub/starglance_hub/words.py
  // list every one they use, and tests/agent/test_words.py and tests/hub/test_words.py hold
  // that each is said somewhere and is a plain message in every language.
  const said = (file: string) => readFileSync(resolve(__dirname, file), "utf8").match(/(?<=^ {4}")[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+(?=": )/gm) ?? [];
  const app = new Set([...said("../agent/starglance/words.py"), ...said("../hub/starglance_hub/words.py")]);

  it("uses every key", () => {
    expect(app.size).toBeGreaterThan(70);
    for (const start of ["tray.", "appwin.", "pair.", "hubpage."]) expect([...app].some((k) => k.startsWith(start)), start).toBe(true);
    const unused = Object.keys(en).filter((k) => !written.has(k) && !app.has(k) && !built.some((re) => re.test(k)) && !coded(k));
    expect(unused, "no code shows these: take them out of en.json, and out of every other language").toEqual([]);
  });

  it("gives a message the values it asks for", () => {
    const words = en as Record<string, string>;
    const missing: string[] = [];
    for (const { file, text } of files) {
      for (const m of text.matchAll(/\b(?:t|maybe|parts)\(\s*"([a-z0-9_.]+)"\s*(,\s*\{([^{}]*)\})?\s*\)/g)) {
        if (!(m[1] in words)) continue;
        const given = new Set((m[3] ?? "").split(",").map((p) => p.trim().split(/[:\s]/)[0]).filter(Boolean));
        for (const v of asks(parse(words[m[1]])!).values) if (!given.has(v)) missing.push(`${file}: t("${m[1]}") needs ${v}`);
      }
    }
    expect(missing).toEqual([]);
  });
});
