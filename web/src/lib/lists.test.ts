import { afterEach, expect, it, vi } from "vitest";
import { ask } from "./lists.svelte";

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
