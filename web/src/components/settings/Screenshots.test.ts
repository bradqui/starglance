import { render } from "svelte/server";
import { expect, it } from "vitest";
import type { Captures } from "../../lib/tools.svelte";
import Screenshots from "./Screenshots.svelte";

const group = (captures: Captures, writes = true) => render(Screenshots, { props: { captures, writes } }).body;

it("says how many the game took for Starglance, with a way to delete them", () => {
  const some = group({ count: 14, bytes: 9.2 * 1_048_576, auto_delete: false });
  expect(some).toContain("14 screenshots, 9.2 MB");
  expect(some).toContain(">Delete<");
  expect(some).toContain("never your own");
});
it("has nothing to delete where there are none, or the records are a newer version's", () => {
  expect(group({ count: 0, bytes: 0, auto_delete: true })).toContain("No screenshots");
  expect(group({ count: 0, bytes: 0, auto_delete: true })).not.toContain(">Delete<");
  expect(group({ count: 3, bytes: 5, auto_delete: true }, false)).not.toContain(">Delete<");
});
