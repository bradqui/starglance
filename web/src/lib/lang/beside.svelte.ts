// Where the editor for a language of your own sits (decision 346.1): at the window's right
// edge with the page beside it, when the window is wide enough for both, and over the whole
// window otherwise (a narrow window, a tablet held upright, a phone).
import { windowSize } from "../fill.svelte";
import { phone } from "../phone.svelte";

/** How wide the editor is beside the page, in the page's own pixels. */
export const WORDS_WIDE = 440;
/** The narrowest window it shares with the page. */
const SHARES = 1200;

/** Is there room for the editor beside the page? */
export const wordsBeside = (): boolean => !phone.on && windowSize().w >= SHARES;
