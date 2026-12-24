import { beforeEach, describe, expect, it } from "vitest";
import { pickTool, toolPick, unsaved, type ToolId } from "./tools.svelte";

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
