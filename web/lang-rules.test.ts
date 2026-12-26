import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { plainWords, wordy } from "./lang-scan";
import en from "./src/lang/en.json";
import notYet from "./lang-not-yet.json";
import { asks, parse } from "./src/lib/lang/message";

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

/** Words that stay as they're written, with why. A file's entry is how each one starts; `*` is the whole file. */
const KEPT: Record<string, { why: string; starts: string[] }> = {
  "components/Customize.svelte": {
    why: "the notice CIG asks fan sites to carry, in CIG's own words, the name of its badge, and the names of who drew the item icons",
    starts: ["This is an unofficial Star Citizen fan site", "Made by the Community", "Delapouite", "Lorc"],
  },
  "lib/lang/languages.ts": { why: "each language's name, in its own language and in English for the project's lists", starts: ["*"] },
};

const found = files.map(({ file, text }) => {
  const kept = KEPT[file]?.starts ?? [];
  return { file, words: plainWords(file, text).filter((w) => !kept.some((k) => k === "*" || w.text.startsWith(k))) };
});
const waiting = new Set(notYet as string[]);
const folders = [...waiting].filter((f) => f.endsWith("/"));
/** Whether a file is still waiting: listed by name, or in a folder that waits as a whole. */
const waits = (file: string) => waiting.has(file) || folders.some((d) => file.startsWith(d));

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
    expect(again, "put these in src/lang/en.json and show them with t() (a tool's own file may wait instead: add it to lang-not-yet.json)").toEqual([]);
  });

  it("lists as waiting only files that are, and only real ones", () => {
    const names = new Set(files.map((f) => f.file));
    const real = (f: string) => (f.endsWith("/") ? files.some((x) => x.file.startsWith(f)) : names.has(f));
    expect([...waiting].filter((f) => !real(f)), "gone or renamed: take it off lang-not-yet.json").toEqual([]);
    const done = found.filter((f) => waiting.has(f.file) && !f.words.length).map((f) => f.file);
    expect(done, "moved to keys: take it off lang-not-yet.json").toEqual([]);
    // A folder: only Tools', only while something in it has words, and nothing in it listed twice.
    expect(folders.filter((d) => d !== "components/tools/"), "only Tools waits as a folder").toEqual([]);
    expect(folders.filter((d) => !found.some((f) => f.file.startsWith(d) && f.words.length)), "moved to keys: take it off lang-not-yet.json").toEqual([]);
    expect([...waiting].filter((f) => folders.some((d) => f !== d && f.startsWith(d))), "its folder is waiting already").toEqual([]);
    expect([...waiting]).toEqual([...waiting].sort());
  });

  it("keeps nothing that's gone", () => {
    for (const [file, { starts }] of Object.entries(KEPT)) {
      const words = plainWords(file, files.find((f) => f.file === file)!.text);
      for (const s of starts) expect(words.some((w) => s === "*" || w.text.startsWith(s)), `${file}: ${s}`).toBe(true);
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

  it("uses every key", () => {
    const unused = Object.keys(en).filter((k) => !written.has(k) && !built.some((re) => re.test(k)));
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
