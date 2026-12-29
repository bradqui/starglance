import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { addPart, addsTo, addToList, changeShopping, nameList, nameTaken, shopping, workOn, type List, type ShoppingPart } from "./shopping.svelte";

const list = (id: string, name: string, done = false) => ({ id, name, done, closed: null, lines: [], materials: [], met: 0, spent: 0 }) as List;
const part = (...lists: List[]) => ({ lists, undo: null }) as ShoppingPart;
const item = { item: "x", amount: 3 };

let sent: Record<string, unknown>[] = [];
let answer: { ok: boolean; body: unknown };
beforeEach(() => {
  sent = [];
  answer = { ok: true, body: { result: { said: "Added.", undo: 7, list: "n" } } };
  vi.stubGlobal("fetch", (_: string, o: { body: string }) => {
    sent.push(JSON.parse(o.body));
    return Promise.resolve({ ok: answer.ok, status: answer.ok ? 200 : 400, json: () => Promise.resolve(answer.body) });
  });
  shopping.part = part(list("a", "Refit"), list("b", "Food"), list("c", "Old", true));
  shopping.naming = null;
  workOn("b");
});
afterEach(() => vi.unstubAllGlobals());

describe("a new list, from the picker", () => {
  it("isn't asked about while a list is picked", async () => {
    await addToList(item);
    expect(sent).toEqual([{ action: "add", list: "b", ...item }]);
    expect(shopping.naming).toBe(null);
  });
  it("is named first, then made with the thing on it, and picked", async () => {
    shopping.fresh = true;
    await addToList(item);
    expect(sent).toEqual([]);
    await addToList({ item: "y", amount: 1 }); // pressed twice: the first one waits
    expect(await nameList("Weekend")).toBe(true);
    expect(sent).toEqual([{ action: "add", ...item, list: null, name: "Weekend" }]);
    expect([shopping.list, shopping.fresh, shopping.naming]).toEqual(["n", false, null]);
  });
  it("is asked with no open list too, and for a part no shop sells", async () => {
    shopping.part = part(list("c", "Old", true));
    await addPart("some_part", 2, { cls: "ship" });
    expect(sent).toEqual([]);
    await nameList("Weekend");
    expect(sent[0]).toMatchObject({ action: "add_parts", parts: [{ cls: "some_part", n: 2 }], list: null, name: "Weekend" });
  });
  it("leaves nothing when it's cancelled or can't be made", async () => {
    shopping.fresh = true;
    await addToList(item);
    answer = { ok: false, body: { error: "No." } };
    expect(await nameList("Weekend")).toBe(false);
    expect(shopping.naming).toMatchObject(item); // still asked
    shopping.naming = null; // cancelled
    expect([shopping.list, shopping.fresh, addsTo()]).toEqual(["b", true, null]);
    expect(await nameList("Weekend")).toBe(false);
    expect(sent.length).toBe(1);
  });
  it("goes with its Undo, back to the list before it", async () => {
    shopping.fresh = true;
    await addToList(item);
    await nameList("Weekend");
    await changeShopping({ action: "undo", rev: 6 });
    expect(shopping.list).toBe("n"); // another change's
    await changeShopping({ action: "undo", rev: 7 });
    expect(shopping.list).toBe("b");
  });
  it("can't have an open list's name", () => {
    expect(nameTaken(shopping.part, " refit ")).toBe(true);
    expect(nameTaken(shopping.part, "Old")).toBe(false);
    expect(nameTaken(shopping.part, "Refit 2")).toBe(false);
  });
});
