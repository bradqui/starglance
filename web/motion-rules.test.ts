import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { COME, LARGE, QUICK, SLIDE, USUAL } from "./src/lib/motion";

// One language of motion for the whole page (docs/MOTION.md). What a test can hold of it:
// motions come from lib/motion.ts, styles use the named times, and only signals repeat.
// Something that has to differ is listed here with why.
const SRC = resolve(__dirname, "src");
const files = (readdirSync(SRC, { recursive: true }) as string[])
  .map((f) => f.replaceAll("\\", "/"))
  .filter((f) => /\.(svelte|css|ts)$/.test(f) && !f.endsWith(".test.ts") && !f.startsWith("showcase/"))
  .map((file) => ({ file, text: readFileSync(resolve(SRC, file), "utf8").replace(/\/\*.*?\*\//gs, "") }));
const css = files.find((f) => f.file === "app.css")!.text;

/** Styles with times of their own. */
const OWN_TIME: Record<string, string> = {
  "designs.css": "each design's Actions buttons: how a key feels",
  "components/Bar.svelte": "a reading: the bar gliding to its level",
  "components/gauges/Ring.svelte": "a reading",
  "components/gauges/Tank.svelte": "a reading",
  "components/parts/Orb.svelte": "a reading: the level rising and falling",
  "components/panels/ShipPanel.svelte": "a reading: the drawing's faces taking their color",
  "components/ShipHolo.svelte": "the loading bar, as the model comes in",
};
/** What repeats in a way of its own: the file, and the animation. */
const OWN_LOOP: Record<string, string> = {
  "components/Radar.svelte sweep": "the radar while it looks for the game",
  "components/Radar.svelte blip": "the radar's dot, lit as the sweep reaches it",
  "components/panels/FlightPanel.svelte qt": "the dial's glow in quantum travel",
  "components/panels/ShipPanel.svelte flicker": "the engines",
  "components/ShipHolo.svelte hvbusy": "a ship's model loading",
};
const SIGNALS = ["pulse var(--alive)", "pulse var(--going)", "pulse var(--look)", "flash var(--alarm)", "alarm var(--alarm)"];

/** Each `transition:` and `animation:` of a file's styles. */
function declared(text: string, file: string): string[] {
  const style = file.endsWith(".css") ? text : [...text.matchAll(/<style[^>]*>(.*?)<\/style>/gs)].map((m) => m[1]).join("\n");
  return [...style.matchAll(/(?:^|[\s;{])(?:transition|animation)(?:-duration)?:\s*([^;}]+)/g)].map((m) => m[1].replace(/\s+/g, " ").trim());
}
const styles = files.filter((f) => !f.file.endsWith(".ts")).flatMap(({ file, text }) => declared(text, file).map((value) => ({ file, value })));
const has = (re: RegExp) => files.filter((f) => re.test(f.text)).map((f) => f.file);

describe("motion's language (docs/MOTION.md)", () => {
  it("finds the page's files and styles", () => {
    expect(files.length).toBeGreaterThan(150);
    expect(styles.length).toBeGreaterThan(50);
  });

  it("has the same times in styles as in code", () => {
    const token = (name: string) => css.match(new RegExp(`--${name}:\\s*([^;]+);`))?.[1];
    expect({ quick: token("quick"), usual: token("usual"), large: token("large"), come: token("come"), slide: token("slide") }).toEqual({
      quick: `${QUICK / 1000}s`, usual: `${USUAL / 1000}s`, large: `${LARGE / 1000}s`, come: COME, slide: SLIDE,
    });
  });

  it("takes its motions from lib/motion.ts", () => {
    expect(has(/from "svelte\/(transition|animate)"/), "use a motion from lib/motion.ts, or add one there").toEqual(["lib/motion.ts"]);
    expect(has(/\.animate\(/), "a scripted motion belongs in lib/motion.ts").toEqual(["lib/motion.ts"]);
    expect(has(/duration: ?[1-9]/).filter((f) => f.endsWith(".svelte")), "use QUICK, USUAL or LARGE").toEqual([]);
  });

  it("asks for less motion in one place", () => {
    expect(has(/matchMedia\([^)]*prefers-reduced-motion/), "ask calm() from lib/motion.ts").toEqual(["lib/motion.ts"]);
  });

  it("uses the named times in styles", () => {
    const own = styles.filter(({ file, value }) => !(file in OWN_TIME) && !/\binfinite\b/.test(value) && /(^|[\s,(])\d*\.?\d+m?s\b/.test(value));
    expect(own, "use --quick, --usual or --large").toEqual([]);
  });

  it("repeats only what's a signal", () => {
    const loops = styles.filter(({ file, value }) => /\binfinite\b/.test(value) && file !== "designs.css");
    expect(loops.length).toBeGreaterThan(10);
    const other = loops.filter(({ file, value }) => !(`${file} ${value.split(" ")[0]}` in OWN_LOOP) && !SIGNALS.some((s) => value.startsWith(s)));
    expect(other, "a loop is a signal: --alive, --going, --look or --alarm").toEqual([]);
  });

  it("keeps an Actions button still unless what it controls is moving, or its guard is lifted", () => {
    const loops = [...files.find((f) => f.file === "designs.css")!.text.matchAll(/([^{}]+)\{[^{}]*\binfinite\b[^{}]*\}/g)].map((m) => m[1].trim());
    expect(loops.length).toBeGreaterThan(4);
    expect(loops.filter((s) => !/\.act\.(moving|turning|open)\b/.test(s))).toEqual([]);
  });

  it("never flashes faster than is safe", () => {
    for (const name of ["alive", "going", "look", "alarm"]) expect(parseFloat(css.match(new RegExp(`--${name}:\\s*([\\d.]+)s`))![1])).toBeGreaterThanOrEqual(0.8);
  });

  it("lists nothing that's gone", () => {
    for (const f of Object.keys(OWN_TIME)) expect(styles.some((s) => s.file === f), f).toBe(true);
    for (const k of Object.keys(OWN_LOOP)) expect(styles.some((s) => k === `${s.file} ${s.value.split(" ")[0]}` && /infinite/.test(s.value)), k).toBe(true);
  });
});
