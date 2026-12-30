import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import type { BoardedState } from "../../../lib/boarded";
import Boarded from "./Boarded.svelte";

const kite = { id: "a", name: "Test Kite", t: 0, place: "Example Station" };
const barge = { id: "b", name: "Test Barge", t: 0, place: null };
const page = (o: Partial<BoardedState> = {}, writes = true) => render(Boarded, { props: { s: { asks: [], by_itself: [], auto: false, unread: false, ...o }, now: 0, writes, busy: false, onsay() {}, onseen() {} } }).body;
const count = (html: string, words: string) => html.split(words).length - 1;

describe("the ships you boarded", () => {
  it("shows nothing when there's nothing to ask or tell", () => {
    expect(page()).not.toContain("<section");
  });
  it("asks about one by its name, and about several in one question with a line for each", () => {
    const one = page({ asks: [kite] });
    expect(one).toContain("Do you own the Test Kite?");
    expect(one).toContain("Boarded at Example Station");
    const two = page({ asks: [kite, barge] });
    expect(two).toContain("Do you own these ships?");
    expect([count(two, "<section"), count(two, ">Mark as owned<"), count(two, ">Mark as not owned<")]).toEqual([1, 2, 2]);
  });
  it("offers to add the next ones, but not when that's on", () => {
    expect(page({ asks: [kite] })).toContain("Add the next ships without asking");
    expect(page({ asks: [kite], auto: true })).not.toContain("Add the next ships without asking");
  });
  it("tells of those that were added, each with an Undo", () => {
    const html = page({ by_itself: [kite, barge], auto: true });
    expect(html).toContain("2 ships added after you boarded them");
    expect(count(html, ">Undo<")).toBe(2);
  });
  it("has nothing to press where nothing can be changed", () => {
    expect(page({ asks: [kite], by_itself: [barge] }, false)).not.toMatch(/<button|<input/);
  });
});
