import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { sampleTools } from "./custom/sample";
import { arrange } from "./layouts";
import type { MiningState, MShip } from "./mining";
import { arrive, closeContents, contents, leaveAnyway, leaveCockpit, minedIn, miningNow, onNow } from "./toolpanel.svelte";
import type { ToolsState } from "./tools.svelte";

const NOW = 1_800_000_000_000;
const tools = (more: Partial<ToolsState> = {}): ToolsState => ({ ...sampleTools(NOW), ...more });
const mining = (t: ToolsState) => t.parts.mining.state as MiningState;

describe("what's on right now", () => {
  it("is Quarry while a mining session runs", () => {
    expect(onNow(tools())).toEqual(["mining"]);
    expect(onNow(tools({ running: null }))).toEqual([]);
    expect(onNow(tools({ running: { ...sampleTools(NOW).running!, activity: "salvage" } })), "another activity's has no panel yet").toEqual([]);
    expect(onNow(tools({ parts: { mining: { id: "mining", error: "broken" } } }))).toEqual([]);
    expect(onNow(null)).toEqual([]);
    expect(onNow(undefined), "somebody else's cockpit").toEqual([]);
  });
  it("says how full the ship is, and when an update is due", () => {
    const q = miningNow(tools())!;
    expect([q.have, q.capacity, q.nearly, q.due, q.closed]).toEqual([28.3, 48, false, 540_000, false]);
    const t = tools({ end_offer: true });
    Object.assign(mining(t).ships[0], { fill: 46, mined_since_ms: 20_000 });
    const full = miningNow(t)!;
    expect([full.nearly, full.due, full.closed]).toEqual([true, null, true]);
    mining(t).ships[0].capacity = 0;
    expect(miningNow(t)!.nearly, "how much fits isn't known").toBe(false);
  });
});

it("picks the mining ship you're in, else the one the session was in last, else the one updated last", () => {
  const ship = (id: string, more: Partial<MShip> = {}): MShip => ({ ...mining(tools()).ships[0], id, type: `Test ${id}`, aboard: false, updated: 0, ...more });
  const of = (...ships: MShip[]) => ({ ...mining(tools()), ships });
  const all = [ship("a", { updated: 5 }), ship("b"), ship("c", { aboard: true, role: "carrier" })];
  expect(minedIn(of(...all), ["Test a", "Test b"])?.id).toBe("b");
  expect(minedIn(of(...all), [])?.id).toBe("a");
  expect(minedIn(of(...all, ship("d", { aboard: true })), ["Test b"])?.id).toBe("d");
  expect(minedIn(of(all[2]), []), "a carrier isn't mined in").toBeNull();
});

it("has half of Activity's space in the Flight deck, and none in the Combat one", () => {
  const row = (deck: "flight" | "combat" | "foot", now: boolean) => arrange("deck", { aboard: deck !== "foot", deck, now, has: (id) => id !== "wingmates" || now }).areas[1].split(" ");
  expect(row("flight", true)).toEqual([...Array(3).fill("fuel"), ...Array(3).fill("power"), ...Array(3).fill("events"), ...Array(3).fill("wingmates")]);
  expect(row("flight", false)).not.toContain("wingmates");
  expect(row("combat", true)).not.toContain("wingmates");
  expect(row("foot", true).filter((x) => x === "wingmates")).toHaveLength(3);
});

describe("leaving the cockpit with Update contents open (53C.1)", () => {
  // The address, and what the page goes by.
  const at = { pathname: "/", search: "?x=1", hash: "" };
  let hash = "";
  const link = (to: string) => {
    at.hash = to;
    arrive(hash, (x) => (hash = x));
  };
  beforeEach(() => {
    hash = at.hash = "";
    vi.stubGlobal("location", at);
    vi.stubGlobal("history", { replaceState: (_: unknown, __: string, url: string) => void (at.hash = url.slice("/?x=1".length)) });
    contents.open = { ship: "s1", capture: false };
  });
  afterEach(() => {
    closeContents();
    vi.unstubAllGlobals();
  });
  it("closes it, for any other view", () => {
    for (const to of ["#tools", "#fleet", "#actions", "#more", "#ops", "#hangar"]) {
      contents.open = { ship: "s1", capture: false };
      link(to);
      expect([contents.open, hash], to).toEqual([null, to]);
    }
    let went = 0;
    leaveCockpit(() => went++);
    expect(went, "and with none open it just goes").toBe(1);
  });
  it("asks first when something is typed, and the page and its address stay", () => {
    contents.typed = true;
    link("#tools");
    expect(contents.open).not.toBeNull();
    expect([hash, at.hash]).toEqual(["", ""]);
    contents.leave = null; // Stay
    link("#fleet");
    leaveAnyway();
    expect([contents.open, contents.typed, contents.leave]).toEqual([null, false, null]);
    expect([hash, at.hash], "the one asked for last").toEqual(["#fleet", "#fleet"]);
  });
  it("stays open where the cockpit does", () => {
    contents.typed = true;
    link("");
    expect(contents.open).not.toBeNull();
    expect(contents.leave).toBeNull();
  });
});
