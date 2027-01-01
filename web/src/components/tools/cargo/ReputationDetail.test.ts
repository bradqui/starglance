import { render } from "svelte/server";
import { expect, it } from "vitest";
import type { Gained, RankRead, ReputationState, Standing } from "../../../lib/reputation";
import FactionRow from "./FactionRow.svelte";
import ReputationDetail from "./ReputationDetail.svelte";

const ranks = [{ name: "Newcomer", min: 0 }, { name: "Regular", min: 500 }, { name: "Trusted", min: 2000 }];
const at: Standing = { rank: 1, t: 0, gained: 550, n: 2, now: 550, typed: false, guess: true, exact: false, left: 1450, should: null };
const x = (standing: Standing | null): Gained => ({ id: "haul", by: "Example Yards", work: "Hauling", ranks, standing, gained: 550, n: 2, shared: 0, t: 0, contracts: [{ id: "c", title: "Big haul", t: 0, how: "complete", rep: 550, shared: false }] });
const page = (standing: Standing | null, o: { writes?: boolean; read?: RankRead } = {}) => {
  const s: ReputationState = { read: true, waiting: 0, tracks: [x(standing)], unsure: [] };
  return render(ReputationDetail, { props: { of: "haul", s, all: null, now: 0, back: false, writes: true, onpick() {}, onclose() {}, ...o } }).body;
};
const text = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

it("says that a guess is one, what it goes by, and how to put it right", () => {
  const said = text(page(at));
  expect(said).toContain("Estimated rank: Regular");
  expect(said).toContain("~550 reputation, if the contracts below were your first for this faction. If they weren't, set your rank, enter your reputation, or capture it from the game's Rep app.");
  expect(said).toContain("~1,450 to Trusted");
  expect(said).not.toContain("you set it");
  expect(said).not.toContain("Current");
  expect(text(render(FactionRow, { props: { x: x(at), now: 0, on: false, onpick() {} } }).body)).toContain("Estimated: Regular");
});
it("doesn't fill a guess in as what the player said", () => {
  const html = page(at);
  expect(html).toMatch(/<option value="" selected/);
  expect(html).toMatch(/id="rep-now"[^>]*value=""/);
  const mine = page({ ...at, guess: false });
  expect(mine).toMatch(/<option value="1" selected/);
  expect(text(mine)).not.toContain("Estimated rank");
});
it("offers a captured rank though the guess is the same", () => {
  const read: RankRead = { track: "haul", rank: 1, estimate: { rep: 550, off: 5 }, notes: [], taken: 0 };
  expect(text(page(at, { read }))).toMatch(/Set reputation .*Set rank only/);
  expect(text(page({ ...at, guess: false }, { read }))).toContain("the rank you have here");
});
it("only tells a device that can't change it", () => {
  const said = text(page(at, { writes: false }));
  expect(said).toContain("if the contracts below were your first");
  expect(said).not.toContain("If they weren't");
  expect(said).not.toContain("Set rank to");
});
