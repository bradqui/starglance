import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { touch } from "./touch.svelte";
import { AFTER_MS, typing } from "./typing";

class Field extends EventTarget {
  focus = () => this.dispatchEvent(new Event("focus"));
  blur = () => this.dispatchEvent(new Event("blur"));
}
class View extends EventTarget {
  height = 800;
  to(h: number) {
    this.height = h;
    this.dispatchEvent(new Event("resize"));
  }
}
let field: Field, view: View, said: boolean[], gone: () => void;
beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("visualViewport", (view = new View()));
  vi.spyOn(touch, "on", "get").mockReturnValue(true);
  field = new Field();
  said = [];
  gone = typing(field as unknown as HTMLInputElement, (f) => said.push(!!f)).destroy;
});
afterEach(() => {
  gone();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

it("says so at once, and that it's over only after the press that ended it", () => {
  field.focus();
  expect(said).toEqual([true]);
  field.blur();
  vi.advanceTimersByTime(AFTER_MS - 1);
  expect(said).toEqual([true]);
  vi.advanceTimersByTime(1);
  expect(said).toEqual([true, false]);
});
it("goes on when the field is back before that", () => {
  field.focus();
  field.blur();
  field.focus();
  vi.advanceTimersByTime(AFTER_MS * 2);
  expect(said).toEqual([true]);
});
it("is over when the keyboard is put away and the field keeps the focus", () => {
  field.focus();
  view.to(740); // the browser's own bar
  view.to(800);
  vi.advanceTimersByTime(AFTER_MS);
  expect(said).toEqual([true]);
  view.to(440);
  view.to(800);
  vi.advanceTimersByTime(AFTER_MS);
  expect(said).toEqual([true, false]);
});
it("is over when the field goes, and says nothing twice", () => {
  field.focus();
  gone();
  gone();
  expect(said).toEqual([true, false]);
});
it("is nothing with a mouse", () => {
  vi.spyOn(touch, "on", "get").mockReturnValue(false);
  field.focus();
  field.blur();
  vi.advanceTimersByTime(AFTER_MS);
  expect(said).toEqual([]);
});
