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
    expect(html.indexOf("Blueprint not owned")).toBeLessThan(html.indexOf("Titanium 0 of 0.5 SCU"));
  });
  it("says nothing of it otherwise", () => {
    const html = step(line({}));
    expect(html).toMatch(/Test Rifle[\s\S]*Titanium 0 of 0\.5 SCU/);
    expect(html).not.toContain("Blueprint not owned");
  });
});

describe("a step in How (decision 530.1)", () => {
  beforeEach(() => (shopping.list = "a"));
  const gem = { ...line({ id: "m", what: "Quillonite", kind: "gem", how: null, amount: 5, met: 1, left: 4 }), craft: undefined, quality: null, asked: 0, for: [], loose: [] };
  const ore = { id: "c", n: 0.2, quality: null, place: "Test Station", inside: null, refining: true, ready: 5000 };
  const shown = (m: object, writes = true) => {
    shopping.at = "none";
    const state = { lists: [{ ...list(line({ craft: { s: 60, of: [{ what: "Quillonite", unit: "count", n: 5, min: 0 }], choice: false } })), materials: [m] }], undo: null } as never;
    return render(ShoppingPage, { props: { state, host: { ...host, writes } } }).body;
  };
  it("has one tap for a piece, and its own way to another amount", () => {
    const html = shown({ ...gem, coming: [] });
    expect(html).toMatch(/1 of 5[\s\S]*Add 1<[\s\S]*aria-label="Another amount"/);
    expect(html.indexOf("Mine or find")).toBeLessThan(html.indexOf("After step 1"));
  });
  it("asks for the amount where a quality is wanted, and says what's on its way", () => {
    const html = shown({ ...gem, quality: 500, coming: [ore] });
    expect(html).toContain("1 of 5, quality 500+");
    expect(html).toContain("Add amount…");
    expect(html).not.toContain("Add 1<");
    expect(html).toMatch(/0\.2 SCU being refined at Test Station, ready at /);
  });
  it("only shows, where nothing may be changed", () => {
    const html = shown({ ...gem, coming: [] }, false);
    expect(html).toContain("1 of 5");
    expect(html).not.toMatch(/Add 1<|Another amount/);
  });
});
