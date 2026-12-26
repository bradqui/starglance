// With the game kept in front (Settings → Agent → Window, decision 364.1), Starglance's
// window doesn't take the keyboard when it's clicked or touched, so it can't be typed into.
// A tap on a text box asks the app for the keyboard, and leaving the box gives it back.
import { appWindow } from "./appwin.svelte";

const TYPED = new Set(["text", "search", "number", "email", "url", "password", "tel", "date", "time", "datetime-local"]);

/** What a tap here would type into (its label counts), or null. */
export function typedInto(target: EventTarget | null): Element | null {
  if (!(target instanceof Element)) return null;
  const label = target.closest("label");
  const el = target.closest("input, textarea, [contenteditable]") ?? label?.control ?? null;
  if (!el) return null;
  if (el instanceof HTMLInputElement) return TYPED.has(el.type) && !el.readOnly && !el.disabled ? el : null;
  if (el instanceof HTMLTextAreaElement) return !el.readOnly && !el.disabled ? el : null;
  return el instanceof HTMLElement && el.isContentEditable ? el : null;
}

let typing = false;

function done() {
  if (!typing) return;
  typing = false;
  appWindow.typing(false);
}

/** Listen for text boxes being tapped and left. In a browser there's nothing to do. */
export function followTyping(): () => void {
  const onUp = (e: PointerEvent) => {
    if (!appWindow.state?.keep_front) return;
    const into = typedInto(e.target);
    if (!into) return;
    typing = true;
    appWindow.typing(true);
  };
  // Left: for another box, or for good. The click that left it happens first.
  const onOut = () => {
    if (typing) setTimeout(() => !typedInto(document.activeElement) && done(), 250);
  };
  // To another window. Getting the keyboard can lose the page its focus for an instant, so
  // ask again once it has settled.
  const onBlur = () => {
    if (typing) setTimeout(() => !document.hasFocus() && done(), 250);
  };
  addEventListener("pointerup", onUp, true);
  addEventListener("focusout", onOut, true);
  addEventListener("blur", onBlur);
  return () => {
    removeEventListener("pointerup", onUp, true);
    removeEventListener("focusout", onOut, true);
    removeEventListener("blur", onBlur);
  };
}
