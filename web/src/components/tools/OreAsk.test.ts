import { render } from "svelte/server";
import { expect, it } from "vitest";
import OreAsk from "./OreAsk.svelte";

const asked = (o: { place?: string | null; writes?: boolean }) => render(OreAsk, { props: { seen: { id: "s", t: 0, place: o.place ?? null, ships: ["a"] }, now: 0, writes: o.writes ?? true, busy: false, say: "Enter sale", onsay() {}, onno() {} } }).body;

it("says what the log shows, and where when it's known", () => {
  expect(asked({ place: "Example Station" })).toMatch(/shows a sale at Example Station, .*No ore type, quantity, or price/);
  expect(asked({})).not.toMatch(/ at ,|null/);
});

it("can only be answered where things can be changed", () => {
  expect(asked({})).toMatch(/Enter sale[\s\S]*Not sold/);
  expect(asked({ writes: false })).not.toContain("<button");
});
