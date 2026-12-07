import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { whileSeen } from "./seen";

// A page that can be hidden and shown.
function fakePage() {
  const listeners = new Set<() => void>();
  const doc = {
    hidden: false,
    addEventListener: (_: string, f: () => void) => listeners.add(f),
    removeEventListener: (_: string, f: () => void) => listeners.delete(f),
  };
  vi.stubGlobal("document", doc);
  return {
    listeners,
    set(hidden: boolean) {
      doc.hidden = hidden;
      for (const f of [...listeners]) f();
    },
  };
}

describe("whileSeen", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("says away only after the page has been out of sight a while, and back once", () => {
    const page = fakePage();
    const said: string[] = [];
    whileSeen(() => said.push("away"), () => said.push("back"), 5000);
    page.set(true);
    vi.advanceTimersByTime(4999);
    expect(said).toEqual([]);
    vi.advanceTimersByTime(1);
    expect(said).toEqual(["away"]);
    vi.advanceTimersByTime(60_000);
    page.set(false);
    page.set(false);
    expect(said).toEqual(["away", "back"]);
  });

  it("says nothing for a page flicked away and back", () => {
    const page = fakePage();
    const said: string[] = [];
    whileSeen(() => said.push("away"), () => said.push("back"), 5000);
    page.set(true);
    vi.advanceTimersByTime(3000);
    page.set(false);
    vi.advanceTimersByTime(10_000);
    expect(said).toEqual([]);
  });

  it("starts away for a page that loads unseen, and stops watching when told", () => {
    const page = fakePage();
    page.set(true);
    const said: string[] = [];
    const stop = whileSeen(() => said.push("away"), () => said.push("back"), 5000);
    vi.advanceTimersByTime(5000);
    expect(said).toEqual(["away"]);
    stop();
    expect(page.listeners.size).toBe(0);
    page.set(false);
    expect(said).toEqual(["away"]);
  });
});
