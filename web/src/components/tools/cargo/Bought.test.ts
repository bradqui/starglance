import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import type { BoughtState, Purchase } from "../../../lib/bought";
import Bought from "./Bought.svelte";

const s: BoughtState = { read: true, own: [], lists: "count", rows: [], waiting: [], older: 0, past: 0, back: [], kinds: [{ id: "food", label: "Food and drinks", on: false }] };
const p: Purchase = { id: "p", item: "cola", name: "Fernway Cola", kind: "food", thing: "item", t: 0, n: 2, unit: "count", paid: 12, place: "Example Station", sure: true, tracked: false, asks: false, entries: [], left: 0, became: null, counts: [], wanted: [] };
const page = (o: Record<string, unknown> = {}, state: Partial<BoughtState> = {}) =>
  render(Bought, {
    props: { s: { ...s, ...state }, rows: [], waiting: [], more: 0, failed: false, days: 30, by: new Map(), q: "", kind: "", called: "", now: 0, writes: true, asks: true, chosen: null, onpick() {}, onkind() {}, ontracked() {}, onagain() {}, ...o },
  }).body.replace(/<!--.*?-->/g, "");

describe("Bought", () => {
  it("says what the days leave out, and that nothing is deleted", () => {
    expect(page({}, { past: 3 })).toMatch(/No purchases in the last 30 days[\s\S]*3 older purchases hidden, not deleted\./);
    expect(page()).toContain("No purchases yet");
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
  it("can't be changed by a device that only reads", () => {
    expect(page({ writes: false })).not.toContain("<select");
    expect(page({ writes: false })).toContain("Last 30 days");
  });
});
