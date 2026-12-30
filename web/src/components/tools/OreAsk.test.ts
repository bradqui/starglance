import { render } from "svelte/server";
import { expect, it } from "vitest";
import OreAsk from "./OreAsk.svelte";

const asked = (o: { place?: string | null; writes?: boolean }) => render(OreAsk, { props: { seen: { id: "s", t: 0, place: o.place ?? null, ships: ["a"] }, now: 0, writes: o.writes ?? true, busy: false, say: "Say what I sold", onsay() {}, onno() {} } }).body;

it("says what the log shows, and where when it's known", () => {
  expect(asked({ place: "Example Station" })).toMatch(/shows a sale at Example Station, .*It doesn't say which ore/);
  expect(asked({})).not.toMatch(/ at ,|null/);
});

it("can only be answered where things can be changed", () => {
  expect(asked({})).toMatch(/Say what I sold[\s\S]*No, I still have it/);
  expect(asked({ writes: false })).not.toContain("<button");
});
