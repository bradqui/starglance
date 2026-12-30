import { afterEach, describe, expect, it } from "vitest";
import { byWhat, type Known, type Thing } from "./cargo";
import { showDefault, showWords } from "./lang/lang.svelte";
import { forName, lineName, shopping, type Line, type ShoppingPart } from "./shopping.svelte";
import { hasTwin, nameSaid, pieceSaid } from "./twins";

describe("two kinds of thing by one name", () => {
  afterEach(() => {
    showDefault();
    shopping.part = null;
  });
  it("are said with what each is, and nothing else is", () => {
    expect(nameSaid("Comet Core", "Helmets", true)).toBe("Comet Core (Helmet)");
    expect(nameSaid("Comet Core", "Torso", undefined)).toBe("Comet Core");
    expect(nameSaid("Comet Core", undefined, true)).toBe("Comet Core");
    expect(pieceSaid("Power Plants")).toBe("Power Plants"); // a price list's own word
    showWords("de", [{ "item.piece.helmet": "Helm" }]);
    expect(nameSaid("Comet Core", "Helmets", true)).toBe("Comet Core (Helm)");
  });
  it("are told by their name in any case, on any of your lists", () => {
    const line = (what: string, category: string) => ({ what, category }) as Line;
    const lists = [{ lines: [line("Comet Core", "Helmets"), line("Lamp", "Other")] }, { lines: [line("comet core", "Torso")] }];
    shopping.part = { lists, undo: null } as unknown as ShoppingPart;
    expect(lists.flatMap((l) => l.lines).map(lineName)).toEqual(["Comet Core (Helmet)", "Lamp", "comet core (Torso)"]);
    lists[1].lines[0].id = "c";
    expect([forName({ id: "c", what: "comet core" }), forName({ id: "gone", what: "Rope" })]).toEqual(["comet core (Torso)", "Rope"]);
    expect(hasTwin("Lamp", "Other", [line("Lamp", "Other")])).toBe(false);
  });
  it("are two rows in the Ledger, and one kind of thing stays one", () => {
    const thing = (id: string) => ({ id, what: "Comet Core", name: null, kind: "item", n: 1, unit: "count", quality: null }) as unknown as Thing;
    const known = (category: string, twin = true) => ({ category, twin }) as Known;
    const things = ["a", "b", "c"].map(thing);
    expect(byWhat(things).map((x) => x.n)).toEqual([3]); // nothing known of them
    const rows = byWhat(things, { a: known("Helmets"), b: known("Torso"), c: known("Helmets") });
    expect(rows.map((x) => x.parts.map((p) => p.id).join(""))).toEqual(expect.arrayContaining(["ac", "b"]));
    expect(byWhat(things, { a: known("Helmets", false), b: known("Helmets", false) })).toHaveLength(1);
  });
});
