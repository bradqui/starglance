// One message of a language file, read and filled in (decision 326.2).
//
// A message is text with named values in it, in the part of ICU MessageFormat that
// translators and their tools know:
//
//   Update {version}
//   {n, plural, one {# moment marked} other {# moments marked}}
//   {state, select, tray {Minimize to the tray} other {Minimize}}
//   Choose <b>Open in browser</b>.
//
// `=0` and the like pick an exact number, `#` is the number inside a plural, `''` is an
// apostrophe and '{…}' is text with braces in it. A lone apostrophe is just an apostrophe
// (l'appareil), which is ICU's own rule too.
//
// A tag is a name, never markup: the page decides what <b> or <a> is (components/T.svelte),
// so a message can't bring an address, a style or a script with it. Anything this reader
// doesn't know is refused whole (`parse` gives null) and the next language in line is used.
// A language file can come from a stranger, so everything here is bounded.

/** The most a message may be: longer, deeper or busier is refused. */
export const MAX_LENGTH = 4000;
const MAX_DEPTH = 5;
const MAX_NODES = 300;

export type Node =
  | string
  | { t: "arg"; name: string }
  | { t: "num" } // `#` in a plural
  | { t: "plural"; name: string; ordinal: boolean; cases: Record<string, Node[]> }
  | { t: "select"; name: string; cases: Record<string, Node[]> }
  | { t: "tag"; name: string; body: Node[] };

/** A message ready to fill in. One with nothing to fill in is its text. */
export type Message = string | Node[];
export type Value = string | number;
export type Values = Record<string, Value>;

/** What filling in needs from the language: which plural a number takes, and how it writes one. */
export interface Rules {
  plural(n: number, ordinal: boolean): string;
  number(n: number): string;
}

const NAME = /[A-Za-z_][A-Za-z0-9_]*/y;
const TAG_OPEN = /<([a-z][a-z0-9]*)>/y;
const TAG_CLOSE = /<\/([a-z][a-z0-9]*)>/y;
const CASE = /=\d{1,9}|[A-Za-z0-9_]+/y;
const PLURALS = new Set(["zero", "one", "two", "few", "many", "other"]);
/** Text that is only text: nothing to read, the common case. */
const PLAIN = /^[^{}<']*$/;

class Refused extends Error {}

class Reader {
  i = 0;
  nodes = 0;
  constructor(readonly s: string) {}

  match(re: RegExp): RegExpExecArray | null {
    re.lastIndex = this.i;
    const m = re.exec(this.s);
    if (m) this.i = re.lastIndex;
    return m;
  }
  space(): void {
    while (this.i < this.s.length && /\s/.test(this.s[this.i])) this.i++;
  }
  expect(ch: string): void {
    if (this.s[this.i] !== ch) throw new Refused();
    this.i++;
  }

  /** Text and what's in it, up to the end, a case's closing brace or a tag's end. */
  message(depth: number, inPlural: boolean, tag: string | null): Node[] {
    if (depth > MAX_DEPTH) throw new Refused();
    const out: Node[] = [];
    let text = "";
    const push = (n: Node) => {
      if (text) out.push(text);
      text = "";
      out.push(n);
      if (++this.nodes > MAX_NODES) throw new Refused();
    };
    const s = this.s;
    while (this.i < s.length) {
      const c = s[this.i];
      if (c === "'") {
        const next = s[this.i + 1];
        if (next === "'") {
          text += "'";
          this.i += 2;
        } else if (next === "{" || next === "}" || next === "<" || (next === "#" && inPlural)) {
          // Quoted: as written, up to the next apostrophe ('' inside is one).
          this.i++;
          for (;;) {
            if (this.i >= s.length) throw new Refused();
            if (s[this.i] === "'") {
              if (s[this.i + 1] !== "'") break;
              this.i++;
            }
            text += s[this.i++];
          }
          this.i++;
        } else {
          text += c;
          this.i++;
        }
      } else if (c === "{") {
        this.i++;
        push(this.argument(depth, inPlural));
      } else if (c === "}") {
        if (depth === 0 || tag) throw new Refused();
        break; // the end of a case
      } else if (c === "#" && inPlural) {
        this.i++;
        push({ t: "num" });
      } else if (c === "<") {
        const close = this.match(TAG_CLOSE);
        if (close) {
          if (close[1] !== tag) throw new Refused();
          if (text) out.push(text);
          return out;
        }
        const open = this.match(TAG_OPEN);
        if (open) push({ t: "tag", name: open[1], body: this.message(depth + 1, inPlural, open[1]) });
        else {
          text += c; // "< 5 min"
          this.i++;
        }
      } else {
        text += c;
        this.i++;
      }
    }
    if (tag) throw new Refused(); // never closed
    if (text) out.push(text);
    return out;
  }

  /** After a `{`: a value, a plural or a choice. */
  argument(depth: number, inPlural: boolean): Node {
    this.space();
    const name = this.match(NAME)?.[0];
    if (!name) throw new Refused();
    this.space();
    if (this.s[this.i] === "}") {
      this.i++;
      return { t: "arg", name };
    }
    this.expect(",");
    this.space();
    const kind = this.match(NAME)?.[0];
    if (kind !== "plural" && kind !== "selectordinal" && kind !== "select") throw new Refused();
    this.space();
    this.expect(",");
    const plural = kind !== "select";
    const cases: Record<string, Node[]> = Object.create(null);
    for (;;) {
      this.space();
      if (this.s[this.i] === "}") break;
      const which = this.match(CASE)?.[0];
      if (!which || which in cases) throw new Refused();
      if (plural ? !which.startsWith("=") && !PLURALS.has(which) : which.startsWith("=")) throw new Refused();
      this.space();
      this.expect("{");
      cases[which] = this.message(depth + 1, plural || inPlural, null);
      this.expect("}");
    }
    this.i++;
    if (!("other" in cases)) throw new Refused();
    return plural ? { t: "plural", name, ordinal: kind === "selectordinal", cases } : { t: "select", name, cases };
  }
}

/** A message's text, read. Null: it isn't one this reader takes. */
export function parse(text: string): Message | null {
  if (typeof text !== "string" || text.length > MAX_LENGTH) return null;
  if (PLAIN.test(text)) return text;
  const r = new Reader(text);
  try {
    const out = r.message(0, false, null);
    return out.length === 0 ? "" : out.length === 1 && typeof out[0] === "string" ? out[0] : out;
  } catch (e) {
    if (e instanceof Refused) return null;
    throw e;
  }
}

/** A piece of a filled-in message: text, or text inside a named tag. */
export interface Piece {
  tag: string | null;
  text: string;
}

function fill(nodes: Node[], values: Values, rules: Rules, n: number | null, out: Piece[] | null): string {
  let text = "";
  for (const node of nodes) {
    if (typeof node === "string") text += node;
    else if (node.t === "arg") {
      const v = values[node.name];
      text += v === undefined ? `{${node.name}}` : typeof v === "number" ? rules.number(v) : String(v);
    } else if (node.t === "num") text += n === null ? "#" : rules.number(n);
    else if (node.t === "tag") {
      const inner = fill(node.body, values, rules, n, null);
      if (out) {
        if (text) out.push({ tag: null, text });
        text = "";
        out.push({ tag: node.name, text: inner });
      } else text += inner;
    } else if (node.t === "select") {
      const v = values[node.name];
      const which = v !== undefined && String(v) in node.cases ? String(v) : "other";
      text += fill(node.cases[which], values, rules, n, null);
    } else {
      const v = Number(values[node.name]);
      const exact = `=${v}`;
      const which = exact in node.cases ? exact : Number.isFinite(v) ? rules.plural(v, node.ordinal) : "other";
      text += fill(node.cases[which in node.cases ? which : "other"], values, rules, Number.isFinite(v) ? v : null, null);
    }
  }
  if (out && text) out.push({ tag: null, text });
  return text;
}

/** The message as text. Tags are only their words here. A value that wasn't given shows as `{name}`. */
export function format(m: Message, values: Values, rules: Rules): string {
  return typeof m === "string" ? m : fill(m, values, rules, null, null);
}

/** The message as pieces, for a page that draws its tags (T.svelte). A tag inside a plural
 *  or a choice, or inside another tag, is only its words. */
export function pieces(m: Message, values: Values, rules: Rules): Piece[] {
  if (typeof m === "string") return m ? [{ tag: null, text: m }] : [];
  const out: Piece[] = [];
  fill(m, values, rules, null, out);
  return out;
}

/** What a message asks for: its values' names and its tags' names. */
export function asks(m: Message): { values: Set<string>; tags: Set<string> } {
  const values = new Set<string>();
  const tags = new Set<string>();
  const walk = (nodes: Node[]) => {
    for (const n of nodes) {
      if (typeof n === "string" || n.t === "num") continue;
      if (n.t === "tag") {
        tags.add(n.name);
        walk(n.body);
      } else {
        values.add(n.name);
        if (n.t !== "arg") for (const c of Object.values(n.cases)) walk(c);
      }
    }
  };
  if (typeof m !== "string") walk(m);
  return { values, tags };
}

/** A translation may use only what the English uses: a value English never gives would show
 *  as `{name}`, and a tag the page doesn't draw would be lost. */
export function fits(translation: Message, english: Message): boolean {
  const a = asks(translation);
  const b = asks(english);
  return [...a.values].every((v) => b.values.has(v)) && [...a.tags].every((t) => b.tags.has(t));
}

/** Every plural case a message uses, for the check of a language's own plurals. */
export function pluralCases(m: Message): { ordinal: boolean; cases: string[] }[] {
  const out: { ordinal: boolean; cases: string[] }[] = [];
  const walk = (nodes: Node[]) => {
    for (const n of nodes) {
      if (typeof n === "string" || n.t === "num" || n.t === "arg") continue;
      if (n.t === "tag") walk(n.body);
      else {
        if (n.t === "plural") out.push({ ordinal: n.ordinal, cases: Object.keys(n.cases).filter((c) => !c.startsWith("=")) });
        for (const c of Object.values(n.cases)) walk(c);
      }
    }
  };
  if (typeof m !== "string") walk(m);
  return out;
}

/** The same message with its words changed and everything else kept (the made-up language). */
export function mapText(m: Message, change: (text: string) => string): Message {
  if (typeof m === "string") return change(m);
  const walk = (nodes: Node[]): Node[] =>
    nodes.map((n) => {
      if (typeof n === "string") return change(n);
      if (n.t === "tag") return { ...n, body: walk(n.body) };
      if (n.t !== "plural" && n.t !== "select") return n;
      const cases: Record<string, Node[]> = Object.create(null);
      for (const [k, v] of Object.entries(n.cases)) cases[k] = walk(v);
      return { ...n, cases };
    });
  return walk(m);
}
