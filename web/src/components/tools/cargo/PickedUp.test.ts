import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import type { Purchase } from "../../../lib/bought";
import PickedUp from "./PickedUp.svelte";

const gun: Purchase = { id: "g", how: "picked_up", item: "gun", name: "Example Rifle", kind: "guns", thing: "item", t: 0, n: 1, unit: "count", paid: 0, place: "Example Station", sure: true, tracked: true, asks: true, entries: [], left: 0, became: null, counts: [], wanted: [] };
const hat: Purchase = { ...gun, id: "h", ids: ["h", "i"], n: 2, item: "hat", name: "Example Helmet", kind: "armor", place: null, wanted: [{ need: "n", list: "Hauler refit", n: 1 }] };
const page = (rows: Purchase[], writes = true) => render(PickedUp, { props: { rows, now: 0, writes, busy: false, onsay() {} } }).body;
const buttons = (html: string) => [...html.matchAll(/<button[^>]*>([^<]+)<\/button>/g)].map((m) => m[1].trim());

describe("what you picked up", () => {
  it("shows nothing when there's nothing to ask", () => {
    expect(page([])).not.toContain("<section");
  });
  it("asks about one by its name, with nothing to tick", () => {
    const one = page([gun]);
    expect(one).toContain("Is the Example Rifle new?");
    expect(one).toContain("Picked up at Example Station");
    expect(one).not.toContain("<input");
    expect(buttons(one)).toEqual(["Add to the Ledger", "Not new"]);
  });
  it("asks once about several, each with a tick that starts on", () => {
    const two = page([gun, hat]);
    expect(two.split("<section").length - 1).toBe(1);
    expect(two).toContain("Are these new?");
    expect(two.match(/<input[^>]*checked/g)).toHaveLength(2);
    expect(two).toMatch(/Example Helmet[\s\S]*× 2[\s\S]*Needed on a list/);
    expect(buttons(two)).toEqual(["Add all", "None are new"]);
  });
  it("names several of the same", () => {
    expect(page([hat])).toMatch(/Are these new\?[\s\S]*Example Helmet[\s\S]*× 2/);
  });
  it("has nothing to press where nothing can be changed", () => {
    expect(page([gun, hat], false)).not.toMatch(/<button|<input/);
  });
});
