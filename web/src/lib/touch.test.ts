import { describe, expect, it } from "vitest";

// Touch screens get touch controls (spec decision 85, docs/UI.md "Touch screens"): a plain
// checkbox is a mouse's control. On/off is the kit's switch (.set-switch, role="switch"),
// ticking something off a list is the kit's tick box (.set-check). A plain checkbox stays
// only where a touch screen gets its own control instead; each is listed here with what.
const ALLOWED: Record<string, string> = {
  "components/HeaderAlerts.svelte": "lit tiles on a touch screen (its own CSS)",
  "components/fleet/Cards.svelte": "Hide offline and Hide not in game are switches on a touch screen",
  "components/fleet/HangarView.svelte": "its filters are switches on a touch screen",
};

const files = import.meta.glob("../**/*.svelte", { query: "?raw", import: "default", eager: true }) as Record<
  string,
  string
>;

/** Each <input ...> tag that's a checkbox, with the file it's in. */
function checkboxes(): { file: string; tag: string }[] {
  const out: { file: string; tag: string }[] = [];
  for (const [path, text] of Object.entries(files)) {
    const file = path.replace(/^\.\.\//, "");
    for (const m of text.matchAll(/<input\b[^>]*>/gs)) {
      if (/type="checkbox"/.test(m[0])) out.push({ file, tag: m[0].replace(/\s+/g, " ") });
    }
  }
  return out;
}

describe("touch controls", () => {
  it("finds the components", () => {
    expect(Object.keys(files).length).toBeGreaterThan(50);
    expect(checkboxes().length).toBeGreaterThan(3);
  });

  it("has no plain checkbox a finger can't use", () => {
    const plain = checkboxes().filter(
      ({ file, tag }) => !/class="[^"]*\bset-(switch|check)\b/.test(tag) && !/role="switch"/.test(tag) && !(file in ALLOWED),
    );
    expect(plain, "use the kit's switch (.set-switch) or tick box (.set-check)").toEqual([]);
  });
});
