// A row of tabs or choices whose words are longer than English's (spec decision 343.1).
//
// The rows were drawn for English: its words, a theme's letter-spacing and a little air
// either side. German and French run about a third longer, so a row that just fit now
// scrolls, wraps or cuts its words. `snug` goes on such a row and pulls it together only
// as far as it has to: `data-snug="1"` (less air, closer letters), then "2" (none, and a
// size smaller), then "3" (it still doesn't fit: the row's own rule says what then, such
// as scrolling with a fade). The rules are beside each row's own (`.set-tabs` in
// settings.css, `.view-tabs` in app.css).
//
// English isn't touched: a page in English has no `data-snug` and nothing here watches it, so it
// looks exactly as it did. The one exception asks for it (`{ english: true }`): a row that is too
// long for a phone in English too. In another language the row is measured when its box
// or its words change, never per reading (docs/PERFORMANCE.md, rule 7).
import { lang } from "./lang/lang.svelte";
import { ENGLISH } from "./lang/languages";

const LEVELS = ["1", "2", "3"] as const;

/** Whether the row shows all of its words: on one line, none past its end, none cut. */
function fits(row: HTMLElement): boolean {
  if (row.scrollWidth > row.clientWidth + 1) return false;
  let top: number | null = null;
  for (const c of row.children) {
    if (!(c instanceof HTMLElement) || !c.offsetWidth) continue;
    if (c.scrollWidth > c.clientWidth + 1) return false;
    if (top === null) top = c.offsetTop;
    else if (Math.abs(c.offsetTop - top) > 2) return false;
  }
  return true;
}

/** Svelte action: `<div class="set-tabs" use:snug>`. */
export function snug(row: HTMLElement, too: { english?: boolean } = {}) {
  $effect(() => {
    if (lang.tag === ENGLISH && !too.english) return;
    let asked = 0;
    const settle = () => {
      asked = 0;
      if (!row.isConnected || !row.offsetWidth) return;
      // From as it was drawn: the first that fits, or the last.
      delete row.dataset.snug;
      for (const level of LEVELS) {
        if (fits(row)) break;
        row.dataset.snug = level;
      }
      // (A row that scrolls keeps the pick in sight.)
      if (row.dataset.snug === "3") row.querySelector<HTMLElement>(":scope > .on")?.scrollIntoView({ block: "nearest", inline: "nearest" });
    };
    // Once per frame however many things changed, and after the browser has laid them out.
    const ask = () => (asked ||= requestAnimationFrame(settle));
    const sizes = new ResizeObserver(ask);
    const watch = () => {
      sizes.disconnect();
      sizes.observe(row);
      for (const c of row.children) sizes.observe(c);
    };
    // Its words (the language, a tab that comes or goes) and its pick.
    const words = new MutationObserver((changes) => {
      if (changes.some((m) => m.type === "childList" && m.target === row)) watch();
      ask();
    });
    words.observe(row, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["class"] });
    watch();
    document.fonts?.addEventListener("loadingdone", ask);
    settle();
    return () => {
      sizes.disconnect();
      words.disconnect();
      document.fonts?.removeEventListener("loadingdone", ask);
      if (asked) cancelAnimationFrame(asked);
      delete row.dataset.snug;
    };
  });
}
