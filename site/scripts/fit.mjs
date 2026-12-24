// Fit in a language (spec decision 343.1): what the phone and big-screen checks share to run
// in a language other than English, and the check for text that's cut off.
//
//   LANG_TAG=de npm run phone      the same pages in German (PowerShell: $env:LANG_TAG="de")
//   LANG_TAG=en-XA npm run screens the made-up language: accents, a third longer, in brackets
//
// Without LANG_TAG (or with "en") the checks run in English, exactly as before.
//
// In a language each page is loaded twice, in English and in the language, and the two are
// compared: text that's cut off, spills out of its box or needs sideways scrolling in the
// language and not in English is a failure. English is the measure because some of its own
// text is cut on purpose (a long ship's name ends in "…"), which no language should fail for.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const WEB = path.resolve(SITE, "..", "web", "src");
const FILES = path.join(WEB, "lang");
const ENGLISH = "en";
export const MADE_UP = "en-XA";

const read = (tag) => JSON.parse(fs.readFileSync(path.join(FILES, `${tag}.json`), "utf8"));
const supplied = () => fs.readdirSync(FILES).filter((f) => f.endsWith(".json") && f !== "notes.json").map((f) => f.slice(0, -5));

/** The language asked for, or null for English. */
export const LANG = (() => {
  const asked = (process.env.LANG_TAG ?? "").trim();
  if (!asked || asked === ENGLISH) return null;
  if (asked !== MADE_UP && !supplied().includes(asked)) {
    console.error(`LANG_TAG=${asked}: no such language. There are: ${[...supplied(), MADE_UP].join(", ")}`);
    process.exit(2);
  }
  return asked;
})();

/** An address, asking for a language (`?lang=`), before any `#`. */
export function inLang(url, tag = LANG) {
  if (!tag) return url;
  const [before, ...hash] = url.split("#");
  return `${before}${before.includes("?") ? "&" : "?"}lang=${tag}${hash.length ? `#${hash.join("#")}` : ""}`;
}

// -- A language's own word for something, so a check finds a button in any language.

const english = read(ENGLISH);
// (The made-up language's letters are the page's own list: web/src/lib/lang/pseudo.ts.)
const ACCENTS = JSON.parse(fs.readFileSync(path.join(WEB, "lib", "lang", "accents.json"), "utf8"));
const accent = (text) => text.replace(/[A-Za-z]/g, (c) => ACCENTS[c] ?? c);
// (Which language fills another's gaps: `base` in web/src/lib/lang/languages.ts.)
const BASES = Object.fromEntries(
  [...fs.readFileSync(path.join(WEB, "lib", "lang", "languages.ts"), "utf8").matchAll(/\{ tag: "([^"]+)"[^}]*?base: "([^"]+)"/g)].map((m) => [m[1], m[2]]),
);
const tables = new Map();
function message(key, tag) {
  if (!(key in english)) throw new Error(`No such key in en.json: ${key}`);
  for (let l = tag; l && l !== ENGLISH && l !== MADE_UP; l = BASES[l]) {
    if (!tables.has(l)) tables.set(l, read(l));
    const text = tables.get(l)[key];
    if (typeof text === "string") return text;
  }
  return english[key];
}
const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** What the page calls `key` in the language, as a pattern for Playwright's `name` or
 *  `hasText`: the whole name ("whole"), how it starts ("start") or anywhere in it ("part",
 *  as Playwright reads a plain string). A `{value}` matches anything. For plain messages
 *  only (no plural or select). */
export function word(key, { how = "whole", tag = LANG } = {}) {
  const text = message(key, tag);
  if (/\{[^}]*,/.test(text) || /<\/?[a-z]/.test(text)) throw new Error(`${key} chooses between wordings: find it another way`);
  const body = text
    .split(/\{[A-Za-z_][A-Za-z0-9_]*\}/)
    .map((piece) => escape(tag === MADE_UP ? accent(piece) : piece))
    .join(".+");
  // (The made-up language: in brackets and padded, unless the word has a set room.)
  const whole = tag === MADE_UP ? `\\[?${body}·*\\]?` : body;
  return new RegExp(how === "part" ? whole : how === "start" ? `^\\s*${whole}` : `^\\s*${whole}\\s*$`);
}

// -- Text that doesn't fit. Run in the page.
//
// Two things are let be, because they're so in English too whenever there's more to say than
// room, and the page says which they are (docs/UI.md, "Fitting them"):
//   data-fit="cut"     a name, a place or a list of them that ends in "…" past its room, and
//                      a tape of numbers that moves behind a window
//   data-fit="scroll"  a row that scrolls sideways when it holds more than fits

/** Every piece of text under `rootSel` that's cut off by a box that hides what overflows it,
 *  that spills out of its own box, or sits in a box that now scrolls sideways. */
export function textFit(rootSel) {
  const root = document.querySelector(rootSel) ?? document.body;
  const TOL = 1.5;
  const sel = (el) => el.tagName.toLowerCase() + [...el.classList].filter((c) => !c.startsWith("svelte-") && !c.startsWith("s-")).slice(0, 3).map((c) => "." + c).join("");
  const where = (el) => {
    const p = [];
    for (let e = el; e && e !== document.body && p.length < 5; e = e.parentElement) p.unshift(sel(e));
    return p.join(" > ");
  };
  const styles = new Map();
  const style = (el) => {
    let s = styles.get(el);
    if (!s) styles.set(el, (s = getComputedStyle(el)));
    return s;
  };
  const shown = (el) => {
    if (!el.checkVisibility({ visibilityProperty: true, opacityProperty: true })) return false;
    const r = el.getBoundingClientRect();
    return r.width >= 2 && r.height >= 2;
  };
  const clips = (v) => v === "hidden" || v === "clip";
  const scrolls = (v) => v === "auto" || v === "scroll";
  const holdsFixed = (s) => s.transform !== "none" || s.filter !== "none" || s.perspective !== "none" || s.contain.includes("paint") || s.contain.includes("layout") || s.willChange.includes("transform");
  const out = { cut: [], spill: [], scroll: [] };
  const seen = new Set();
  const add = (kind, el, how, text) => {
    const at = where(el);
    const k = `${kind}|${at}|${text}`;
    if (seen.has(k)) return;
    seen.add(k);
    out[kind].push({ at, how, text: text.replace(/\s+/g, " ").trim().slice(0, 60) });
  };

  /** How far `r` reaches past what an ancestor of `el` lets be seen, or null. */
  function cutBy(el, r) {
    let left = r.left;
    let right = r.right;
    let top = r.top;
    let bottom = r.bottom;
    let x = true; // still to be checked sideways
    let y = true;
    // An absolutely placed box is clipped by its containing block's ancestors, not by what's
    // between; a fixed one by nothing but the window, unless something holds it.
    let free = null;
    const tolY = Math.max(2, (r.bottom - r.top) * 0.18);
    for (let a = el; a && a !== document.documentElement; a = a.parentElement) {
      const s = style(a);
      const applies = free === "absolute" ? s.position !== "static" : free === "fixed" ? holdsFixed(s) : true;
      if (applies) {
        free = null;
        const paint = s.contain.includes("paint");
        const b = a.getBoundingClientRect();
        // (A piece of a line, or a box that isn't one, hides nothing.)
        const box = s.display !== "inline" && s.display !== "contents";
        if (box && x) {
          if (clips(s.overflowX) || paint) {
            if (right > b.right + TOL) return { by: a, how: `${Math.round(right - b.right)} px past its right edge` };
            if (left < b.left - TOL) return { by: a, how: `${Math.round(b.left - left)} px past its left edge` };
          } else if (scrolls(s.overflowX) && a.scrollWidth > a.clientWidth + 1) {
            if (right <= b.left || left >= b.right) x = false; // scrolled out of sight: it can be reached
            left = Math.max(left, b.left);
            right = Math.min(right, b.right);
          }
        }
        if (box && y) {
          if (clips(s.overflowY) || paint) {
            if (bottom > b.bottom + tolY) return { by: a, how: `${Math.round(bottom - b.bottom)} px past its bottom edge` };
            if (top < b.top - tolY) return { by: a, how: `${Math.round(b.top - top)} px past its top edge` };
          } else if (scrolls(s.overflowY) && a.scrollHeight > a.clientHeight + 1) {
            if (bottom <= b.top || top >= b.bottom) y = false;
            top = Math.max(top, b.top);
            bottom = Math.min(bottom, b.bottom);
          }
        }
      }
      if (s.position === "fixed") free = "fixed";
      else if (s.position === "absolute" && free !== "fixed") free = "absolute";
    }
    return null;
  }

  /** How far text reaches out of a box it's in and that doesn't hide it, or null: out of the
   *  box it's set in, or (a word too long for its button) with that box out of the one around. */
  function spillFrom(block, rects) {
    let free = null;
    let depth = 0;
    for (let a = block; a && a !== document.body && a !== document.documentElement && depth < 4; a = a.parentElement) {
      const s = style(a);
      const applies = free === "absolute" ? s.position !== "static" : free === "fixed" ? false : true;
      if (applies && s.display !== "inline" && s.display !== "contents") {
        free = null;
        depth++;
        if (s.overflowX !== "visible" || s.overflowY !== "visible") return null; // (that's `cutBy`'s)
        const b = a.getBoundingClientRect();
        for (const r of rects) {
          const over = Math.max(r.right - b.right, b.left - r.left);
          if (over > TOL) return `${Math.round(over)} px out of ${sel(a)} sideways`;
          const under = r.bottom - b.bottom;
          if (under > Math.max(2, r.height * 0.18) && r.top >= b.top - 1) return `${Math.round(under)} px out of the bottom of ${sel(a)}`;
        }
      }
      if (s.position === "fixed") return null;
      if (s.position === "absolute") free = "absolute";
    }
    return null;
  }

  const range = document.createRange();
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const blocks = new Set();
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    const raw = n.nodeValue;
    const text = raw.trim();
    const p = n.parentElement;
    if (!text || !p || p.closest("script, style, option, [inert]") || !shown(p)) continue;
    const start = raw.indexOf(text[0]);
    range.setStart(n, start);
    range.setEnd(n, start + text.length);
    const rects = [...range.getClientRects()].filter((r) => r.width > 0.5 && r.height > 0.5);
    if (!rects.length) continue;
    // The box the text is set in: its nearest ancestor that isn't part of a line.
    let block = p;
    while (block.parentElement && style(block).display === "inline") block = block.parentElement;
    blocks.add(block);
    let found = false;
    // (What's marked as cut on purpose may end in "…": see `data-fit` above.)
    for (const r of p.closest('[data-fit~="cut"]') ? [] : rects) {
      const c = cutBy(p, r);
      if (c) {
        add("cut", p, `cut off by ${sel(c.by)}, ${c.how}`, text);
        found = true;
        break;
      }
    }
    if (found) continue;
    // Not cut, but out of its box: over whatever is beside or under it.
    const spilt = p.closest('[data-fit~="cut"]') ? null : spillFrom(block, rects);
    if (spilt) add("spill", p, spilt, text);
  }
  // A message in the made-up language with no closing bracket was cut in code.
  for (const block of blocks) {
    const text = block.textContent ?? "";
    const open = (text.match(/\[/g) ?? []).length;
    const close = (text.match(/\]/g) ?? []).length;
    if (open > close && /[áçðéíñöþüý]/i.test(text)) add("cut", block, "no closing bracket: the text was cut before it was drawn", text);
  }
  // A field's hint, and what a pick list shows, are drawn by the browser: measured.
  const ruler = document.createElement("canvas").getContext("2d");
  const width = (el, text) => {
    const s = style(el);
    ruler.font = `${s.fontStyle} ${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
    const spacing = parseFloat(s.letterSpacing) || 0;
    const shownText = s.textTransform === "uppercase" ? text.toUpperCase() : text;
    return ruler.measureText(shownText).width + spacing * shownText.length;
  };
  const zoom = Number(document.documentElement.style.zoom) || 1;
  for (const el of root.querySelectorAll("input[placeholder], textarea[placeholder], select")) {
    if (!shown(el) || el.closest('[inert], [data-fit~="cut"]')) continue;
    const s = style(el);
    const text = el.tagName === "SELECT" ? (el.selectedOptions[0]?.textContent ?? "").trim() : el.value ? "" : el.getAttribute("placeholder");
    if (!text) continue;
    const room = el.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight);
    const need = width(el, text);
    if (need > room + TOL) add("cut", el, `${Math.round((need - room) * zoom)} px too long for ${sel(el)}`, text);
  }
  // A box that scrolls sideways: its end is out of sight until somebody drags it.
  for (const el of root.querySelectorAll("*")) {
    const s = style(el);
    if (!scrolls(s.overflowX) || el.scrollWidth <= el.clientWidth + 1 || !shown(el) || el.matches('[data-fit~="scroll"]')) continue;
    add("scroll", el, `${el.scrollWidth - el.clientWidth} px more than fits`, (el.getAttribute("aria-label") || el.textContent || "").trim());
  }
  return out;
}

const WORDS = { cut: "cut off", spill: "out of its box", scroll: "scrolls sideways" };

/** What doesn't fit in the language and does in English, as lines to print. A piece of
 *  English text that's cut in the same place excuses the language's there. */
export function unfit(inLanguage, inEnglish) {
  const lines = [];
  for (const kind of Object.keys(WORDS)) {
    const excused = new Set(inEnglish[kind].map((e) => e.at));
    for (const e of inLanguage[kind]) {
      const always = e.how.startsWith("no closing bracket");
      if (!always && excused.has(e.at)) continue;
      lines.push(`${WORDS[kind]}: ${e.at} "${e.text}" (${e.how})`);
    }
  }
  return lines;
}
