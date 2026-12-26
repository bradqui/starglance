import { describe, expect, it } from "vitest";
import en from "../../lang/en.json";
import {
  autoLayout, blank, canSwitch, choices, cleanText, copyFor, framed, freeSpot, MAX_LAYOUTS, MAX_PARTS, named, NAME_LEN, needsFleet, parseLayout, parseLayouts, placeAt, resized,
  screenKey, screenName, screenOf, SCREEN_IDS, SCREENS, shownLayout, tooSmall, withBox, withCopy, without, withPart, type CustomLayout, type LayoutPart, type NewPart, type PanelPart, type ScreenId,
} from "./model";
import { SAMPLES } from "./sample";
import { starter, starterRows, STARTERS } from "./starters";

const speed: NewPart = { kind: "reading", reading: "speed", display: "number" };
const group: NewPart = { kind: "group", title: "Box" };
const add = (l: CustomLayout, p: NewPart, x: number, y: number): [CustomLayout, string] => {
  const r = withPart(l, p, { x, y });
  if (!r) throw new Error(`no room at ${x},${y}`);
  return [r.layout, r.id];
};
const part = (l: CustomLayout, id: string) => l.parts.find((p) => p.id === id)!;
const raw = (parts: unknown[], more: Record<string, unknown> = {}) => ({ id: "l1", name: "Mine", screen: "desktop", cols: 48, rows: 25, parts, ...more });

describe("placing", () => {
  it("never puts one part over another, nor off the edge", () => {
    const [l, a] = add(blank("X", "desktop"), speed, 0, 0);
    expect(withPart(l, speed, { x: 1, y: 1 })).toBeNull();
    expect(withPart(l, speed, { x: 47, y: 0 })).toBeNull();
    expect(withBox(l, a, { x: -1, y: 0, w: 5, h: 3 })).toBeNull();
    const next = withPart(l, speed)!;
    expect(part(next.layout, next.id)).toMatchObject({ x: 5, y: 0, w: 5, h: 3 });
    expect(withBox(next.layout, next.id, { x: 4, y: 0, w: 5, h: 3 })).toBeNull();
  });
  it("keeps a part at least as big as it can be read", () => {
    const [l, a] = add(blank("X", "desktop"), speed, 0, 0);
    expect(withBox(l, a, { x: 0, y: 0, w: 2, h: 3 })).toBeNull();
    expect(part(withBox(l, a, { x: 0, y: 0, w: 3, h: 1 })!, a)).toMatchObject({ w: 3, h: 1 });
  });
  it("starts a part smaller when there's no room for its usual size", () => {
    const tight = { ...blank("X", "desktop"), cols: 4, rows: 4 };
    expect(withPart(tight, { kind: "reading", reading: "speed", display: "dial" })!.layout.parts[0]).toMatchObject({ w: 4, h: 4 });
    expect(freeSpot(withPart(tight, { kind: "reading", reading: "speed", display: "dial" })!.layout, 1, 1)).toBeNull();
  });
  it("puts a part dropped in a group in it, and moves, copies and deletes them together", () => {
    let [l, g] = add(blank("X", "desktop"), group, 0, 0);
    let s: string;
    [l, s] = add(l, speed, 1, 1);
    expect(part(l, s).in).toBe(g);
    expect(framed(part(l, s))).toBe(false);
    // Half in and half out is nowhere.
    expect(withBox(l, s, { x: 14, y: 1, w: 5, h: 3 })).toBeNull();
    const moved = withBox(l, g, { ...part(l, g), x: 10, y: 5 })!;
    expect(part(moved, s)).toMatchObject({ x: 11, y: 6, in: g });
    // It can't be made smaller than what's in it.
    expect(withBox(l, g, { x: 0, y: 0, w: 4, h: 12 })).toBeNull();
    const copied = withCopy(l, g)!;
    expect(copied.layout.parts).toHaveLength(4);
    expect(copied.layout.parts.filter((p) => p.in === copied.id)).toHaveLength(1);
    expect(without(l, g).parts).toEqual([]);
    const out = withBox(l, s, { x: 20, y: 0, w: 5, h: 3 })!;
    expect(part(out, s).in).toBeUndefined();
    expect(framed(part(out, s))).toBe(true);
  });
  it("shows a whole panel's name and its border separately, and neither in a group", () => {
    let [l, g] = add(blank("X", "desktop"), group, 0, 0);
    let a: string;
    [l, a] = add(l, { kind: "panel", panel: "vitals" }, 20, 0);
    const alone = part(l, a) as PanelPart;
    expect([framed(alone), named(alone)]).toEqual([true, true]);
    expect([framed({ ...alone, frame: false }), named({ ...alone, frame: false })]).toEqual([false, true]);
    expect([framed({ ...alone, unnamed: true }), named({ ...alone, unnamed: true })]).toEqual([true, false]);
    const inside = { ...alone, in: g };
    expect([framed(inside), named(inside)]).toEqual([false, false]);
    expect(named({ ...inside, unnamed: false })).toBe(true);
    // Both choices are kept in the file, off or on.
    for (const unnamed of [true, false]) expect(parseLayout({ ...l, parts: [{ ...alone, unnamed, frame: unnamed }] })!.parts[0]).toMatchObject({ unnamed, frame: unnamed });
  });
  it("won't cut a part off when the grid gets smaller", () => {
    const [l] = add(blank("X", "desktop"), speed, 40, 20);
    expect(resized(l, 44, 25)).toBeNull();
    expect(resized(l, 45, 23)).toMatchObject({ cols: 45, rows: 23 });
  });
  it("stops at the most parts there may be", () => {
    const l = { ...blank("X", "desktop"), parts: Array.from({ length: MAX_PARTS }, (_, i) => ({ id: `p${i}`, x: 0, y: 0, w: 1, h: 1, kind: "note" }) as LayoutPart) };
    expect(withPart(l, speed)).toBeNull();
  });
});

describe("the starters", () => {
  for (const s of STARTERS)
    for (const screen of SCREEN_IDS)
      it(`${s.name} for ${SCREENS[screen].name}`, () => {
        for (const fleet of [true, false]) {
          const l = starter(s.id, screen, { fleet });
          // Every part is there: none was dropped for overlapping, sticking out or a wrong name.
          expect(l.parts).toHaveLength(starterRows(s.id, screen, fleet).length);
          expect(l.when).toBe(s.when);
          expect(needsFleet(l)).toBe(fleet && l.parts.some((p) => p.kind === "panel" && p.panel === "wingmates"));
          expect(tooSmall(l)).toEqual([]);
          // Nothing smaller than it reads well at, and each stays where it is when nudged.
          for (const p of l.parts) {
            expect(placeAt({ ...l, parts: l.parts }, p, { id: p.id, group: p.kind === "group" })).not.toBeNull();
            expect(withBox({ ...l, parts: [{ ...p, w: p.w + 1, h: p.h + 1, in: undefined }] }, p.id, { x: p.x, y: p.y, w: p.w, h: p.h }), `${p.kind} at ${p.x},${p.y}`).not.toBeNull();
          }
        }
      });
});

describe("for another screen", () => {
  it("finds every part a place again", () => {
    const { layout, left } = copyFor(starter("flight", "desktop"), "tablet");
    expect(layout).toMatchObject({ screen: "tablet", cols: 30, rows: 19, name: "Flight", when: "flight" });
    expect(left).toBe(0);
    expect(parseLayout(layout)!.parts).toHaveLength(layout.parts.length);
  });
  it("says how many found none", () => {
    const { layout, left } = copyFor(starter("flight", "desktop"), "phone-sideways");
    expect(left).toBeGreaterThan(0);
    expect(layout.parts.length + left).toBe(starter("flight", "desktop").parts.filter((p) => p.kind !== "group").length);
  });
  it("is the same layout again for the same screen", () => {
    const l = starter("flight", "desktop");
    const { layout } = copyFor(l, "desktop", "Flight 2");
    expect(layout.parts).toHaveLength(l.parts.length);
    expect(layout.parts.some((p) => l.parts.some((q) => q.id === p.id))).toBe(false);
    expect(layout.parts.filter((p) => p.in).every((p) => layout.parts.some((q) => q.id === p.in))).toBe(true);
    // Two of one screen can't both be the one that comes up by itself.
    expect(layout.when).toBeUndefined();
  });
});

describe("which one is shown", () => {
  const of = (id: string, name: string, screen: ScreenId, when?: CustomLayout["when"]): CustomLayout => ({ ...blank(name, screen), id, ...(when ? { when } : {}) });
  const all = [of("a", "Flight", "desktop", "flight"), of("b", "Combat", "desktop", "combat"), of("c", "Flight", "tablet-upright", "flight"), of("d", "Pocket", "phone")];
  it("knows a screen by its size", () => {
    expect(screenOf(1920, 1080, false)).toBe("desktop");
    expect(screenOf(2560, 1080, false)).toBe("ultrawide");
    expect(screenOf(1180, 820, false)).toBe("tablet");
    expect(screenOf(820, 1180, false)).toBe("tablet-upright");
    expect(screenOf(390, 844, true)).toBe("phone");
    expect(screenOf(844, 390, true)).toBe("phone-sideways");
  });
  it("offers a layout made for this screen before its namesake", () => {
    expect(choices(all, "desktop").map((l) => l.id)).toEqual(["a", "b"]);
    expect(choices(all, "tablet-upright").map((l) => l.id)).toEqual(["c", "b"]);
    expect(choices(all, "phone").map((l) => l.id)).toEqual(["d"]);
    expect(choices(all, "phone-sideways")).toEqual([]);
  });
  it("follows the pick to this screen, and what you're doing without one", () => {
    expect(shownLayout(all, "a", "tablet-upright", "combat")!.id).toBe("c");
    expect(shownLayout(all, "b", "tablet-upright", "flight")!.id).toBe("b");
    expect(shownLayout(all, "auto", "desktop", "combat")!.id).toBe("b");
    expect(shownLayout(all, "auto", "desktop", "foot")!.id).toBe("a");
    expect(shownLayout(all, "gone", "desktop", "foot")!.id).toBe("a");
    expect(shownLayout(all, "d", "phone-sideways", "flight")).toBeNull();
    expect(shownLayout([], "auto", "desktop", "flight")).toBeNull();
  });
  it("switches by itself only where there's something to switch to", () => {
    expect(canSwitch(choices(all, "desktop"))).toBe(true);
    expect(canSwitch(choices(all, "phone"))).toBe(false);
    expect(autoLayout([of("x", "X", "desktop"), of("y", "Y", "desktop")], "combat")!.id).toBe("x");
  });
});

describe("reading a layout", () => {
  const speedAt = (x: number, y: number, more = {}) => ({ id: `s${x}${y}`, kind: "reading", reading: "speed", display: "dial", x, y, w: 5, h: 5, ...more });
  it("comes back as it was", () => {
    const l = starter("flight", "desktop", { fleet: true });
    expect(parseLayout(JSON.parse(JSON.stringify(l)))).toEqual(l);
  });
  it("drops what overlaps or sticks out, and works groups out from the places", () => {
    const l = parseLayout(raw([speedAt(0, 0), speedAt(2, 2), speedAt(46, 0), speedAt(11, 1, { in: "nowhere" }), { id: "g", kind: "group", x: 10, y: 0, w: 10, h: 10 }]))!;
    expect(l.parts.map((p) => p.id)).toEqual(["g", "s00", "s111"]);
    expect(l.parts[1].in).toBeUndefined();
    expect(l.parts[2].in).toBe("g");
  });
  it("keeps a newer version's parts and settings in this PC's file, and nobody else's", () => {
    const newer = raw([{ kind: "hologram", x: 3, spin: true }, speedAt(0, 0, { glow: 4 })], { mood: "calm" });
    const mine = parseLayout(newer)!;
    expect(mine.other).toEqual([{ kind: "hologram", x: 3, spin: true }]);
    expect(mine).toMatchObject({ mood: "calm" });
    expect(mine.parts[0]).toMatchObject({ glow: 4 });
    expect(parseLayout(JSON.parse(JSON.stringify(mine)))).toEqual(mine);
    const theirs = parseLayout(newer, false)!;
    expect(theirs.other).toBeUndefined();
    expect(Object.keys(theirs).sort()).toEqual(["cols", "id", "name", "parts", "rows", "screen"]);
    expect(Object.keys(theirs.parts[0]).sort()).toEqual(["display", "h", "id", "kind", "reading", "w", "x", "y"]);
  });
  it("keeps a text's size and side, and only the ones there are", () => {
    const at = (x: object) => parseLayout(raw([{ id: "a", kind: "reading", reading: "speed", display: "number", x: 0, y: 0, w: 5, h: 3, ...x }]))!.parts[0];
    expect(at({ text: "fill", align: "right" })).toMatchObject({ text: "fill", align: "right" });
    expect(at({ text: "9000px", align: "url(x)" })).not.toHaveProperty("text");
    expect(at({ text: "9000px", align: "url(x)" })).not.toHaveProperty("align");
  });
  it("keeps a gauge's pieces, color, and what's inside it, and only the ones there are", () => {
    const at = (x: object) => parseLayout(raw([speedAt(0, 0, x)]), false)!.parts[0];
    const look = { pieces: { outer: "holo", pointer: "line" }, color: "nav", inner: "hull" };
    expect(at(look)).toMatchObject(look);
    // Drawn as something else for now, it's still there to go back to.
    expect(at({ ...look, display: "bar", h: 2 })).toMatchObject(look);
    expect(at({ inner: "none" })).toMatchObject({ inner: "none" });
    const bad = at({ pieces: { outer: "url(x)", ring: 3, more: { a: 1 } }, color: "red;background:url(x)", inner: "constructor" });
    for (const k of ["pieces", "color", "inner"]) expect(bad).not.toHaveProperty(k);
  });
  it("takes nothing it can't name", () => {
    for (const junk of [null, 1, "x", [], {}, { parts: 3 }, { parts: {} }]) expect(parseLayout(junk)).toBeNull();
    const l = parseLayout(
      raw(
        [
          { kind: "reading", reading: "constructor", display: "dial", x: 0, y: 0, w: 5, h: 5 },
          { kind: "reading", reading: "speed", display: "toString", x: 0, y: 0, w: 5, h: 5 },
          { kind: "panel", panel: "__proto__", x: 0, y: 0, w: 5, h: 5 },
          { kind: "action", button: "script", action: "v_eject", x: 0, y: 0, w: 5, h: 5 },
          { kind: "action", button: "button", action: "<img src=x>", icon: "url(x)", treatment: "javascript:", x: 0, y: 0, w: 5, h: 5 },
          "speed", null, [1],
        ],
        { screen: "hasOwnProperty", cols: 1e9, rows: NaN, name: "  \u202eevil\u0000\n<b>name</b>  ", when: "always" },
      ),
      false,
    )!;
    expect(l).toMatchObject({ screen: "desktop", cols: 80, rows: 25, name: "evil <b>name</b>" });
    expect(l.when).toBeUndefined();
    expect(l.parts).toHaveLength(1);
    expect(l.parts[0]).toEqual({ id: expect.any(String), kind: "action", button: "button", action: null, x: 0, y: 0, w: 5, h: 5 });
  });
  it("never lets a file reach the language's own names", () => {
    const l = parseLayout(JSON.parse(`{"id":"l1","name":"X","__proto__":{"own":1},"parts":[{"kind":"note","title":"Hi","x":0,"y":0,"w":4,"h":1,"__proto__":{"own":1},"constructor":{"own":1}}]}`))!;
    expect(({} as { own?: number }).own).toBeUndefined();
    expect((l as unknown as { own?: number }).own).toBeUndefined();
    expect((l.parts[0] as unknown as { own?: number }).own).toBeUndefined();
    expect(Object.hasOwn(l.parts[0], "constructor")).toBe(false);
  });
  it("keeps to its limits", () => {
    expect(parseLayout(raw(Array.from({ length: 900 }, (_, i) => ({ kind: "note", title: "n", x: i % 48, y: Math.floor(i / 48), w: 1, h: 1 }))))!.parts).toHaveLength(MAX_PARTS);
    expect(parseLayouts(Array.from({ length: 90 }, () => raw([])))).toHaveLength(MAX_LAYOUTS);
    expect(new Set(parseLayouts([raw([]), raw([])]).map((l) => l.id)).size).toBe(2);
    expect([...cleanText("🚀".repeat(400))]).toHaveLength(NAME_LEN);
    expect(cleanText("a\u200b\u2066b\u3164c\t\td")).toBe("a b c d");
  });
});

describe("the words", () => {
  // These tables keep their English for the pages not moved to keys yet (decision 326.1),
  // held to the keys here until the last of those is moved and the fields can go.
  it("says in the tables what the keys say", () => {
    for (const id of SCREEN_IDS) expect([en[`screen.${screenKey(id)}.name`], screenName(id)], id).toEqual([SCREENS[id].name, SCREENS[id].name]);
    for (const s of STARTERS) expect(en[`starter.${s.id}.name`], s.id).toBe(s.name);
  });
  it("has the words of every table that holds only ids", () => {
    for (const s of STARTERS) expect(en[`starter.${s.id}.blurb`], s.id).toBeTruthy();
    for (const s of SAMPLES) expect(en[`custom.preview.${s.id}`], s.id).toBeTruthy();
  });
});
