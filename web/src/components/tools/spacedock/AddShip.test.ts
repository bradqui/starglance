import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import PickShips from "../cargo/PickShips.svelte";
import AddShip from "./AddShip.svelte";

const page = (open: { cls: string; name: string } | null, have = 0) => render(AddShip, { props: { open, have, models: 3, back: false, onadded() {}, onclose() {} } }).body.replace(/<!--.*?-->/g, "");
const kite = { cls: "TEST_Kite", name: "Test Kite" };

describe("Add ship in Spacedock", () => {
  it("offers the one that's open before any search", () => {
    const html = page(kite);
    expect(html).toContain("Add the Test Kite");
    expect(html.indexOf("Add the Test Kite")).toBeLessThan(html.indexOf("Or pick others"));
    expect(html).not.toContain("already");
  });
  it("says you have one, and still adds another", () => {
    expect(page(kite, 1)).toMatch(/Add another Test Kite.*You have one already/s);
    expect(page(kite, 2)).toContain("You have 2 already");
  });
  it("is only the Ledger's picker with no ship open, without typing a name the files don't have", () => {
    const html = page(null);
    expect(html).toContain("Which ships are yours?");
    expect(html).not.toContain("Type its name");
    expect(render(PickShips, { props: { models: 3, onadded() {}, ontype() {} } }).body).toContain("Type its name");
  });
});
