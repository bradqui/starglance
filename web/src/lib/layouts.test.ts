import { describe, expect, it } from "vitest";
import { arrange, autoDeck, DECK_HOLD_MS, DeckHold } from "./layouts";
import { gridRows, PANELS } from "./panels";
import { defaultPrefs, parsePrefs } from "./prefs.svelte";

const all = () => true;
const cells = (areas: string[]) => areas.map((a) => a.split(" "));

describe("arrangements", () => {
  it("Center stage: Flight in the middle, systems either side, the deck under it", () => {
    const a = arrange("center", { aboard: true, deck: "flight", has: all });
    expect(a.panels.sort()).toEqual(["events", "flight", "fuel", "mission", "power", "status", "vitals", "weapons", "wingmates"]);
    const g = cells(a.areas);
    expect(g.every((r) => r.length === 12)).toBe(true);
    expect(g[0].slice(3, 9).every((c) => c === "flight")).toBe(true);
    expect(g[2].slice(3, 9).every((c) => c === "flight")).toBe(true);
  });

  it("gives a missing panel's space to its neighbour", () => {
    const a = arrange("center", { aboard: true, deck: "flight", has: (id) => id !== "wingmates" });
    expect(a.panels).not.toContain("wingmates");
    expect(cells(a.areas)[3].filter((c) => c === "mission").length).toBe(6);
  });

  it("on foot, Center stage shows what matters on foot", () => {
    const a = arrange("center", { aboard: false, deck: "foot", has: all });
    expect(a.panels.sort()).toEqual(["environment", "events", "mission", "vitals", "wingmates"]);
  });

  it("the deck: Flight and Ship on top, the deck's panels across the width below", () => {
    const combat = arrange("deck", { aboard: true, deck: "combat", has: all });
    expect(combat.panels).toEqual(expect.arrayContaining(["flight", "status", "weapons", "mission", "events"]));
    expect(cells(combat.areas).every((r) => r.length === 12 && !r.includes("rail"))).toBe(true);
    expect(arrange("deck", { aboard: true, deck: "flight", has: all }).panels).toEqual(
      expect.arrayContaining(["fuel", "power", "events"]),
    );
    // Ops: Contract 3, Activity 4, and the Op panel (the Wingmates slot) at the right end.
    const ops = arrange("deck", { aboard: true, deck: "ops", has: all });
    expect(cells(ops.areas)[1]).toEqual([...Array(3).fill("mission"), ...Array(4).fill("events"), ...Array(5).fill("wingmates")]);
    // A missing panel's space goes to its neighbour.
    const noContract = arrange("deck", { aboard: true, deck: "ops", has: (id) => id !== "mission" });
    expect(cells(noContract.areas)[1].filter((c) => c === "events").length).toBe(7);
  });

  it("every area is a rectangle (or the grid won't draw it)", () => {
    for (const mode of ["center", "deck"] as const)
      for (const deck of ["flight", "combat", "foot", "ops"] as const)
        for (const aboard of [true, false])
          for (const missing of ["wingmates", "mission", "environment", "none"]) {
            const a = arrange(mode, { aboard, deck, has: (id) => id !== missing });
            const g = cells(a.areas);
            for (const id of new Set(g.flat())) {
              const at = g.flatMap((r, y) => r.flatMap((c, x) => (c === id ? [[x, y]] : [])));
              const xs = at.map(([x]) => x);
              const ys = at.map(([, y]) => y);
              const w = Math.max(...xs) - Math.min(...xs) + 1;
              const h = Math.max(...ys) - Math.min(...ys) + 1;
              expect(at.length, `${mode}/${deck}/${aboard}/${missing}: ${id}`).toBe(w * h);
            }
          }
  });
});

describe("the deck picks itself", () => {
  it("combat first, then a live op, then on foot, else flight", () => {
    expect(autoDeck("combat", true)).toBe("combat");
    expect(autoDeck("cruise", true)).toBe("ops");
    expect(autoDeck("foot", false)).toBe("foot");
    expect(autoDeck("quantum", false)).toBe("flight");
    expect(autoDeck(null, false)).toBe("flight");
  });

  it("holds still for 5 seconds, except into combat", () => {
    const h = new DeckHold("flight", 0);
    expect(h.next("foot", 10_000)).toBe("foot");
    expect(h.next("flight", 10_000 + 1000)).toBe("foot"); // too soon
    expect(h.next("combat", 10_000 + 2000)).toBe("combat"); // at once
    expect(h.next("flight", 10_000 + 2000 + DECK_HOLD_MS)).toBe("flight");
  });
});

describe("layout preferences", () => {
  it("default to Center stage", () => {
    expect(defaultPrefs()).toMatchObject({ layout: "center" });
  });
  it("keep the fleet page's roster open unless folded", () => {
    expect(defaultPrefs().rosterOpen).toBe(true);
    expect(parsePrefs({ rosterOpen: false }).rosterOpen).toBe(false);
    expect(parsePrefs({ rosterOpen: "no" }).rosterOpen).toBe(true);
  });
  it("keep a saved layout and drop junk; a deck pin is never kept (it holds for the session)", () => {
    expect(parsePrefs({ layout: "deck", deckPin: "combat" })).toMatchObject({ layout: "deck" });
    expect(parsePrefs({ layout: "deck", deckPin: "combat" })).not.toHaveProperty("deckPin");
    expect(parsePrefs({ layout: "tiles" })).toMatchObject({ layout: "center" });
  });
});

describe("Grid filling the screen", () => {
  it("rows as the page lays them out, each as tall as its tallest panel likes", () => {
    const rows = gridRows([
      { id: "flight", span: 6 },
      { id: "status", span: 6 },
      { id: "fuel", span: 3 },
      { id: "power", span: 3 },
      { id: "weapons", span: 3 },
      { id: "vitals", span: 3 },
      { id: "events", span: 8 },
      { id: "wingmates", span: 6 }, // doesn't fit beside Activity: a row of its own
    ]);
    expect(rows.map((r) => r.ids)).toEqual([
      ["flight", "status"],
      ["fuel", "power", "weapons", "vitals"],
      ["events"],
      ["wingmates"],
    ]);
    expect(rows[0].height).toBe(PANELS.flight.height);
    expect(rows[0].height).toBeGreaterThan(rows[1].height);
  });

  it("drops a row with nothing to show, and the rest share the height", () => {
    // Game.log alone: Vitals and Environment need the stream, so the deck's top row goes.
    const logOnly = (id: string) => id !== "vitals" && id !== "environment" && id !== "wingmates";
    const deck = arrange("deck", { aboard: false, deck: "foot", has: logOnly });
    expect(deck.areas).toHaveLength(1);
    expect(deck.rows).toBe("minmax(0, 1fr)");
    expect(deck.panels).toEqual(["mission", "events"]);
    // Center stage keeps both rows: Contract takes the first, Activity the second.
    const center = arrange("center", { aboard: false, deck: "foot", has: logOnly });
    expect(center.areas).toHaveLength(2);
    expect(center.panels).toEqual(["mission", "events"]);
    // Nothing at all to show keeps the template as it is, rather than an empty grid.
    expect(arrange("center", { aboard: false, deck: "foot", has: () => false }).areas).toHaveLength(2);
  });
});
