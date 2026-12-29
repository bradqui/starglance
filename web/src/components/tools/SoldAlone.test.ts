import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import type { SoldAlone as Sale } from "../../lib/sold";
import SoldAlone from "./SoldAlone.svelte";

const sale = (id: string): Sale => ({ id, name: `Example Cooler ${id}`, t: 0, place: "Example Station", got: 341, n: 1 });
const page = (n: number, writes = true) =>
  render(SoldAlone, { props: { sales: Array.from({ length: n }, (_, i) => sale(String(i))), now: 0, writes, busy: false, onundo() {}, onseen() {} } }).body;

const SHOW = /\bShow\b/;
const OK = /\bOK\b/;

describe("sales recorded without asking", () => {
  it("are nothing when there are none", () => {
    expect(page(0)).not.toContain("<section");
  });
  it("show a single one in full, with its Undo", () => {
    expect(page(1)).toMatch(/Example Cooler 0[\s\S]*Undo/);
    expect(page(1)).not.toContain("aria-expanded");
  });
  it("are one line when there are several, which opens", () => {
    const body = page(5);
    expect(body).toContain("5 sales recorded from the game's log");
    expect(body).toMatch(/aria-expanded="false" aria-controls="([^"]+)"[\s\S]*id="\1"/);
    expect(body).toMatch(SHOW);
    expect(body).toMatch(OK);
    expect(body).not.toContain("Example Cooler");
  });
  it("can be opened on a device that only reads, and nothing else", () => {
    expect(page(5, false)).toMatch(SHOW);
    expect(page(5, false)).not.toMatch(OK);
  });
});
