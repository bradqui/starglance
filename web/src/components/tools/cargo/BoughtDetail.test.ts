import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import type { BoughtState, Purchase } from "../../../lib/bought";
import type { Same, Thing } from "../../../lib/cargo";
import type { Prefs } from "../../../lib/prefs.svelte";
import BoughtDetail from "./BoughtDetail.svelte";
import ThingDetail from "./ThingDetail.svelte";

const s: BoughtState = { read: true, own: [], lists: "count", rows: [], waiting: [], older: 0, past: 0, back: [], kinds: [{ id: "food", label: "Food and drinks", on: false }, { id: "ships", label: "Ships and vehicles", on: true }] };
const p: Purchase = { id: "p", item: "cola", name: "Fernway Cola", kind: "food", thing: "item", t: 0, n: 2, unit: "count", paid: 12, place: "Example Station", sure: true, tracked: false, asks: false, entries: [], left: 0, became: null, counts: [], wanted: [] };
const cola = { id: "t", what: "Fernway Cola", name: null, kind: "item", n: 2, unit: "count", in: null, place: "Example Station", counted: 0, free: true, removable: true, also: { tools: [], claims: [] } } as unknown as Thing;
const page = (o: Partial<Purchase> = {}, writes = true, all: Thing[] = []) => {
  const one = { ...p, ...o };
  return render(BoughtDetail, { props: { p: one, s, rows: [one, { ...p, id: "q" }], all, now: 0, back: false, writes, ships: [], here: "", onthing() {}, onclose() {} } }).body;
};
const PRESSES = ["Add to the Ledger", "Add all 2", "Remove purchase", "Bought", "Rented", "On me", "Other…", "Split or other…", "Used", "Lost", "Confirm location", "Remove from the Ledger", "Save"];

const buttons = (html: string) => [...html.matchAll(/<button[^>]*>([^<]+)<\/button>/g)].map((m) => m[1].trim());

describe("a purchase", () => {
  it("keeps this one and later ones apart, and always offers to track the item", () => {
    const own = [{}, { name: null, kind: null }, { asks: true, kind: "ships" }, { became: "used" as const }, { entries: ["t"], left: 2 }];
    for (const o of own) {
      const text = page(o, true, [cola]);
      expect(text.indexOf("This purchase")).toBeLessThan(text.indexOf("Future items"));
      expect(text).toMatch(/Always track (Fernway Cola|this)/);
      expect(text).toContain("Remove purchase");
    }
  });
  it("can be added, alone or with the others like it, only while it isn't in the Ledger", () => {
    expect(page()).toContain("Add to the Ledger");
    expect(page()).toContain("Add all 2");
    expect(page({ entries: ["t"], left: 2 }, true, [cola])).not.toContain("Add to the Ledger");
    expect(page({ asks: true, kind: "ships" })).not.toContain("Add to the Ledger");
    expect(page({ name: null, kind: null })).not.toContain("Add to the Ledger");
  });
  it("can have all said of it that its own page in the Ledger can", () => {
    const own = render(ThingDetail, { props: { same: { first: cola, parts: [cola], n: 2 } as unknown as Same, all: [cola], known: undefined, now: 0, prefs: {} as Prefs, back: false, writes: true, ships: [], here: "", bought: [{ ...p, entries: ["t"], left: 2 }], onpick() {}, onchanged() {}, onclose() {} } }).body;
    const both = ["Example Station", "On me", "Split or other…", "Used", "Sold", "Lost", "Confirm location", "Remove from the Ledger"];
    for (const html of [own, page({ entries: ["t"], left: 2 }, true, [cola])]) {
      expect(buttons(html)).toEqual(expect.arrayContaining(both));
      expect(buttons(html)).not.toContain("Move"); // one way to move it
    }
  });
  it("leaves what a finished list has alone, and says that it's finished", () => {
    const of = (done: boolean) => page({ entries: ["t"], left: 2, counts: [{ need: "n", list: "Hauler refit", n: 2, done }] }, true, [cola]);
    expect(of(false)).toMatch(/2 assigned to Hauler refit<[\s\S]*Don't assign/);
    expect(of(true)).toContain("2 assigned to Hauler refit (finished)");
    expect(of(true)).not.toContain("Don't assign");
    const thing = (o: Partial<Thing>) => render(ThingDetail, { props: { same: { first: { ...cola, ...o }, parts: [{ ...cola, ...o }], n: 2 } as unknown as Same, all: [cola], known: undefined, now: 0, prefs: {} as Prefs, back: false, writes: true, ships: [], here: "", bought: [], onpick() {}, onchanged() {}, onclose() {} } }).body;
    expect(thing({ counted: 2 })).toContain("On a list");
    expect(thing({ finished: true })).toContain("Assigned to a finished list");
    expect(thing({ finished: true })).not.toContain("On a list");
    expect(thing({ counted: 1, finished: true })).toContain("1 on a list");
  });
  it("is the same page for loot, without a price or a shop to have left it at", () => {
    const loot = { how: "looted" as const, paid: 0, ids: ["p", "q"], n: 4 };
    const on = { ...cola, place: "On me", n: 4 };
    const text = page({ ...loot, entries: ["t"], left: 4 }, true, [on]);
    expect(text).toMatch(/Source<\/dt><dd[^>]*>Looted/);
    for (const no of ["Paid", "aUEC", "This purchase", "Remove purchase"]) expect(text).not.toContain(no);
    expect(buttons(text)).toEqual(expect.arrayContaining(["On me", "Used", "Sold", "Lost", "Remove from the Ledger", "Remove from Received"]));
    expect(buttons(text)).not.toContain("Example Station");
    expect(buttons(page(loot)), "the row is both of them, and there's no other").not.toContain("Add all 2");
  });
  it("asks whether what was picked up is new, and nothing else of it before that", () => {
    const got = { how: "picked_up" as const, paid: 0, n: 1, asks: true, tracked: true, wanted: [{ need: "n", list: "Hauler refit", n: 1 }] };
    const text = page(got);
    expect(text).toContain("Is the Fernway Cola new?");
    expect(text).toMatch(/Source<\/dt><dd[^>]*>Picked up/);
    expect(text).toContain("once you say it's new");
    expect(buttons(text)).toEqual(expect.arrayContaining(["Add to the Ledger", "Not new", "Remove from Received"]));
    for (const no of ["Rented", "Bought", "Assign"]) expect(buttons(text)).not.toContain(no);
    expect(buttons(page({ ...got, asks: false, wanted: [] }))).not.toContain("Not new");
    expect(buttons(page(got, false))).not.toContain("Not new");
  });
  it("is only to read on a device that can't change it", () => {
    for (const o of [{}, { name: null, kind: null }, { asks: true, kind: "ships" }, { entries: ["t"], left: 2 }]) {
      const text = page(o, false, [cola]);
      for (const x of PRESSES) expect(buttons(text)).not.toContain(x);
      expect(text).toMatch(/role="switch"[^>]* disabled/);
    }
  });
});
