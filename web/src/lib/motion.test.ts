import { afterEach, describe, expect, it, vi } from "vitest";
import { dialog, drawer, ease, fade, fold, pop, slide, slides, LARGE, USUAL } from "./motion";

// How things come and go (decision 283.6). Svelte's transitions run outside CSS, so the
// page's own rule for reduced motion (app.css) doesn't reach them: each says so itself.
const styles = { transform: "none", opacity: "1", height: "40px", paddingTop: "4px", paddingBottom: "4px", marginTop: "0px", marginBottom: "0px", borderTopWidth: "1px", borderBottomWidth: "0px" };
function page(reduced: boolean, phone = false) {
  vi.stubGlobal("matchMedia", () => ({ matches: reduced }));
  vi.stubGlobal("getComputedStyle", () => styles);
  vi.stubGlobal("document", { documentElement: { classList: { contains: () => phone } } });
}
afterEach(() => vi.unstubAllGlobals());
const node = {} as Element;
const last = (t: ReturnType<typeof pop>, direction = "in") => (typeof t === "function" ? (t as (w: object) => { duration?: number; css?: (t: number, u: number) => string })({ direction }) : t);

describe("motion", () => {
  it("is none where the device asks for less", () => {
    page(true);
    for (const t of [pop(node), last(pop(node, {}, { direction: "both" })), fade(node), drawer(node), fold(node), ease(node), last(dialog(node))]) expect((t as { duration: number }).duration).toBe(0);
  });
  it("ends where the thing really is", () => {
    page(false);
    expect(last(pop(node, { from: "top" })).css!(1, 0)).toMatch(/translate\(0px, 0px\) scale\(1\); opacity: 1$/);
    expect(last(fold(node)).css!(1, 0)).toMatch(/height: 40px; padding-top: 4px/);
    expect(last(drawer(node)).css!(1, 0)).toBe("transform: translate(0%, 0%)");
  });
  it("goes faster than it comes", () => {
    page(false);
    for (const [both, d] of [[pop(node, {}, { direction: "both" }), USUAL], [fold(node, {}, { direction: "both" }), USUAL], [drawer(node, {}, { direction: "both" }), LARGE]] as const) {
      expect(last(both, "in").duration).toBe(d);
      expect(last(both, "out").duration!).toBeLessThan(d);
    }
  });
  it("starts and stops a drawer softly, coming and going", () => {
    page(false);
    expect([slide(0), slide(1)]).toEqual([0, 1]);
    expect(slide(0.05)).toBeLessThan(0.05);
    expect(slide(0.95)).toBeGreaterThan(0.99);
    for (const way of ["in", "out"]) expect((last(drawer(node, {}, { direction: "both" }), way) as { easing?: unknown }).easing).toBe(slide);
  });
  it("brings a phone's dialog up from the bottom, as the sheet it is there", () => {
    page(false, true);
    expect(last(dialog(node)).css!(0, 1)).toBe("transform: translate(0%, 100%)");
  });
  it("slides the mark over from the last pick, once there's a new one", async () => {
    page(false);
    const at = (left: number) => ({ offsetLeft: left, offsetTop: 0, offsetWidth: 50, offsetHeight: 20, isConnected: true, animate: vi.fn() });
    const [a, b] = [at(0), at(50)];
    let on = a;
    const style = { setProperty: vi.fn() };
    const s = slides({ querySelector: () => on, style } as unknown as HTMLElement);
    expect(style.setProperty).toHaveBeenCalledWith("-webkit-tap-highlight-color", "transparent");
    s.update();
    await new Promise((r) => setTimeout(r));
    expect(a.animate).not.toHaveBeenCalled();
    on = b;
    s.update();
    await new Promise((r) => setTimeout(r));
    expect(b.animate.mock.calls[0][0][0].transform).toContain("translate(-50px, 0px)");
    expect(b.animate.mock.calls[0][1].pseudoElement).toBe("::before");
  });
});
