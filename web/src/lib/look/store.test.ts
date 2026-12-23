import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { blankTheme, type CustomTheme } from "./model";

/** A page that has just opened: its own store, with what the browser remembers. */
async function open(kept: Map<string, string>) {
  vi.resetModules();
  vi.stubGlobal("localStorage", {
    getItem: (k: string) => kept.get(k) ?? null,
    setItem: (k: string, v: string) => void kept.set(k, v),
    removeItem: (k: string) => void kept.delete(k),
  });
  const { themeStore } = await import("./store.svelte");
  const { themeById } = await import("../themes");
  return { themeStore, themeById };
}

describe("the player's themes", () => {
  const mine: CustomTheme = { ...blankTheme("Mine", "SG", "glass"), dark: { colors: { accent: "#ff00aa" } } };
  beforeEach(() => void vi.stubGlobal("fetch", vi.fn()));
  afterEach(() => void vi.unstubAllGlobals());

  it("are worn from the first moment, before the PC has answered", async () => {
    const kept = new Map<string, string>();
    const first = await open(kept);
    first.themeStore.fromAgent([mine]);
    first.themeStore.wear(mine.id);

    const again = await open(kept);
    expect(again.themeById(mine.id).dark.accent).toBe("#ff00aa");
    again.themeStore.wear(mine.id); // (still not known: what was worn stays)
    expect(kept.size).toBe(1);
    again.themeStore.fromAgent([]); // deleted on another device meanwhile
    expect(again.themeById(mine.id).id).toBe("SL");
    again.themeStore.wear(mine.id);
    expect(kept.size).toBe(0);
  });

  it("copy under a name and an id of their own", async () => {
    const { themeStore } = await open(new Map());
    await themeStore.load(true);
    themeStore.put(mine);
    const copy = themeStore.duplicate(mine.id)!;
    expect(copy.name).toBe("Mine 2");
    expect(copy.id).not.toBe(mine.id);
    expect(copy.dark).toEqual(mine.dark);
  });
});
