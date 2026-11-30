/** Addresses that arrive from a hub (wing voice links, avatars, the host's page) are used
 * only as https web addresses: never javascript:, data: or an app link, whatever a hub sends. */
export function webUrl(url: string | null | undefined): string | null {
  return typeof url === "string" && /^https:\/\//i.test(url) ? url : null;
}
