import { describe, expect, it } from "vitest";
import { choiceFor } from "./holo/support.svelte";
import { avatarUrl, webUrl, wingVar } from "./safe";
import { WING_COLOURS } from "./types";

const files = import.meta.glob("../**/*.svelte", { query: "?raw", import: "default", eager: true }) as Record<
  string,
  string
>;

describe("what a hub sends never chooses where the page goes", () => {
  it("draws a wing only in a colour the page knows", () => {
    for (const c of WING_COLOURS) expect(wingVar(c)).toBe(`var(--wing-${c})`);
    for (const bad of ["x, url(https://example.org/a.png)", "cyan) url(//example.org", "", null, undefined, "CYAN"]) {
      expect(wingVar(bad)).toBe("var(--text-3)");
    }
  });

  it("puts a wing's colour into a style only through wingVar", () => {
    for (const [path, text] of Object.entries(files)) {
      expect(text, path).not.toMatch(/var\(--wing-\{/);
    }
  });

  it("loads a member's picture only from Discord, without saying where from", () => {
    expect(avatarUrl("https://cdn.discordapp.com/avatars/123/abc.png?size=64")).not.toBeNull();
    for (const bad of [
      "https://example.org/a.png",
      "https://cdn.discordapp.com.example.org/avatars/1/a.png",
      "http://cdn.discordapp.com/avatars/1/a.png",
      "https://cdn.discordapp.com/avatars/1/a.png#\" onerror=\"x",
      null,
    ]) {
      expect(avatarUrl(bad)).toBeNull();
    }
    for (const [path, text] of Object.entries(files)) {
      expect(text, path).not.toMatch(/webUrl\([^)]*avatar/);
      for (const m of text.matchAll(/<img\b[^>]*avatarUrl[^>]*>/g)) expect(m[0], path).toContain('referrerpolicy="no-referrer"');
    }
    expect(webUrl("https://example.org/voice")).toBe("https://example.org/voice");
  });

  it("lets the address choose only ship models that contact nobody", () => {
    expect(choiceFor("real", "ask")).toBe("ask");
    expect(choiceFor("real", "generic")).toBe("generic");
    expect(choiceFor("real", "real")).toBe("real");
    expect(choiceFor("outline", "real")).toBe("outline");
    expect(choiceFor("generic", "ask")).toBe("generic");
    expect(choiceFor(null, "real")).toBe("real");
  });
});

// What stays at the foot of the window goes above a phone's bar and the home indicator under it:
// `--foot` (app.css) is both. The bar's height by itself is 34 px short on an iPhone (issue #539).
describe("the foot of a phone's page", () => {
  it("is never the bar's height alone", () => {
    const short = Object.entries(files).flatMap(([name, text]) => [...text.matchAll(/^\s*(?:bottom|scroll-margin[\w-]*):[^;]*--phone-nav-h[^;]*;/gm)].map((m) => `${name}: ${m[0].trim()}`));
    expect(short, "use var(--foot)").toEqual([]);
  });
});
