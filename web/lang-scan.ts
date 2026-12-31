// Finds words written straight into the page's code (decision 326.3): text a player would
// read that isn't a key in web/src/lang/en.json. Used by lang-rules.test.ts.
//
// It reads each file the way the compiler does (Svelte's own parser), so it sees text between
// tags, the attributes that are words (a title, a label, a hint), and strings in code. A
// string in code is only a guess: it looks like words when it reads like a phrase or is a
// single capitalized word, and it isn't one where the code plainly compares, looks up or logs.
import { parse } from "svelte/compiler";

export interface Found {
  /** Where: "text", an attribute's name, or "code". */
  where: string;
  text: string;
}

/** Attributes that are always words. */
const WORD_ATTRS = new Set(["title", "aria-label", "aria-description", "aria-roledescription", "aria-valuetext", "placeholder", "alt", "label", "hint", "note", "subtitle", "footer", "sub", "confirm", "empty", "heading", "caption"]);
/** Names that stay as they are in every language. */
const NAMES = ["Starglance", "Star Citizen", "FleetYards.net", "FleetYards", "UEX", "Discord", "GitHub", "Ko-fi", "Esc"];
/** Single capitalized words that code uses for itself: keys on a keyboard, and the like. */
const CODE_WORDS = new Set(
  "Escape Enter Tab Backspace Delete Home End Shift Control Alt Meta Space ArrowUp ArrowDown ArrowLeft ArrowRight PageUp PageDown Accept Authorization Origin Range Bearer Lax Strict None Infinity Segoe Arial Helvetica Consolas Menlo".split(" "),
);
/** Calls whose strings aren't shown as they are. */
const QUIET_CALLS = /^(t|maybe|parts|console\.\w+|import|require|new URL|[\w.]*\.(querySelector|querySelectorAll|closest|matches|addEventListener|removeEventListener|getAttribute|setAttribute|hasAttribute|removeAttribute|getItem|setItem|removeItem|setProperty|getPropertyValue|removeProperty|getContext|setContext|hasContext|createElement|createElementNS|append|set|get|has|delete|startsWith|endsWith|includes|indexOf|split|replace|replaceAll|match|test|exec|padStart|padEnd|localeCompare|observe|postMessage|animate|toggle|add|remove|contains|supports|mark|measure))$/;

const letters = (s: string) => /\p{L}{2,}/u.test(s);
function bare(text: string): string {
  let s = text;
  for (const n of NAMES) s = s.replaceAll(n, "");
  return s;
}

/** Text between tags, or an attribute that is words: any word at all. */
function words(text: string): boolean {
  return letters(bare(text));
}

/** A string in code that reads as words for a person. */
export function wordy(text: string): boolean {
  const s = bare(text).trim();
  if (!letters(s)) return false;
  if (/^[a-z0-9_.]+$/.test(s) || /^(https?:|\/|\.\/|#|--|data:|blob:|[MmLlHhVvCcSsQqTtAaZz]\s*-?[\d.])/.test(s)) return false; // a key, an address, a path's drawing
  if (/[{};=]|\w\(|\)\s*$|^\.|^@|::|=>|^\w+:\s*\w+;?$/.test(s) && !/[.!?…]$/.test(s)) return false; // styles and code
  if (/^[A-Z][a-z]{2,}$/.test(s)) return !CODE_WORDS.has(s);
  // Words are what spaces part: "set-btn danger" is two names, not a phrase.
  const tokens = s.split(/\s+/).filter((w) => /\p{L}{2,}/u.test(w));
  if (tokens.length < 2) return false;
  if (/^\P{L}*\p{Lu}\p{Ll}/u.test(s)) return true; // "Log only", "Click to see the fleet."
  return tokens.filter((w) => /^\p{L}+[,.:!?…]?$/u.test(w)).length >= 3; // "sending as Rook"
}

type Node = { type?: string; [k: string]: unknown };
const SKIP_KEYS = new Set(["loc", "start", "end", "leadingComments", "trailingComments", "range", "parent"]);

function calleeName(n: Node): string {
  if (n.type === "Identifier") return String(n.name);
  if (n.type === "MemberExpression" && !n.computed) return `${calleeName(n.object as Node)}.${calleeName(n.property as Node)}`;
  if (n.type === "ThisExpression") return "this";
  if (n.type === "ChainExpression") return calleeName(n.expression as Node);
  return "?";
}

/** Strings in code (a script, or an expression in the markup) that read as words. */
function code(root: unknown, out: Found[]): void {
  const walk = (n: unknown, parent: Node | null, key: string) => {
    if (!n || typeof n !== "object") return;
    if (Array.isArray(n)) {
      for (const c of n) walk(c, parent, key);
      return;
    }
    const node = n as Node;
    const type = node.type;
    if (typeof type === "string") {
      if (type.startsWith("TS") && type !== "TSAsExpression" && type !== "TSNonNullExpression" && type !== "TSSatisfiesExpression") return; // a type
      if (type === "ImportDeclaration" || type === "ImportExpression" || type === "ExportAllDeclaration") return;
      if (type === "ExportNamedDeclaration" && node.source) return;
      if (type === "BinaryExpression" && ["==", "===", "!=", "!==", "in", "instanceof"].includes(String(node.operator))) {
        // A comparison's own strings are codes, but what's on either side may be more code.
        for (const side of [node.left, node.right]) if ((side as Node)?.type !== "Literal" && (side as Node)?.type !== "TemplateLiteral") walk(side, node, "side");
        return;
      }
      if (type === "SwitchCase") {
        walk(node.consequent, node, "consequent");
        return;
      }
      if ((type === "CallExpression" || type === "NewExpression") && QUIET_CALLS.test((type === "NewExpression" ? "new " : "") + calleeName(node.callee as Node))) {
        walk(node.callee, node, "callee");
        for (const a of (node.arguments as Node[]) ?? []) if (a.type !== "Literal" && a.type !== "TemplateLiteral") walk(a, node, "arguments");
        return;
      }
      if (type === "Literal" && typeof node.value === "string") {
        const lookup = (parent?.type === "MemberExpression" && key === "property") || (parent?.type === "Property" && key === "key");
        if (!lookup && wordy(node.value)) out.push({ where: "code", text: node.value });
        return;
      }
      if (type === "TemplateLiteral") {
        const whole = ((node.quasis as Node[]) ?? []).map((q) => String((q.value as { cooked?: string })?.cooked ?? "")).join("…");
        if (wordy(whole.replaceAll("…", " x "))) out.push({ where: "code", text: whole });
        walk(node.expressions, node, "expressions");
        return;
      }
    }
    for (const [k, v] of Object.entries(node)) if (!SKIP_KEYS.has(k) && v && typeof v === "object") walk(v, node, k);
  };
  walk(root, null, "");
}

/** The markup: text, word attributes, and the code inside `{…}`. */
function markup(fragment: unknown, out: Found[]): void {
  const walk = (n: unknown) => {
    if (!n || typeof n !== "object") return;
    if (Array.isArray(n)) {
      for (const c of n) walk(c);
      return;
    }
    const node = n as Node;
    switch (node.type) {
      case "Text":
        if (words(String(node.data))) out.push({ where: "text", text: String(node.data).replace(/\s+/g, " ").trim() });
        return;
      case "Comment":
      case "StyleDirective": // a style's value
      case "ClassDirective":
        if (node.type !== "Comment" && node.value && typeof node.value === "object") for (const p of [node.value].flat() as Node[]) if (p.type === "ExpressionTag") code(p.expression, out);
        if (node.type === "ClassDirective") code(node.expression, out);
        return;
      case "Attribute": {
        const name = String(node.name);
        const value = node.value;
        const parts = Array.isArray(value) ? (value as Node[]) : value && typeof value === "object" ? [value as Node] : [];
        for (const p of parts) {
          if (p.type === "Text") {
            const text = String(p.data);
            if (WORD_ATTRS.has(name) ? words(text) : wordy(text) && !["class", "style", "d", "points", "transform", "viewBox", "href", "src", "id", "for", "rel", "autocomplete", "content"].includes(name))
              out.push({ where: name, text: text.replace(/\s+/g, " ").trim() });
          } else code(p.expression, out);
        }
        return;
      }
      case "ExpressionTag":
      case "HtmlTag":
      case "RenderTag":
      case "ConstTag":
      case "AttachTag":
        code(node.expression ?? node.declaration, out);
        return;
    }
    for (const [k, v] of Object.entries(node)) {
      if (SKIP_KEYS.has(k) || !v || typeof v !== "object") continue;
      if (["expression", "test", "key", "context", "value", "error", "index"].includes(k) && !(Array.isArray(v) || (v as Node).type === "Fragment")) code(v, out);
      else walk(v);
    }
  };
  walk(fragment);
}

/** Every piece of plain words in a file's source. */
export function plainWords(file: string, source: string): Found[] {
  const out: Found[] = [];
  // (A .ts file is read as a component's script: the same parser, and the same tree.)
  const svelte = file.endsWith(".svelte");
  const root = parse(svelte ? source : `<script lang="ts">${source}\n</script>`, { modern: true, filename: svelte ? file : `${file}.svelte` }) as unknown as {
    fragment: unknown;
    instance?: { content: unknown };
    module?: { content: unknown };
  };
  if (root.module) code(root.module.content, out);
  if (root.instance) code(root.instance.content, out);
  if (svelte) markup(root.fragment, out);
  return out;
}
