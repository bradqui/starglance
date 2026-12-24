import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import type { MiningState, MShip } from "../../../lib/mining";
import ShipCard from "./ShipCard.svelte";

const ship = { id: "s", name: "Prospector", type: "MISC Prospector", role: "mining", rack: 4, lines: [{ what: "Gold", kind: "ore", quality: 640, amount: 5 }], refined: [], fill: 5, capacity: 0, mined_since_ms: 0 } as unknown as MShip;
const m = { ships: [ship], bags: [], bag_types: [], rates: {} } as unknown as MiningState;
const card = (refines: boolean) =>
  render(ShipCard, { props: { m, ship, now: 0, pick: null, writes: true, refines, slots: {}, onpick() {}, onupdate() {}, onaddbags() {}, onresult() {} } }).body;

describe("Refine ›", () => {
  it("is offered only where a job can be started", () => {
    expect(card(true)).toContain("Refine ›");
    expect(card(false)).not.toContain("Refine ›");
    expect(card(false)).toContain("Remove…");
  });
});
