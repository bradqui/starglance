// Touch screens (spec decision 85): the device's main pointer is a finger, a phone's or a
// tablet's. Controls are a finger's size there and a few work differently (Cards' Arrange
// in place of dragging, an explanation on a tap in place of a tooltip); a mouse keeps the
// compact controls. A laptop with a touch screen and a trackpad is a mouse here.
//
// CSS says the same with @media (pointer: coarse); this is for what markup or code must
// know.
export const TOUCH_QUERY = "(pointer: coarse)";

class Touch {
  #on = $state(false);

  constructor() {
    if (typeof matchMedia !== "function") return;
    const q = matchMedia(TOUCH_QUERY);
    const read = () => (this.#on = q.matches);
    q.addEventListener("change", read);
    read();
  }

  /** The main pointer is a finger. */
  get on(): boolean {
    return this.#on;
  }
}

export const touch = new Touch();
