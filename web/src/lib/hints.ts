// Tap to explain (spec decision 85): what a short chip means (NO PC, ARM, SRV, an op's check
// chips, a light's name) is in its title, which a mouse shows on hover and a finger never
// sees. On a touch screen a tap on anything with a title that isn't itself a control shows
// those words beside it; a tap anywhere else, Esc or scrolling closes them. A chip inside a
// row that opens something (the roster's) explains itself; the rest of the row still opens.
// app.css draws the box (.tap-hint) and underlines the chips that explain themselves.
import { touch } from "./touch.svelte";
import { zoomOf } from "./scale";

/** The status chips that explain themselves even inside a row or card that's a button (the
 *  roster's, Cards', Wingmates'). Keep in step with the underline in app.css. */
export const HINT_CHIPS = ".ck, .z, .rank, .wtag, .lead, .alarm, .zone, .mode";
/** Controls: their title names what they do, and a tap does it. */
const CONTROL =
  "button, a[href], input, select, textarea, label, summary, [role=button], [role=tab], [role=switch], [role=menuitem], [contenteditable]";

/** What a tap at `target` would explain, or null (a control, or nothing with a title). */
export function hintTarget(target: EventTarget | null): HTMLElement | null {
  if (!(target instanceof Element)) return null;
  const el = target.closest<HTMLElement>("[title]");
  if (!el || !el.title.trim() || el.matches(CONTROL)) return null;
  // The tap was on a control inside it: the control's.
  const control = target.closest(CONTROL);
  if (control && el.contains(control)) return null;
  // Inside a control: only a chip speaks for itself.
  if (el.parentElement?.closest(CONTROL) && !el.matches(HINT_CHIPS)) return null;
  return el;
}

let box: HTMLDivElement | null = null;
let from: HTMLElement | null = null;
const popovers = typeof HTMLElement !== "undefined" && "showPopover" in HTMLElement.prototype;

function close() {
  box?.remove();
  box = null;
  from = null;
}

function show(el: HTMLElement) {
  close();
  from = el;
  box = document.createElement("div");
  box.className = "tap-hint";
  box.setAttribute("role", "status");
  box.textContent = el.title;
  // In the page's top layer, so a dialog doesn't cover it.
  if (popovers) box.popover = "manual";
  document.body.append(box);
  if (popovers) box.showPopover();
  // Under it (above if there's no room), kept on the screen; in the page's own pixels.
  const z = zoomOf(el);
  const r = el.getBoundingClientRect();
  const b = box.getBoundingClientRect();
  const left = Math.min(Math.max(8, r.left), innerWidth - b.width - 8);
  const below = r.bottom + 6 + b.height <= innerHeight - 8;
  const top = below ? r.bottom + 6 : Math.max(8, r.top - 6 - b.height);
  box.style.left = `${left / z}px`;
  box.style.top = `${top / z}px`;
}

let installed = false;

/** Listens for taps on the whole page; once, from each page's entry. */
export function installHints() {
  if (installed || typeof document === "undefined") return;
  installed = true;
  document.addEventListener(
    "click",
    (e) => {
      if (!touch.on) return;
      const el = hintTarget(e.target);
      if (!el) return;
      // A chip in a row that opens something: this tap is for the chip.
      if (el.parentElement?.closest(CONTROL)) {
        e.preventDefault();
        e.stopPropagation();
      }
      if (el === from) close();
      else show(el);
    },
    true,
  );
  document.addEventListener(
    "pointerdown",
    (e) => {
      const t = e.target as Node;
      if (box && !box.contains(t) && !from?.contains(t)) close();
    },
    true,
  );
  document.addEventListener("keydown", (e) => e.key === "Escape" && close());
  addEventListener("scroll", () => box && close(), true);
  addEventListener("resize", () => box && close());
}
