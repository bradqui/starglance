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
const PRESSES = ["Add this one", "Add all 2", "I didn't buy this", "Yes, it's mine", "No, I rented it", "On me", "Somewhere else…", "Some of them, or somewhere else…", "Used", "Lost", "Still there", "Remove from the Ledger", "Save the name"];

describe("a purchase", () => {
  it("keeps this one and later ones apart, and always offers to track the item", () => {
    const own = [{}, { name: null, kind: null }, { asks: true, kind: "ships" }, { became: "used" as const }, { entries: ["t"], left: 2 }];
    for (const o of own) {
      const text = page(o, true, [cola]);
      expect(text.indexOf("This purchase")).toBeLessThan(text.indexOf("From now on"));
      expect(text).toMatch(/Always track (Fernway Cola|this)/);
      expect(text).toContain("I didn't buy this");
    }
  });
  it("can be added, alone or with the others like it, only while it isn't in the Ledger", () => {
    expect(page()).toContain("Add this one");
    expect(page()).toContain("Add all 2");
    expect(page({ entries: ["t"], left: 2 }, true, [cola])).not.toContain("Add this one");
    expect(page({ asks: true, kind: "ships" })).not.toContain("Add this one");
    expect(page({ name: null, kind: null })).not.toContain("Add this one");
  });
  it("can have all said of it that its own page in the Ledger can", () => {
    const buttons = (html: string) => [...html.matchAll(/<button[^>]*>([^<]+)<\/button>/g)].map((m) => m[1].trim());
    const own = render(ThingDetail, { props: { same: { first: cola, parts: [cola], n: 2 } as unknown as Same, all: [cola], known: undefined, now: 0, prefs: {} as Prefs, back: false, writes: true, ships: [], here: "", bought: [{ ...p, entries: ["t"], left: 2 }], onpick() {}, onchanged() {}, onclose() {} } }).body;
    const both = ["Example Station", "On me", "Some of them, or somewhere else…", "Used", "Sold", "Lost", "Still there", "Remove from the Ledger"];
    for (const html of [own, page({ entries: ["t"], left: 2 }, true, [cola])]) {
      expect(buttons(html)).toEqual(expect.arrayContaining(both));
      expect(buttons(html)).not.toContain("Move"); // one way to move it
    }
  });
  it("leaves what a finished list has alone, and says that it's finished", () => {
    const of = (done: boolean) => page({ entries: ["t"], left: 2, counts: [{ need: "n", list: "Hauler refit", n: 2, done }] }, true, [cola]);
    expect(of(false)).toMatch(/2 counted for Hauler refit<[\s\S]*Not for this list/);
    expect(of(true)).toContain("2 counted for Hauler refit (finished)");
    expect(of(true)).not.toContain("Not for this list");
    const thing = (o: Partial<Thing>) => render(ThingDetail, { props: { same: { first: { ...cola, ...o }, parts: [{ ...cola, ...o }], n: 2 } as unknown as Same, all: [cola], known: undefined, now: 0, prefs: {} as Prefs, back: false, writes: true, ships: [], here: "", bought: [], onpick() {}, onchanged() {}, onclose() {} } }).body;
    expect(thing({ counted: 2 })).toContain("On a list");
    expect(thing({ finished: true })).toContain("On a finished list");
    expect(thing({ finished: true })).not.toContain("On a list");
    expect(thing({ counted: 1, finished: true })).toContain("1 on a list");
  });
  it("is only to read on a device that can't change it", () => {
    for (const o of [{}, { name: null, kind: null }, { asks: true, kind: "ships" }, { entries: ["t"], left: 2 }]) {
      const text = page(o, false, [cola]);
      for (const x of PRESSES) expect(text).not.toContain(x);
      expect(text).toMatch(/role="switch"[^>]* disabled/);
    }
  });
});
