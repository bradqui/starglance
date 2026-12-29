import { render } from "svelte/server";
import { afterEach, describe, expect, it } from "vitest";
import type { Blueprint, BlueprintsState } from "../../../lib/blueprints";
import { lists, type ListsState } from "../../../lib/lists.svelte";
import type { Prefs } from "../../../lib/prefs.svelte";
import { shopping, type ShoppingPart } from "../../../lib/shopping.svelte";
import BlueprintDetail from "./BlueprintDetail.svelte";

const gun: Blueprint = { id: "g", name: "Kestrel Carbine", section: "Personal Weapons", category: "Personal Weapons", maker: "" } as Blueprint;
const s: BlueprintsState = { read: true, have: [], unsure: [{ name: "Comet Core", t: 0, which: [] }] };
const page = (o: { of?: string; adds?: boolean; ready?: boolean; recipes?: number; has?: boolean } = {}) => {
  lists.state = { ready: o.ready ?? true, recipes: o.recipes ?? 1 } as ListsState;
  return render(BlueprintDetail, { props: { of: o.of ?? "g", s: o.has ? { ...s, have: [{ ...gun, t: 0, by: "seen" as const }] } : s, all: [gun], now: 0, prefs: {} as Prefs, back: false, writes: true, adds: o.adds ?? true, onpick() {}, onclose() {} } }).body;
};
afterEach(() => {
  lists.state = null;
  shopping.part = null;
});

describe("a blueprint's page", () => {
  it("puts its item on a list to craft", () => {
    const text = page();
    for (const x of ["Adding to", "How many", "Add, to craft"]) expect(text).toContain(x);
  });
  it("can't where lists can't be changed, with no price lists, or for a name nobody picked yet", () => {
    for (const o of [{ adds: false }, { ready: false }, { recipes: 0 }, { of: "?Comet Core" }]) expect(page(o)).not.toContain("Add, to craft");
  });
  it("puts the blueprint itself on a list while you don't have it, with no price lists too", () => {
    expect(page({ ready: false })).toContain("Add, to get the blueprint");
    expect(page({ adds: false })).not.toContain("Add, to get the blueprint");
    expect(page({ has: true })).not.toContain("Add, to get the blueprint");
    const own = { id: "l", name: "Refit", done: false, lines: [{ kind: "blueprint", ref: "g", what: gun.name, amount: 1, met: 0 }] };
    shopping.part = { lists: [own], undo: null } as unknown as ShoppingPart;
    expect(page()).toContain("Refit: blueprint to get");
    expect(page(), "it isn't the item").not.toContain("wanted");
    expect(page()).toMatch(/<button[^>]*disabled[^>]*>Add, to get the blueprint/);
  });
  it("says which open lists have it", () => {
    shopping.part = { lists: [{ id: "l", name: "Refit", done: false, lines: [{ ref: "g", what: gun.name, amount: 2, met: 0 }] }], undo: null } as unknown as ShoppingPart;
    expect(page()).toContain("Refit: 2 wanted");
  });
});
