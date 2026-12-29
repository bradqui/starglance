import { render } from "svelte/server";
import { afterEach, expect, it, vi } from "vitest";
import type { Stray } from "../../lib/mining";
import PodsAsk from "./PodsAsk.svelte";

const four: Stray = { id: "a", what: "Example Ore Pod", n: 4, ship: null, place: "Example Station" };
const one: Stray = { id: "b", what: "Example Ore Pod", n: 1, ship: "Mule", place: null };
const asked = (strays: Stray[], writes = true) => render(PodsAsk, { props: { strays, writes, busy: false, onsay() {} } }).body;
afterEach(() => vi.unstubAllGlobals());

it("says how many there are and where, and can be answered in part or later", () => {
  const all = asked([four, one]);
  expect(all).toContain("Are these 5 pods already in Quarry?");
  expect(all).toMatch(/4 × Example Ore Pod, at Example Station[\s\S]*1 × Example Ore Pod, in Mule/);
  for (const word of ["No, add them to Quarry", "Yes, all of them", "Some of them…", "Not now"]) expect(all).toContain(word);
  expect(asked([one])).toContain("Is this pod already in Quarry?");
  expect(asked([one])).not.toContain("Some of them");
  expect(asked([four], false)).not.toContain("<button");
  expect(asked([])).not.toContain("Quarry");
});

it("is one line after Not now, until there are others", () => {
  vi.stubGlobal("localStorage", { getItem: () => "a:4", setItem() {} });
  expect(asked([four])).toContain("4 pods may be missing in Quarry.");
  expect(asked([four])).not.toContain("Are these");
  expect(asked([four, one])).toContain("Are these 5 pods already in Quarry?");
});
