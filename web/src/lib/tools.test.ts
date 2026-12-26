import { beforeEach, describe, expect, it } from "vitest";
import { leaveAnyway, leaveTools, pickTool, toolLine, toolName, toolPick, unsaved, type ToolId, type ToolSession } from "./tools.svelte";

// Two tools' names, whatever the list has: only their being different matters here.
const [here, there] = ["mining", "another"] as ToolId[];

describe("picking a tool with something unsaved (318.1)", () => {
  beforeEach(() => {
    unsaved.what = unsaved.next = unsaved.leave = null;
    pickTool(here);
  });
  it("goes at once when nothing is", () => {
    pickTool(there);
    expect(toolPick.id).toBe(there);
  });
  it("asks first, and stays until it's answered", () => {
    unsaved.what = "Update contents";
    pickTool(there);
    expect(toolPick.id).toBe(here);
    expect(unsaved.next).toBe(there);
    pickTool(there, true);
    expect(toolPick.id).toBe(there);
    expect([unsaved.what, unsaved.next]).toEqual([null, null]);
  });
  it("asks before leaving for another view too (382.2)", () => {
    let left = 0;
    leaveTools(() => left++);
    expect(left).toBe(1);
    unsaved.what = "Update contents";
    leaveTools(() => left++);
    expect(left).toBe(1);
    leaveAnyway();
    expect(left).toBe(2);
    expect([unsaved.what, unsaved.next, unsaved.leave]).toEqual([null, null, null]);
    expect(toolPick.id).toBe(here);
  });
  it("goes to the tool asked for once the answer is to leave", () => {
    unsaved.what = "Update contents";
    pickTool(there);
    leaveAnyway();
    expect(toolPick.id).toBe(there);
  });
  it("doesn't ask about the tool it's on", () => {
    unsaved.what = "Update contents";
    pickTool(here);
    expect(unsaved.next).toBeNull();
  });
});

it("names a tool after a place, and keeps its id", () => {
  expect([toolName("mining"), toolName("refinery")]).toEqual(["Quarry", "Refinery"]);
});

it("says a tool's running session where it's picked, else what it's for", () => {
  const run = { activity: "mining", active_ms: 3600000, active_since: 1000 } as ToolSession;
  const mining = { id: "mining", sub: "Your mining runs" };
  expect(toolLine(mining, null, 1000)).toEqual({ text: "Your mining runs", live: false });
  expect(toolLine(mining, run, 1000 + 12 * 60000)).toEqual({ text: "Session running · 1h 12m in the game", live: true });
  expect(toolLine({ id: "refinery", sub: "Your refinery jobs" }, run, 1000).live).toBe(false);
});
