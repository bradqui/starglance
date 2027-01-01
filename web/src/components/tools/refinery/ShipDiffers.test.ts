import { render } from "svelte/server";
import { expect, it } from "vitest";
import type { SetupRead } from "../../../lib/refinery";
import ShipDiffers from "./ShipDiffers.svelte";

const read = (more: Partial<SetupRead>): SetupRead => ({ ship: "s1", place: null, process: null, time: null, cost: null, lines: [], complete: true, notes: [], taken: 0, ...more });
const ship = { id: "s1", name: "Prospector", aboard: false, lines: [] };
/** What it says, without the tags: every other piece between angle brackets is one. */
const shown = (r: SetupRead) =>
  render(ShipDiffers, { props: { read: r, ship, onchanged: async () => {} } })
    .body.split(/[<>]/)
    .filter((_, i) => i % 2 === 0)
    .join(" ")
    .split(/\s+/)
    .join(" ");

it("shows each line as it was and as it is, with both answers", () => {
  const some = shown(read({ differs: [{ what: "Tin", kind: "ore", quality: 363, was: 2.1, amount: 2.52 }, { what: "Gold", kind: "ore", quality: 510, was: null, amount: 0.43 }] }));
  expect(some).toContain("Prospector's contents differ");
  expect(some).toContain("Tin 363 2.10 → 2.52 SCU");
  expect(some).toContain("Gold 510 not recorded → 0.43 SCU");
  expect(some).toContain("Leave as is Update the ship");
  expect(some).not.toContain("last session");
});
it("offers the last session when there's one", () => {
  expect(shown(read({ differs: [{ what: "Tin", kind: "ore", quality: 1, was: 1, amount: 2 }], session: { id: "x", ended: Date.now() } }))).toContain("Add to your last session, ended");
});
it("shows nothing when they agree, or an older agent doesn't say", () => {
  expect(shown(read({ differs: [] })).trim()).toBe("");
  expect(shown(read({})).trim()).toBe("");
});
