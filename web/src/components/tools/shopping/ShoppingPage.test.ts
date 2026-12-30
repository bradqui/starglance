import { render } from "svelte/server";
import { beforeEach, describe, expect, it } from "vitest";
import { shopping, type Line, type List } from "../../../lib/shopping.svelte";
import type { ToolHostInfo } from "../../../lib/tools.svelte";
import ShoppingPage from "./ShoppingPage.svelte";

const line = (o: Partial<Line>): Line => ({
  ...{ id: "l1", what: "Test Rifle", kind: "item", unit: "count", section: "Personal Weapons", category: "Rifles", ref: "rifle" },
  ...{ amount: 1, met: 0, left: 1, how: { t: "craft" }, craft: { s: 60, of: [{ what: "Titanium", unit: "SCU", n: 0.5, min: 0, id: "" }], choice: false } as unknown as Line["craft"], got: [], have: [] },
  ...o,
});
const list = (l: Line): List => ({ id: "a", name: "Weekend", done: false, closed: null, lines: [l], materials: [], met: 0, spent: 0 });
const host = { now: 0, where: null, framed: true, socket: "closed", writes: true, part: () => undefined, may: () => false } as unknown as ToolHostInfo;
/** The craft step of How. */
function step(l: Line): string {
  shopping.at = "none"; // opened from another tool: How is shown
  const html = render(ShoppingPage, { props: { state: { lists: [list(l)], undo: null }, host } }).body;
  return html.slice(html.indexOf('class="step craft'));
}

describe("a craft in How", () => {
  beforeEach(() => (shopping.list = "a"));
  it("says that its blueprint isn't owned, before its materials", () => {
    const html = step(line({ blueprint: "rifle" }));
    expect(html).toContain("Blueprint not owned");
    expect(html.indexOf("Blueprint not owned")).toBeLessThan(html.search(/Missing: |Materials ready/));
  });
  it("says nothing of it otherwise", () => {
    const html = step(line({}));
    expect(html).toMatch(/Test Rifle[\s\S]*(Missing: |Materials ready)/);
    expect(html).not.toContain("Blueprint not owned");
  });
});
