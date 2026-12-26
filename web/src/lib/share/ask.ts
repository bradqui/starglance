// Asking for the share dialogs from anywhere (components/share/Files.svelte listens, in App):
// a layout or a theme to share, or a file somebody picked.
import type { CustomLayout } from "../custom/model";
import { listed, t } from "../lang/lang.svelte";
import type { CustomTheme } from "../look/model";

export type Sharing = { layout: CustomLayout } | { theme: CustomTheme };
export const SHARE = "sg:share";
export const OPEN = "sg:open";

export const share = (what: Sharing) => dispatchEvent(new CustomEvent<Sharing>(SHARE, { detail: what }));
export const openPicked = (f: File) => dispatchEvent(new CustomEvent<File>(OPEN, { detail: f }));

/** "3 layouts, 1 theme, 4 Actions pages, and 1 language": the ones there are, and then
 * `rest`. Call it where it's drawn. */
export function counted(n: { layouts: number; themes: number; pages: number; languages: number }, ...rest: string[]): string {
  return listed([
    ...(n.layouts ? [t("share.count.layouts", { n: n.layouts })] : []),
    ...(n.themes ? [t("share.count.themes", { n: n.themes })] : []),
    ...(n.pages ? [t("share.count.pages", { n: n.pages })] : []),
    ...(n.languages ? [t("share.count.languages", { n: n.languages })] : []),
    ...rest,
  ]);
}
