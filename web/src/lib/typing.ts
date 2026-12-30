// While something is typed on a touch screen, its keyboard takes half of the page: what can wait
// gives up its room till then (decision 460.1).

import { touch } from "./touch.svelte";

/** The press that takes the keyboard away is on something under the finger, which must not move
 * before the press is over. */
export const AFTER_MS = 300;
/** A keyboard is higher than this; a browser's own bars, which come and go too, aren't. */
const KEYBOARD_PX = 120;

/** On a field: `on` is told when it's typed in on a touch screen, with the field, and with null
 * once it isn't any more. */
export function typing(field: HTMLInputElement, on: (field: HTMLInputElement | null) => void) {
  let told = false;
  let wait: ReturnType<typeof setTimeout> | undefined;
  /** The lowest the page was while it's typed in. */
  let low = Infinity;
  const say = (is: boolean) => {
    if (is === told) return;
    told = is;
    on(is ? field : null);
  };
  const focus = () => {
    clearTimeout(wait);
    low = Infinity;
    if (touch.on) say(true);
  };
  const blur = () => {
    clearTimeout(wait);
    wait = setTimeout(() => say(false), AFTER_MS);
  };
  // The keyboard's own key for "done", where the browser doesn't leave the field by itself.
  const key = (e: KeyboardEvent) => {
    if (e.key === "Enter" && told) field.blur();
  };
  // Android can put its keyboard away and stay in the field.
  const view = typeof visualViewport === "undefined" ? null : visualViewport;
  const resize = () => {
    if (!told || !view) return;
    if (view.height > low + KEYBOARD_PX) field.blur();
    low = Math.min(low, view.height);
  };
  field.addEventListener("focus", focus);
  field.addEventListener("blur", blur);
  field.addEventListener("keydown", key);
  view?.addEventListener("resize", resize);
  return {
    destroy() {
      clearTimeout(wait);
      view?.removeEventListener("resize", resize);
      say(false);
    },
  };
}
