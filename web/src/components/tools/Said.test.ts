import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import type { ChangeSaid } from "../../lib/tools.svelte";
import source from "./Said.svelte?raw";
import Said from "./Said.svelte";

const pages = import.meta.glob("./**/*Page.svelte", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const drawn = (said: ChangeSaid | null, kept = true) => render(Said, { props: { tool: { said, busy: false }, onundo: () => {}, kept } }).body;
const say = (undo: number | null) => ({ say: () => "Moved.", undo, error: false }) as ChangeSaid;

describe("the result line", () => {
  // A screen reader only hears a change in a region that was there before it.
  it("is there to be heard before anything is said", () => {
    for (const kept of [true, false]) {
      expect(drawn(null, kept)).toMatch(/<span class="text[^"]*" role="status"><\/span>/);
      expect(drawn(null, kept), "nothing to close or undo").not.toContain("<button");
    }
    expect(drawn(say(3))).toMatch(/role="status">Moved\.<\/span>/);
    expect(drawn(say(3)).match(/<button/g)).toHaveLength(2);
    expect(drawn(say(null)).match(/<button/g)).toHaveLength(1);
  });
  it("is never hidden in a way a screen reader goes by", () => {
    expect(source.slice(source.indexOf("<style>"))).not.toMatch(/display:\s*none|visibility:\s*hidden/);
  });
  it("is one and the same on a page, whichever tool speaks", () => {
    const having = Object.entries(pages).filter(([, text]) => text.includes("<Said "));
    expect(having.length).toBeGreaterThan(3);
    for (const [name, text] of having) expect(text.match(/<Said /g), name).toHaveLength(1);
  });
});
