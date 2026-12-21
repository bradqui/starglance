import { WING_COLOURS } from "./types";

/** Addresses that arrive from a hub (wing voice links, avatars, the host's page) are used
 * only as https web addresses: never javascript:, data: or an app link, whatever a hub sends. */
export function webUrl(url: string | null | undefined): string | null {
  return typeof url === "string" && /^https:\/\//i.test(url) ? url : null;
}

/** A member's picture: Discord's own (the only place a hub gets one, when the member connected
 * Discord), never whatever https address a hub names. */
export function avatarUrl(url: string | null | undefined): string | null {
  return typeof url === "string" && /^https:\/\/cdn\.discordapp\.com\/avatars\/[\w./?=&-]+$/i.test(url) ? url : null;
}

/** A wing's colour as the page draws it (`--wing-<name>`, lib/themes.ts). The name comes from a
 * hub and goes into a style, so only the names the page knows: anything else in there could
 * end a `var()` early and name an address for the browser to fetch. */
export function wingVar(colour: string | null | undefined): string {
  return (WING_COLOURS as readonly string[]).includes(colour ?? "") ? `var(--wing-${colour})` : "var(--text-3)";
}
