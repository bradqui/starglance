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

const shared = (o: Partial<Standing> = {}, more: Partial<Gained> = {}): ReputationState => ({
  read: true,
  waiting: 0,
  people: null,
  unsure: [],
  tracks: [{ ...x({ ...at, guess: false, rank: 1, now: 1300, left: 700, gained: 0, n: 0, most: 2100, reach: 2, ...o }), shared: 800, ask: { ids: ["a", "b"], t: 0 }, contracts: [{ id: "a", title: "Big haul", t: 0, how: "complete", rep: 400, yours: null, shared: true, people: null }, { id: "c", title: "Patrol", t: 0, how: "complete", rep: 100, yours: 100, shared: false, people: null }], ...more }],
});
const detail = (s: ReputationState, writes = true) => render(ReputationDetail, { props: { of: "haul", s, all: null, now: 0, back: false, writes, onpick() {}, onclose() {} } }).body;

it("asks how many of you there were, and says from where to where until then", () => {
  const html = detail(shared());
  const said = text(html);
  expect(said).toContain("2 shared contracts");
  expect(said).toContain("Your reputation: 1,300 to 2,100. Regular or Trusted");
  expect(said).toContain("How many of you?");
  expect(said).toContain("Up to +400, shared");
  expect(html).toMatch(/inputmode="numeric" maxlength="3"[^>]*value=""/);
  expect(detail({ ...shared(), people: 3 })).toMatch(/maxlength="3"[^>]*value="3"/);
  expect(text(render(FactionRow, { props: { x: shared().tracks[0], now: 0, on: false, onpick() {} } }).body)).toContain("Regular Up to Trusted");
});
it("says what was split, and leaves the question out", () => {
  const s = shared({ now: 1700, left: 300, most: null, reach: null, split: true }, { shared: 0, ask: undefined });
  s.tracks[0].contracts[0] = { ...s.tracks[0].contracts[0], yours: 200, people: 2 };
  const said = text(detail(s));
  expect(said).toContain("~+200, split by 2");
  expect(said).toContain("Includes an even split, which is an estimate.");
  expect(said).not.toContain("How many of you?");
});
it("only tells a device that can't say it", () => {
  const html = detail(shared(), false);
  expect(text(html)).toContain("1,300 to 2,100");
  expect(text(html)).not.toContain("How many of you?");
  expect(html).not.toContain("aria-expanded");
});
it("says when it's only where the rank starts", () => {
  expect(text(page({ ...at, guess: false, start: true }))).toContain("Counted from where Regular starts. You may have more.");
});

it("says when a capture has the rank and not its bar, and what the rank alone counts from", () => {
  const read = (rank: number): RankRead => ({ track: "haul", rank, estimate: null, notes: [], taken: 0 });
  const mine = { ...at, guess: false, rank: 0, now: 300 };
  const said = text(page(mine, { read: read(1) }));
  expect(said).toContain("The bar couldn't be read. Without a number, it counts from where Regular starts: 500.");
  expect(said).toMatch(/Your reputation Set reputation Set rank Cancel/);
  expect(text(page({ ...mine, now: 700 }, { read: read(1) }))).toContain("Without a number, what's counted here stays: ~700.");
  const top = text(page(mine, { read: read(2) }));
  expect(top).not.toContain("The bar couldn't be read"); // the highest has nothing to read
  expect(top).toContain("it counts from where Trusted starts: 2,000.");
  expect(text(page(mine, { read: { ...read(1), estimate: { rep: 700, off: 5 } } }))).not.toContain("Without a number");
  expect(text(page(mine, { read: read(1), writes: false }))).not.toMatch(/Without a number|Set reputation/);
});
