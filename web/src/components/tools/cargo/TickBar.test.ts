import { render } from "svelte/server";
import { expect, it } from "vitest";
import type { CargoState } from "../../../lib/cargo";
import MoveMany from "./MoveMany.svelte";
import TickBar from "./TickBar.svelte";

const bar = (n: number, moving = false) => render(TickBar, { props: { n, moving, onmove() {} } }).body;
const button = (html: string) => html.match(/<button[^>]*\bmove\b[^>]*>/)![0];

it("says how many are picked, and has nothing to move with none", () => {
  expect(bar(0)).toContain("0 selected");
  expect(button(bar(0))).toContain("disabled");
  expect(button(bar(3))).not.toContain("disabled");
  expect([button(bar(3)), button(bar(3, true))].map((x) => x.match(/aria-expanded="(\w+)"/)![1])).toEqual(["false", "true"]);
});
it("can be closed beside the list, and left on a phone", () => {
  const s = { things: [], places: [] } as unknown as CargoState;
  const page = (back: boolean) => render(MoveMany, { props: { s, picked: new Set<string>(), shown: new Set<string>(), ships: [], here: "", back, onmoved() {}, onclose() {} } }).body;
  expect(page(false)).toMatch(/<button[^>]*>Close<\/button>/);
  expect(page(true)).toMatch(/<button[^>]*>Back<\/button>/);
});
