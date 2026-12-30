import { render } from "svelte/server";
import { expect, it } from "vitest";
import { pickForm, type RStock } from "../../../lib/refinery";
import JobPanel from "./JobPanel.svelte";

const metal: RStock = { id: "s", what: "Example Metal", quality: null, amount: 4, ship: null, ship_name: null, place: null, since: 0, bought: true, runs: [] };
const panel = (o: Partial<RStock>) => render(JobPanel, { props: { stock: { ...metal, ...o }, ships: [], form: pickForm(), now: 0, writes: false, slots: {}, ondone() {} } }).body;

it("says where refined material is, also when nobody knows", () => {
  expect(panel({ place: "Example Station" })).toContain("at Example Station · bought");
  expect(panel({})).toContain("Unknown location · bought");
  expect(panel({ place: "On me" })).toContain("On me · bought");
  expect(panel({ place: "On me" })).not.toContain("at On me");
  expect(panel({})).not.toContain("null");
});
