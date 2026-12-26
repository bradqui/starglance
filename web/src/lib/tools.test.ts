import { beforeEach, describe, expect, it } from "vitest";
import { pickTool, toolLine, toolName, toolPick, toolSub, TOOLS, unsaved, type ToolId, type ToolSession } from "./tools.svelte";

// Two tools' names, whatever the list has: only their being different matters here.
const [here, there] = ["mining", "another"] as ToolId[];

describe("picking a tool with something unsaved (318.1)", () => {
  beforeEach(() => {
    unsaved.what = unsaved.next = null;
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
  it("doesn't ask about the tool it's on", () => {
    unsaved.what = "Update contents";
    pickTool(here);
    expect(unsaved.next).toBeNull();
  });
});

it("names a tool after a place, and keeps its id", () => {
  expect([toolName("mining"), toolName("refinery")]).toEqual(["Quarry", "Refinery"]);
});

it("has a name and a line for every tool in the list, and a name for one it doesn't know", () => {
  const names = TOOLS.map((x) => toolName(x.id));
  expect(new Set([...names, toolName("newer")]).size).toBe(TOOLS.length + 1);
  for (const x of TOOLS) expect(toolSub(x.id)).not.toBe(`tool.${x.id}.sub`);
  expect(toolName("newer")).toBe("Tools");
});

it("says a tool's running session where it's picked, else what it's for", () => {
  const run = { activity: "mining", active_ms: 3600000, active_since: 1000 } as ToolSession;
  const mining = { id: "mining", sub: "Your mining runs" };
  expect(toolLine(mining, null, 1000)).toEqual({ text: "Your mining runs", live: false });
  expect(toolLine(mining, run, 1000 + 12 * 60000)).toEqual({ text: "Session running · 1h 12m in the game", live: true });
  expect(toolLine({ id: "refinery", sub: "Your refinery jobs" }, run, 1000).live).toBe(false);
});
