// What's new after an update (decision 274.1): a release's section of CHANGELOG.md, put in the
// page by the build (web/release-notes.ts) and drawn as written by WhatsNew.svelte.
//
// Nothing here knows the changelog's headings: whatever the section has is shown, so a part
// that moves out of CHANGELOG.md (the website's, say) simply isn't there.

/** This project's releases on GitHub: every version's notes. */
export const RELEASES_URL = "https://github.com/bradqui/starglance/releases";
const REPO_FILES = "https://github.com/bradqui/starglance/blob/main/";

/** What the build put in the page: its version, and that version's section if it has one. */
export interface ReleaseNotes {
  version: string;
  /** "2026-12-17", from the section's heading; null without a section. */
  date: string | null;
  /** The section's Markdown, without its heading. Null: no section (a beta, a dev build). */
  notes: string | null;
}

/** A package's `__version__ = "..."` (agent/starglance/__init__.py): the version a build
 *  is, a beta's too (tools/release.py stamps it there, not in pyproject.toml). */
export function packageVersion(init: string): string | null {
  return /^__version__ = "([^"]+)"/m.exec(init)?.[1] ?? null;
}

/** One version's section of CHANGELOG.md, by .github/scripts/changelog.sh's rule: the lines
 *  under the `## ` heading whose second word is the version, up to the next `## `, with blank
 *  lines at either end dropped. Null when there's no such section or it's empty. */
export function changelogSection(changelog: string, version: string): { date: string | null; notes: string } | null {
  const lines = changelog.split(/\r?\n/);
  let date: string | null = null;
  let start = -1;
  let end = lines.length;
  for (let i = 0; i < lines.length; i++) {
    if (!lines[i].startsWith("## ")) continue;
    if (start >= 0) {
      end = i;
      break;
    }
    const words = lines[i].split(/\s+/);
    if (words[1] === version) {
      start = i + 1;
      date = /\((\d{4}-\d{2}-\d{2})\)/.exec(lines[i])?.[1] ?? null;
    }
  }
  if (start < 0) return null;
  const notes = lines.slice(start, end).join("\n").replace(/^(?:[ \t]*\n)+/, "").trimEnd();
  return notes.trim() ? { date, notes } : null;
}

// -- drawing it: the little Markdown the changelog uses

export type Inline =
  | { t: "text"; s: string }
  | { t: "b"; s: string }
  | { t: "code"; s: string }
  | { t: "a"; s: string; href: string };

export type Block = { k: "h"; s: string; id: string } | { k: "p"; s: Inline[] } | { k: "ul"; items: Inline[][] };

/** A link's address: the web as written; a file in the repository (docs/RELEASING.md) on
 *  GitHub. Anything else isn't a link. */
function linkTo(href: string): string | null {
  if (/^https:\/\//.test(href)) return href;
  if (/^[\w./-]+$/.test(href) && !href.startsWith("/") && !href.includes("..")) return REPO_FILES + href;
  return null;
}

/** `**bold**`, `` `code` `` and `[text](address)`; everything else is text. */
export function inline(text: string): Inline[] {
  const out: Inline[] = [];
  const re = /`([^`]+)`|\*\*(.+?)\*\*|\[([^\]]+)\]\(([^)\s]+)\)/g;
  let at = 0;
  const push = (part: Inline) => {
    const last = out[out.length - 1];
    if (part.t === "text" && last?.t === "text") last.s += part.s;
    else if (part.s) out.push(part);
  };
  for (let m; (m = re.exec(text)); ) {
    push({ t: "text", s: text.slice(at, m.index) });
    if (m[1] !== undefined) push({ t: "code", s: m[1] });
    else if (m[2] !== undefined) push({ t: "b", s: m[2] });
    else {
      const href = linkTo(m[4]);
      push(href ? { t: "a", s: m[3], href } : { t: "text", s: m[3] });
    }
    at = re.lastIndex;
  }
  push({ t: "text", s: text.slice(at) });
  return out;
}

/** The section as blocks: `### ` headings, `- ` lists, and paragraphs (a run of lines). */
export function blocks(notes: string): Block[] {
  // Lists keep their items' text until the end, so an item carried onto the next line is one.
  const out: (Block | { k: "list"; items: string[] })[] = [];
  let para: string[] = [];
  let list: string[] | null = null;
  let heads = 0;
  const flush = () => {
    if (para.length) out.push({ k: "p", s: inline(para.join(" ")) });
    para = [];
    list = null;
  };
  for (const raw of notes.split(/\r?\n/)) {
    const line = raw.trim();
    const item = /^[-*] (.*)$/.exec(line);
    const head = /^#{3,6} (.*)$/.exec(line);
    if (!line) flush();
    else if (head) {
      flush();
      out.push({ k: "h", s: head[1], id: `wn-${++heads}` });
    } else if (item) {
      if (para.length) flush();
      if (!list) out.push({ k: "list", items: (list = []) });
      list.push(item[1]);
    } else if (list && raw.startsWith("  ")) list[list.length - 1] += " " + line;
    else {
      list = null;
      para.push(line);
    }
  }
  flush();
  return out.map((b) => (b.k === "list" ? { k: "ul", items: b.items.map(inline) } : b));
}

/** The section's opening: what comes before its first heading (the release's lead, and what
 *  works differently after you update), shown apart so it isn't missed. */
export function split(all: Block[]): { lead: Block[]; rest: Block[] } {
  const i = all.findIndex((b) => b.k === "h");
  return i < 0 ? { lead: [], rest: all } : { lead: all.slice(0, i), rest: all.slice(i) };
}
