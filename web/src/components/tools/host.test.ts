import { expect, it } from "vitest";

// The host is made anew on every clock tick, so a part of a page that's handed one of its texts
// straight from it is told of a change each second: Spacedock looked its open part up again and
// again. Handed on from a `$derived` of its own, it only hears when the text is another one.
it("no tool's page hands on where you are straight from the host", () => {
  const files = import.meta.glob("./**/*.svelte", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
  expect(Object.keys(files).length).toBeGreaterThan(20);
  const bad = Object.entries(files).filter(([, text]) => /=\{host\.(where|socket)\}/.test(text));
  expect(bad.map(([name]) => name)).toEqual([]);
});
