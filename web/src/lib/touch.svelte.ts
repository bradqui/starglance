// Touch screens (spec decision 85): controls are a finger's size there and a few work
// differently (Cards' Arrange in place of dragging, an explanation on a tap in place of a
// tooltip); a mouse keeps the compact controls. A phone or tablet says its main pointer is a
// finger. A PC with a mouse says it's the mouse, whatever touch screen is plugged into it
// (issue #322), so there the first touch says so, and this browser remembers (decision
// 364.4). Settings → Display → Buttons for picks one or the other for good.
//
// CSS says it with @media (pointer: coarse), which lib/touch-css.ts answers when it isn't
// the browser's own answer; this is for what markup or code must know.
import { answerCoarse } from "./touch-css";

export const TOUCH_QUERY = "(pointer: coarse)";
const KEY = "ft.touched";

export type ButtonsFor = "auto" | "touch" | "mouse";
export const BUTTONS_FOR: readonly ButtonsFor[] = ["auto", "touch", "mouse"];

/** Finger-sized controls or not: as picked, else a finger is the main pointer, or a screen
 * that can be touched has been. */
export function fingers(pick: ButtonsFor, main: boolean, touched: boolean): boolean {
  return pick === "auto" ? main || touched : pick === "touch";
}

class Touch {
  #main = $state(false);
  #touched = $state(false);
  #pick = $state<ButtonsFor>("auto");
  #on = $derived(fingers(this.#pick, this.#main, this.#touched));

  constructor() {
    if (typeof matchMedia !== "function") return;
    const q = matchMedia(TOUCH_QUERY);
    const read = () => {
      this.#main = q.matches;
      this.#answer();
    };
    q.addEventListener("change", read);
    try {
      this.#touched = localStorage.getItem(KEY) === "1" && matchMedia("(any-pointer: coarse)").matches;
    } catch {
      /* storage unavailable: the next touch says it again */
    }
    read();
    // After the tap is over, so nothing grows from under the finger that's pressing it.
    const onUp = (e: PointerEvent) => {
      if (e.pointerType !== "touch" || this.#touched || this.#main) return;
      setTimeout(() => {
        this.#touched = true;
        this.#answer();
        try {
          localStorage.setItem(KEY, "1");
        } catch {
          /* it holds until the page goes */
        }
      }, 400);
    };
    addEventListener("pointerup", onUp, true);
  }

  #answer() {
    answerCoarse(this.#main, fingers(this.#pick, this.#main, this.#touched));
  }

  /** Controls are for a finger. */
  get on(): boolean {
    return this.#on;
  }

  /** Settings → Display → Buttons for. */
  pick(v: ButtonsFor): void {
    this.#pick = v;
    this.#answer();
  }
}

export const touch = new Touch();
