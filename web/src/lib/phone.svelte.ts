// The phone layout (spec decision 67): one page, laid out for a phone when the screen is
// small: 760 px wide or less, or a phone on its side (500 px tall or less). Chosen by the
// screen's size, not the device; a tablet gets the desktop layouts, and the Windows app's
// own window keeps the layout chosen there. `?phone=1` / `?phone=0` previews either way.
//
// While it's on, <html> has the class "phone" (and "sideways" on its side), for the few
// rules that are only for phones (app.css, settings.css).
import { appWindow } from "./appwin.svelte";

export const PHONE_QUERY = "(max-width: 760px), (max-height: 500px) and (orientation: landscape)";
const SIDEWAYS_QUERY = "(max-height: 500px) and (orientation: landscape)";

function forced(): boolean | null {
  if (typeof location === "undefined") return null;
  const v = new URLSearchParams(location.search).get("phone");
  return v === null ? null : v !== "0";
}

class Phone {
  #small = $state(false);
  #side = $state(false);
  #forced = forced();

  constructor() {
    if (typeof matchMedia !== "function") return;
    const small = matchMedia(PHONE_QUERY);
    const side = matchMedia(SIDEWAYS_QUERY);
    const read = () => {
      this.#small = small.matches;
      this.#side = side.matches;
    };
    small.addEventListener("change", read);
    side.addEventListener("change", read);
    read();
    // <html>'s classes follow (the app's window is only known once pywebview is ready).
    $effect.root(() => {
      $effect(() => {
        const root = document.documentElement;
        root.classList.toggle("phone", this.on);
        root.classList.toggle("sideways", this.sideways);
      });
    });
  }

  /** The phone layout is on. */
  get on(): boolean {
    if (this.#forced !== null) return this.#forced;
    return this.#small && !appWindow.inApp;
  }

  /** A phone on its side: the sections go down the left edge instead of along the bottom. */
  get sideways(): boolean {
    return this.on && this.#side;
  }
}

export const phone = new Phone();

/** The sheet of places in the section you're in is open (PhonePick.svelte): from its button, or
 * from the section tapped again in the bar. Only one section shows at a time, so one will do. */
export const pickSheet = $state({ open: false });
