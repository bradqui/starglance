// Asking for the share dialogs from anywhere (components/share/Files.svelte listens, in App):
// a layout or a theme to share, or a file somebody picked.
import type { CustomLayout } from "../custom/model";
import type { CustomTheme } from "../look/model";

export type Sharing = { layout: CustomLayout } | { theme: CustomTheme };
export const SHARE = "sg:share";
export const OPEN = "sg:open";

export const share = (what: Sharing) => dispatchEvent(new CustomEvent<Sharing>(SHARE, { detail: what }));
export const openPicked = (f: File) => dispatchEvent(new CustomEvent<File>(OPEN, { detail: f }));

/** "3 layouts, 1 theme, and 4 Actions pages": the ones there are. */
export function counted(n: { layouts: number; themes: number; pages: number }, ...rest: string[]): string {
  const some = (k: number, one: string) => (k ? [`${k} ${one}${k === 1 ? "" : "s"}`] : []);
  const all = [...some(n.layouts, "layout"), ...some(n.themes, "theme"), ...some(n.pages, "Actions page"), ...rest];
  return all.length > 2 ? `${all.slice(0, -1).join(", ")}, and ${all.at(-1)}` : all.join(" and ");
}
