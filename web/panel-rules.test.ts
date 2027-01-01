import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, it } from "vitest";

// Every tool lines up with the top bar and keeps one gap and one padding (docs/UI.md, "Panels and cards"; decision
// NNN.1), because panels.css says both, and no page does. Something that has to differ is listed here with why.
const TOOLS = resolve(__dirname, "src/components/tools");
const files = (readdirSync(TOOLS, { recursive: true }) as string[])
  .map((f) => f.replaceAll("\\", "/"))
  .filter((f) => /\.(svelte|css)$/.test(f) && f !== "panels.css")
  .map((file) => ({ file, text: readFileSync(resolve(TOOLS, file), "utf8") }));

const OWN: Record<string, string> = {
  "shop.css .shop .results padding-bottom": "its list scrolls to the panel's foot",
  "mining/MiningPage.svelte .edpanel.card padding-block": "its top and its buttons stay while it scrolls, each with that room",
};

/** The classes given beside `mark` in a file's markup. */
const beside = (text: string, mark: RegExp) =>
  [...text.replace(/<style>.*<\/style>/s, "").matchAll(/class="([^"]*)"([^>]*)/g)]
    .filter((m) => mark.test(m[1]))
    .flatMap((m) => [...m[1].split(/\s+/), ...[...m[2].matchAll(/class:([\w-]+)/g)].map((x) => x[1])])
    .filter((c) => c && !/^(panels|scrolls|card|panel-frame)$/.test(c));

function rules(file: string, text: string): { on: string; has: string[] }[] {
  const css = (file.endsWith(".css") ? text : (text.match(/<style>(.*)<\/style>/s)?.[1] ?? "")).replace(/\/\*.*?\*\//gs, "");
  return [...css.matchAll(/([^{};]+)\{([^{}]*)\}/g)].flatMap((m) => m[1].split(",").map((on) => ({ on: on.trim(), has: [...m[2].matchAll(/(?:^|;)\s*([\w-]+)\s*:/g)].map((x) => x[1]) })));
}
/** The classes of what a selector is about: its last part. */
const about = (on: string) => (on.replace(/:global\(([^()]*)\)/g, "$1").split(/[\s>+~]+/).at(-1)!.replace(/::?[\w-]+(\([^)]*\))?/g, "").match(/\.[\w-]+/g) ?? []).map((c) => c.slice(1));

it("has the pages lay out their panels by panels.css", () => {
  const all = files.flatMap(({ text }) => beside(text, /\bpanels\b/));
  for (const c of ["shop", "cols", "mining", "refinery", "split", "left"]) expect(all, c).toContain(c);
});

it("leaves the gaps, the padding, and the width to panels.css", () => {
  const wrong: string[] = [];
  const met = new Set<string>();
  const shared = files.filter((f) => f.file.endsWith("Page.svelte")).map((f) => f.text).join("\n");
  for (const { file, text } of files) {
    const markup = file.endsWith(".css") ? shared : text;
    // (What a page is in, such as `single`, isn't what it lays out.)
    const lays = new Set(beside(markup, /\bpanels\b/));
    const panel = new Set(["card", ...beside(markup, /\bcard\b.*\bpanel-frame\b/)]);
    for (const { on, has } of rules(file, text)) {
      const last = about(on);
      const not = last.some((c) => lays.has(c)) ? /^(gap|row-gap|column-gap|padding|margin|max-width|width)/ : last.some((c) => panel.has(c)) ? /^(padding|margin|border-radius|background$|max-width)/ : null;
      for (const what of has) if (not?.test(what)) (`${file} ${on} ${what}` in OWN ? met : { add: (x: string) => wrong.push(x) }).add(`${file} ${on} ${what}`);
    }
  }
  expect(wrong).toEqual([]);
  expect([...met].sort(), "what's listed is still there").toEqual(Object.keys(OWN).sort());
});
