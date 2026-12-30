import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import PickShips from "../cargo/PickShips.svelte";
import AddShip from "./AddShip.svelte";

const page = (open: { cls: string; name: string } | null, have = 0) => render(AddShip, { props: { open, have, models: 3, back: false, onadded() {}, onclose() {} } }).body;
const kite = { cls: "TEST_Kite", name: "Test Kite" };

describe("Add ship in Spacedock", () => {
  it("offers the one that's open before any search", () => {
    const html = page(kite);
    expect(html).toContain("Add Test Kite");
    expect(html.indexOf("Add Test Kite")).toBeLessThan(html.indexOf("Other ships"));
    expect(html).not.toContain("Owned");
  });
  it("says you have one, and still adds another", () => {
    expect(page(kite, 1)).toMatch(/Add another Test Kite.*Owned: 1/s);
    expect(page(kite, 2)).toContain("Owned: 2");
  });
  it("is only the Ledger's picker with no ship open, without typing a name the files don't have", () => {
    const html = page(null);
    expect(html).toContain("Select your ships");
    expect(html).not.toContain("Enter a name manually");
    expect(render(PickShips, { props: { models: 3, onadded() {}, ontype() {} } }).body).toContain("Enter a name manually");
  });
});
