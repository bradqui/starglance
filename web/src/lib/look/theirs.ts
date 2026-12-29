// The layouts and themes another member lets the fleet take copies of (decision 307.1). They
// come from somebody else, so they go through the readers a shared file does, and into your
// own only as a shared file does: opened, looked at, and added.
import { Told } from "../actions/said";
import { parseLayout, type CustomLayout } from "../custom/model";
import { t } from "../lang/lang.svelte";
import { openPicked } from "../share/ask";
import { fileName, pack, toText, type Doc } from "../share/file";
import { saved } from "../share/pc";
import { told } from "../told";
import { parseTheme, type CustomTheme } from "./model";

export interface Theirs {
  layouts: CustomLayout[];
  themes: CustomTheme[];
}
const list = (raw: unknown): unknown[] => (Array.isArray(raw) ? raw.slice(0, 100) : []);

/** Checked, whatever the hub sent. */
export function parseTheirs(raw: unknown): Theirs {
  const r = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
  return {
    layouts: list(r.layouts).flatMap((l) => parseLayout(l, false) ?? []),
    themes: list(r.themes).flatMap((x) => parseTheme(x, false) ?? []),
  };
}

/** From the hub, or in the cockpit through this PC. */
export async function askTheirs(member: string, hub: string | null): Promise<Theirs> {
  const id = encodeURIComponent(member);
  const r = await fetch(hub === null ? `/api/looks/${id}` : `/api/fleet/looks?hub=${encodeURIComponent(hub)}&member=${id}`, { cache: "no-store" });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    const status = String(r.status);
    throw new Told(told(data, () => t("lookedit.theirs.refused", { status })));
  }
  return parseTheirs(data);
}

/** One of them as a shared file holds it: a layout brings the theme it's worn with. */
export function asFile(by: string, what: { layout: CustomLayout; theme?: CustomTheme | null } | { layout?: undefined; theme: CustomTheme }): { doc: Doc; name: string } {
  const { layout, theme } = what;
  return {
    doc: { kind: layout ? "layout" : "theme", version: "", by, layouts: layout ? [layout] : [], themes: theme ? [theme] : [], pages: [], languages: [], look: null },
    name: fileName((layout ?? theme)!.name, layout ? (theme ? "both" : "layout") : "theme"),
  };
}
/** The cockpit asks before it adds one, as for any file (components/share/Files.svelte). */
export async function addTheirs(f: { doc: Doc; name: string }): Promise<void> {
  openPicked(new File([await pack(toText(f.doc))], f.name));
}
/** Saves one where the player says. What happened, to say where it's shown; null when they
 * changed their mind. */
export const keepFile = (f: { doc: Doc; name: string }) => saved(f.doc, f.name);
