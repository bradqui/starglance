import { afterEach, describe, expect, it, vi } from "vitest";
import { showDefault, showWords } from "./lang/lang.svelte";
import { ask, mountsWhy } from "./lists.svelte";

afterEach(() => vi.unstubAllGlobals());
const answers = (r: Partial<Response>) => vi.stubGlobal("fetch", async () => r);

it("an answer called off halfway isn't an empty answer", async () => {
  const off = new DOMException("Called off", "AbortError");
  answers({ ok: true, json: () => Promise.reject(off) });
  await expect(ask("/x")).rejects.toBe(off);
});

it("says what the agent said, even without words", async () => {
  answers({ ok: false, status: 409, json: async () => ({ error: "Not yet." }) });
  await expect(ask("/x")).rejects.toThrow("Not yet.");
  answers({ ok: false, status: 502, json: () => Promise.reject(new SyntaxError("no")) });
  await expect(ask("/x")).rejects.toThrow("The agent said 502.");
});

describe("why a ship's mounts aren't here (decision 375.1)", () => {
  afterEach(showDefault);
  const mounts = { on: true, fetching: null, known: [], errors: { kite: "FleetYards can't be reached" }, errors_code: { kite: "mounts.unreachable" } };
  it("is the agent's phrase in English, and nothing for a ship with none", () => {
    expect(mountsWhy(mounts, "kite")?.()).toBe("FleetYards can't be reached");
    expect(mountsWhy(mounts, "barge")).toBeNull();
    expect(mountsWhy(null, "kite")).toBeNull();
  });
  it("is said by its code in another language, and as it came from an older agent", () => {
    showWords("fr", [{ "error.mounts.unreachable": "FleetYards est injoignable" }]);
    expect(mountsWhy(mounts, "kite")?.()).toBe("FleetYards est injoignable");
    expect(mountsWhy({ ...mounts, errors_code: undefined }, "kite")?.()).toBe("FleetYards can't be reached");
  });
});
