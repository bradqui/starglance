import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { STARTERS, starter } from "./starters";
import { LayoutStore } from "./store.svelte";

// What the page sends takes the place of what the PC has, so it's never sent blind.
const one = () => starter(STARTERS[0].id, "desktop");
const posts: string[] = [];
let answer: () => Response | Promise<Response>;

beforeEach(() => {
  posts.length = 0;
  answer = () => new Response(JSON.stringify({ layouts: [one()] }));
  vi.useFakeTimers();
  vi.stubGlobal("fetch", (_: string, o?: RequestInit) => {
    if (o?.method === "POST") posts.push(String(o.body));
    return Promise.resolve(answer());
  });
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("the player's layouts", () => {
  it("are sent together, once, after a change", async () => {
    const s = new LayoutStore();
    await s.load();
    s.put({ ...one(), id: "l-two" });
    s.put({ ...one(), id: "l-two", name: "Renamed" });
    await vi.runAllTimersAsync();
    expect(posts).toHaveLength(1);
    expect(JSON.parse(posts[0]).layouts.map((l: { name: string }) => l.name)).toEqual(["Flight", "Renamed"]);
  });

  it("can be renamed, and never end up without a name", async () => {
    const s = new LayoutStore();
    await s.load();
    const { id, name } = s.all[0];
    s.rename(id, "   ");
    s.rename(id, name);
    await vi.runAllTimersAsync();
    expect(posts).toHaveLength(0);
    s.rename(id, "  Mining   runs ");
    expect(s.get(id)?.name).toBe("Mining runs");
    s.rename(id, "x".repeat(200));
    expect(s.get(id)?.name).toHaveLength(40);
    await vi.runAllTimersAsync();
    expect(posts).toHaveLength(1);
  });

  it("aren't sent while the PC's own aren't known", async () => {
    const s = new LayoutStore();
    answer = () => Promise.reject(new Error("no agent"));
    await s.load();
    expect(s.loaded).toBe(false);
    expect(s.error).toBeTruthy();
    s.put(one());
    await vi.runAllTimersAsync();
    expect(posts).toHaveLength(0);
  });

  it("say so when they weren't saved", async () => {
    const s = new LayoutStore();
    await s.load();
    answer = () => new Response(JSON.stringify({ error: "They're too big to keep." }), { status: 400 });
    s.put({ ...one(), id: "l-two" });
    await vi.runAllTimersAsync();
    expect(s.error?.()).toContain("too big");
  });

  it("never leave the page in the demo", async () => {
    const s = new LayoutStore();
    await s.load(true);
    s.put(one());
    await vi.runAllTimersAsync();
    expect(posts).toHaveLength(0);
    expect(s.all).toHaveLength(1);
  });

  it("copy under a name of their own", async () => {
    const s = new LayoutStore();
    await s.load();
    const copy = s.duplicate(s.all[0].id)!;
    expect(copy.name).toBe("Flight 2");
    expect(copy.id).not.toBe(s.all[0].id);
    expect(copy.parts).toHaveLength(s.all[0].parts.length);
  });
});
