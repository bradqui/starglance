// The page's finger-sized controls are CSS under @media (pointer: coarse), which asks the
// browser what the PC's main pointer is. When the answer should be another (lib/touch), the
// rules themselves are told: each one's query is rewritten, and put back when it's the
// browser's again. Everything keeps its place and its weight in the cascade, which a class
// on the page wouldn't give it. Style sheets that come later (a part of the page loaded when
// it's first shown) are told as they arrive.
const COARSE = /\(\s*pointer\s*:\s*coarse\s*\)/g;

interface Rules {
  cssRules?: ArrayLike<Rules>;
  media?: { mediaText: string };
}

/** Each rule that asks, with its own words. */
const asked = new Map<Rules, string>();
const seen = new WeakSet<object>();

/** Every rule under these that asks for a coarse pointer, however deep. */
export function coarseRules(rules: ArrayLike<Rules>, out: Rules[] = []): Rules[] {
  for (const r of Array.from(rules)) {
    if (r.media && r.media.mediaText.search(COARSE) >= 0) out.push(r);
    if (r.cssRules?.length) coarseRules(r.cssRules, out);
  }
  return out;
}

/** A query with its question about the pointer answered. */
export function answered(query: string, yes: boolean): string {
  return query.replace(COARSE, yes ? "(min-width: 0px)" : "(max-width: 0px)");
}

let answer: boolean | null = null;

function tell(r: Rules, own: string) {
  const want = answer === null ? own : answered(own, answer);
  if (r.media && r.media.mediaText !== want) r.media.mediaText = want;
}

function look() {
  for (const sheet of Array.from(document.styleSheets)) {
    if (seen.has(sheet)) continue;
    let rules: CSSRuleList;
    try {
      rules = sheet.cssRules;
    } catch {
      continue; // still loading, or another site's: not ours to read
    }
    seen.add(sheet);
    for (const r of coarseRules(rules as unknown as ArrayLike<Rules>)) {
      asked.set(r, r.media!.mediaText);
      tell(r, asked.get(r)!);
    }
  }
}

let watching = false;
function watch() {
  if (watching) return;
  watching = true;
  new MutationObserver((changes) => {
    let any = false;
    for (const c of changes)
      for (const n of Array.from(c.addedNodes)) {
        if (n instanceof HTMLLinkElement) n.addEventListener("load", look, { once: true });
        else if (n instanceof HTMLStyleElement) any = true;
      }
    if (any) look();
  }).observe(document.head, { childList: true });
  addEventListener("load", look, { once: true });
}

/** The browser says `own`; the page goes by `on`. Nothing is touched while they agree and
 * always have. */
export function answerCoarse(own: boolean, on: boolean): void {
  const want = own === on ? null : on;
  if (want === answer || typeof document === "undefined") return;
  answer = want;
  watch();
  look();
  for (const [r, words] of asked) tell(r, words);
}
