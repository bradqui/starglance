import { describe, expect, it } from "vitest";
import { defaultPrefs, parsePrefs } from "../prefs.svelte";
import { edgeAt, readDocked, sizeFor, type Docked } from "./dock";

const usual: Docked = { open: false, dock: "right", cols: 3, rows: 2, align: "start" };

describe("the docked Actions", () => {
  it("grows away from its edge, a whole column or row at a time", () => {
    expect(sizeFor("right", 3, { x: -70, y: 400 }, 80)).toBe(4); // past the middle of the next
    expect(sizeFor("right", 3, { x: -30, y: 0 }, 80)).toBe(3);
    expect(sizeFor("right", 3, { x: 90, y: 0 }, 80)).toBe(2);
    expect(sizeFor("left", 3, { x: 90, y: 0 }, 80)).toBe(4);
    expect(sizeFor("bottom", 2, { x: 0, y: -90 }, 80)).toBe(3);
    expect(sizeFor("top", 2, { x: 0, y: 90 }, 80)).toBe(3);
  });

  it("stops at its smallest and biggest", () => {
    expect(sizeFor("right", 3, { x: -5000, y: 0 }, 80)).toBe(6);
    expect(sizeFor("right", 3, { x: 5000, y: 0 }, 80)).toBe(2);
    expect(sizeFor("bottom", 2, { x: 0, y: -5000 }, 80)).toBe(4);
    expect(sizeFor("bottom", 2, { x: 0, y: 5000 }, 80)).toBe(1);
  });

  it("goes to the edge it's dropped nearest to", () => {
    const wide = { left: 100, top: 50, width: 1600, height: 800 };
    expect(edgeAt({ x: 900, y: 820 }, wide)).toBe("bottom");
    expect(edgeAt({ x: 900, y: 60 }, wide)).toBe("top");
    expect(edgeAt({ x: 150, y: 450 }, wide)).toBe("left");
    expect(edgeAt({ x: 1650, y: 450 }, wide)).toBe("right");
    expect(edgeAt({ x: 900, y: 2000 }, wide)).toBe("bottom"); // dragged off the page
  });

  it("reads a saved one field by field", () => {
    expect(readDocked({ open: true, dock: "bottom", cols: 6, rows: 4, align: "end" }, usual)).toEqual({ open: true, dock: "bottom", cols: 6, rows: 4, align: "end" });
    expect(readDocked({ open: "yes", dock: "middle", cols: 40, rows: 1.5, align: 3 }, usual)).toEqual(usual);
    expect(readDocked(null, usual)).toEqual(usual);
  });

  it("is kept for the cockpit, the fleet view, and Tools apart", () => {
    const saved = { ...defaultPrefs(), actionsOpen: true, actionsDock: "left", fleetActions: { ...usual, open: true, dock: "bottom" }, toolsActions: { ...usual, cols: 2 }, buttonsFor: "touch" };
    const p = parsePrefs(JSON.parse(JSON.stringify(saved)));
    expect([p.actionsOpen, p.actionsDock]).toEqual([true, "left"]);
    expect(p.fleetActions).toEqual({ ...usual, open: true, dock: "bottom" });
    expect(p.toolsActions).toEqual({ ...usual, cols: 2 });
    expect(p.buttonsFor).toBe("touch");
    const before = parsePrefs({ actionsOpen: true, actionsDock: "top" }); // saved by 1.6
    expect([before.fleetActions, before.toolsActions]).toEqual([usual, usual]); // folded
    expect(before.buttonsFor).toBe("auto");
  });
});
