import { describe, expect, it } from "vitest";
import { answered, coarseRules } from "./touch-css";
import { fingers } from "./touch.svelte";

describe("finger-sized controls", () => {
  it("follow the main pointer, or a touch on a PC with a mouse (issue #322)", () => {
    expect(fingers("auto", true, false)).toBe(true); // a phone or tablet
    expect(fingers("auto", false, false)).toBe(false); // a mouse, touch screen or not
    expect(fingers("auto", false, true)).toBe(true); // ...once it's been touched
    expect(fingers("mouse", true, true)).toBe(false);
    expect(fingers("touch", false, false)).toBe(true);
  });

  it("finds the rules that ask, however deep, and no others", () => {
    const rule = (mediaText: string | null, cssRules: unknown[] = []) => ({ ...(mediaText === null ? {} : { media: { mediaText } }), cssRules });
    const deep = rule("(pointer: coarse)");
    const top = rule("(pointer:coarse) and (max-width: 760px)");
    const found = coarseRules([rule("(hover: hover)"), rule(null, [rule(null, [deep])]), top] as never);
    expect(found).toEqual([deep, top]);
  });

  it("answers the pointer and leaves the rest of the query", () => {
    expect(answered("(pointer: coarse)", true)).toBe("(min-width: 0px)");
    expect(answered("(pointer:coarse) and (max-width: 760px)", false)).toBe("(max-width: 0px) and (max-width: 760px)");
    expect(answered("(any-pointer: coarse)", true)).toBe("(any-pointer: coarse)");
  });
});
