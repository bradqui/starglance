import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import type { BoughtState, Purchase } from "../../../lib/bought";
import Bought from "./Bought.svelte";

const s: BoughtState = { read: true, own: [], lists: "count", rows: [], waiting: [], older: 0, past: 0, back: [], kinds: [{ id: "food", label: "Food and drinks", on: false }] };
const p: Purchase = { id: "p", item: "cola", name: "Fernway Cola", kind: "food", thing: "item", t: 0, n: 2, unit: "count", paid: 12, place: "Example Station", sure: true, tracked: false, asks: false, entries: [], left: 0, became: null, counts: [], wanted: [] };
const page = (o: Record<string, unknown> = {}, state: Partial<BoughtState> = {}) =>
  render(Bought, {
    props: { s: { ...s, ...state }, rows: [], waiting: [], more: 0, failed: false, days: 30, by: new Map(), q: "", way: "", kind: "", called: "", now: 0, writes: true, asks: true, chosen: null, onpick() {}, onway() {}, onkind() {}, ontracked() {}, onagain() {}, ...o },
  }).body.replace(/<!--.*?-->/g, "");

describe("Bought", () => {
  it("says what the days leave out, and that nothing is deleted", () => {
    expect(page({}, { past: 3 })).toMatch(/Nothing received in the last 30 days[\s\S]*3 older items hidden, not deleted\./);
    expect(page()).toContain("Nothing received yet");
  });
  it("says how many are left only while a press doesn't show them all", () => {
    const many = (n: number) => page({ rows: Array.from({ length: n }, (_, i) => ({ ...p, id: `p${i}` })) });
    expect(many(147)).toContain("Show 47 more<");
    expect(many(200)).toContain("Show 100 more<");
    expect(many(247)).toContain("Show 100 more of 147");
  });
  it("says that there are more, where they can't be asked for or couldn't be got", () => {
    expect(page({ rows: [p], more: 140, asks: false })).toContain("140 older items available on the PC.");
    expect(page({ rows: [p], more: 140, failed: true })).toContain("Try again");
    expect(page({ more: 140, kind: "ship", rows: [p] })).toContain("Loading 140 older items");
  });
  it("says how many a kind leaves out because nobody knows theirs", () => {
    const odd = { ...p, id: "q", name: null, kind: null, thing: null };
    expect(page({ rows: [p, odd], kind: "item", called: "Items" })).toContain("1 with unknown type hidden.");
    expect(page({ rows: [p, odd] })).not.toContain("unknown type");
  });
  it("has what waits for an answer apart from the days, as it's from before them", () => {
    const body = page({ rows: [p], waiting: [{ ...p, id: "r", name: "Example Rover", asks: true }] });
    expect(body.indexOf("Older, needs an answer")).toBeLessThan(body.indexOf("Fernway Cola"));
    expect(body).toContain("Bought or rented?");
  });
  it("has a filter by source once there's more than one, and loot has no price", () => {
    const pen: Purchase = { ...p, id: "l", how: "looted", item: "pen", name: "Example Pen", n: 1, paid: 0 };
    expect(page({ rows: [p] })).not.toContain('aria-label="Source"');
    const both = page({ rows: [pen, { ...pen, id: "m" }, p] });
    expect(both).toMatch(/aria-label="Source"[\s\S]*>All<[\s\S]*>Bought<[\s\S]*>Looted</);
    expect(both).toMatch(/data-ids="l m"[\s\S]*Example Pen[\s\S]*Looted · [\s\S]*price num">2</);
    const loot = page({ rows: [pen, p], way: "looted" });
    expect(loot).toContain("Example Pen");
    expect(loot).not.toContain("Fernway Cola");
    expect(loot, "a day of loot cost nothing").not.toContain("aUEC");
    expect(page({ rows: [p], way: "looted" })).toContain("No matches");
  });
  it("says when loot can't be read", () => {
    expect(page({ rows: [p] }, { unread: true })).toContain("New loot isn't listed until Starglance is updated.");
    expect(page({ rows: [p] })).not.toContain("New loot");
  });
  it("has the blueprints among the rest, by day, and never as bought or looted", () => {
    const prints = [{ id: "b", how: "blueprint" as const, t: 60_000, name: "Test Rifle", print: "rifle" }, { id: "c", how: "blueprint" as const, t: -60_000, name: "Test Core", print: null }];
    const body = page({ rows: [p], prints });
    const at = ["Test Rifle", "Fernway Cola", "Test Core"].map((x) => body.indexOf(x));
    expect(at).toEqual([...at].sort((a, b) => a - b));
    expect(body.match(/>Pick</g), "the one that can't be told").toHaveLength(1);
    expect(body).toMatch(/Blueprint · /);
    expect(page({ rows: [p], prints, kind: "blueprints" })).not.toContain("Fernway Cola");
    expect(page({ rows: [p], prints, kind: "item" })).not.toContain("Test Rifle");
    expect(page({ rows: [p], prints, way: "bought" })).not.toContain("Test Rifle");
    expect(page({ prints: [] }, { past: 1, prints: { rows: [], past: 2 } })).toContain("3 older items hidden");
  });
  it("can't be changed by a device that only reads", () => {
    expect(page({ writes: false })).not.toContain("<select");
    expect(page({ writes: false })).toContain("Last 30 days");
  });
});
