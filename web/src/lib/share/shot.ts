// A picture of a part of the page, for a shared file (decision 304.4): so a bot can show what's
// in one where it's posted. The page is drawn into an SVG with its own styles and fonts, and
// that onto a canvas; nothing is loaded that the page doesn't have. A browser that can't do it
// (Safari turns such a canvas away) gives null, and the file goes without.
import { MAX_PICTURE } from "./file";

export const PICTURE_W = 1200;
const LONGEST = 6000;
const FINEST = 0.88;

const dataUrl = (b: Blob): Promise<string> =>
  new Promise((yes, no) => {
    const r = new FileReader();
    r.onload = () => yes(String(r.result));
    r.onerror = () => no(r.error);
    r.readAsDataURL(b);
  });
const load = async (url: string) => dataUrl(await (await fetch(url)).blob());

/** Rules for the page's root (`html.fx`, `html .display`) made to mean the picture's, which is an
 * svg, and to weigh the same. */
export const rooted = (css: string) => css.replace(/(^|[\s,{}>+~(])html(?=[\s.:#[,{>+~)])/g, "$1svg:where(:root)");

/** The page's own styles, with the fonts it's using now inside them. */
async function styles(): Promise<string> {
  const plain = (s: string) => s.replace(/["']/g, "").toLowerCase();
  const key = (f: { family: string; weight: string; style: string; range: string }) => [plain(f.family), f.weight, f.style, f.range.replace(/\s/g, "").toLowerCase()].join("|");
  const used = new Set([...document.fonts].filter((f) => f.status === "loaded").map((f) => key({ family: f.family, weight: f.weight, style: f.style, range: f.unicodeRange })));
  const fonts: Promise<string>[] = [];
  const texts: Promise<string>[] = [];
  for (const sheet of document.styleSheets) {
    if (sheet.href && !sheet.href.startsWith(location.origin)) continue;
    texts.push(sheet.href ? fetch(sheet.href).then((r) => r.text()) : Promise.resolve(sheet.ownerNode?.textContent ?? ""));
    for (const rule of sheet.cssRules) {
      if (!(rule instanceof CSSFontFaceRule)) continue;
      const s = rule.style;
      const v = (name: string, usual: string) => s.getPropertyValue(name) || usual;
      const face = { family: v("font-family", ""), weight: v("font-weight", "normal"), style: v("font-style", "normal"), range: v("unicode-range", "U+0-10FFFF") };
      if (!used.has(key({ ...face, weight: face.weight })) && !used.has(key({ ...face, weight: face.weight === "normal" ? "400" : face.weight }))) continue;
      const src = /url\("?([^")]+)"?\)/.exec(s.getPropertyValue("src"))?.[1];
      if (src)
        fonts.push(
          load(new URL(src, sheet.href ?? location.href).href).then((d) => `@font-face{font-family:${face.family};font-weight:${face.weight};font-style:${face.style};unicode-range:${face.range};src:url(${d})}`),
        );
    }
  }
  const css = (await Promise.all(texts)).join("\n").replace(/@font-face\s*\{[^}]*\}/g, "");
  // Everything at rest: an image would show the first moment of whatever comes in.
  return `${(await Promise.all(fonts)).join("\n")}\n${rooted(css)}\n*,*::before,*::after{animation:none!important;transition:none!important}`;
}

/** What `el` gets from the page around it. */
const INHERITED = ["font-size", "font-weight", "font-style", "line-height", "letter-spacing", "word-spacing", "text-transform", "text-align", "white-space", "font-variant-numeric", "font-feature-settings", "direction"];

async function draw(el: HTMLElement, width: number): Promise<string | null> {
  const w = el.offsetWidth;
  const h = el.offsetHeight;
  if (!w || !h) return null;
  const copy = el.cloneNode(true) as HTMLElement;
  copy.style.transform = "none";
  // A canvas comes out empty in a copy: what's on it goes behind it.
  const theirs = copy.querySelectorAll("canvas");
  el.querySelectorAll("canvas").forEach((c, i) => {
    const s = getComputedStyle(c);
    const to = theirs[i].style;
    if (s.display === "inline") to.display = "inline-block";
    to.width = s.width;
    to.height = s.height;
    if (c.width && c.height) to.background = `url(${c.toDataURL()}) 0 0 / 100% 100% no-repeat`;
  });
  // Textures the page made are addresses only this page knows.
  await Promise.all(
    [copy, ...copy.querySelectorAll<HTMLElement>("[style*='blob:']")].map(async (n) => {
      let css = n.getAttribute("style") ?? "";
      for (const url of new Set(css.match(/blob:[^"')\s]+/g))) css = css.replaceAll(url, await load(url));
      n.setAttribute("style", css);
    }),
  );

  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  const root = document.documentElement;
  for (const a of root.attributes) if (a.name !== "xmlns" && a.name !== "lang") svg.setAttribute(a.name, a.value);
  svg.setAttribute("width", String(w));
  svg.setAttribute("height", String(h));
  svg.style.setProperty("zoom", "1"); // (the page is zoomed on a big screen)
  svg.style.fontSize = getComputedStyle(root).fontSize;
  const inside = document.createElementNS(NS, "foreignObject");
  inside.setAttribute("width", "100%");
  inside.setAttribute("height", "100%");
  const around = document.createElement("div");
  const from = getComputedStyle(el.parentElement ?? el);
  for (const p of INHERITED) around.style.setProperty(p, from.getPropertyValue(p));
  const css = document.createElement("style");
  css.textContent = await styles();
  around.append(css, copy);
  inside.append(around);
  svg.append(inside);

  const img = new Image();
  img.src = await dataUrl(new Blob([new XMLSerializer().serializeToString(svg)], { type: "image/svg+xml" }));
  await img.decode();
  const k = Math.min(1, width / Math.max(w, h));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(w * k);
  canvas.height = Math.round(h * k);
  const g = canvas.getContext("2d");
  if (!g) return null;
  g.imageSmoothingQuality = "high";
  // The fonts inside it can come a moment after it says it's ready: again until it's the same.
  let last = "";
  for (let i = 0, same = 0; i < 20 && !same; i++) {
    g.drawImage(img, 0, 0, canvas.width, canvas.height);
    const now = canvas.toDataURL("image/jpeg", FINEST);
    same = now === last ? 1 : 0;
    last = now;
    await new Promise((r) => setTimeout(r, 40));
  }
  for (const quality of [FINEST, 0.75, 0.55]) {
    const url = canvas.toDataURL("image/jpeg", quality);
    if (url.startsWith("data:image/jpeg;base64,") && url.length <= MAX_PICTURE) return url;
  }
  return null;
}

/** A JPEG of it as it is now, as a data: address. Null where there can't be one. */
export async function takePicture(el: HTMLElement, width = PICTURE_W): Promise<string | null> {
  try {
    return await Promise.race([draw(el, width), new Promise<null>((r) => setTimeout(() => r(null), LONGEST))]);
  } catch {
    return null;
  }
}
