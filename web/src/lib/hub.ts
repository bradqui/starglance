/** The hub's fleet page, signed in: the agent asks the hub for a one-time link (POST
 * /api/fleet/open on 127.0.0.1). For phones and other screens, your account, and admin;
 * the cockpit page shows the fleet itself too. In the Windows app (pywebview) the link
 * opens in the default browser; in a browser, in a new tab. */
import { appWindow } from "./appwin.svelte";

/** Only a web address is ever opened from a hub's answer (never javascript:, file: or an
 * app link). The agent already checks it's the hub's own; this is the page's own check. */
function web(url: unknown): string | null {
  return typeof url === "string" && /^https?:\/\//i.test(url) ? url : null;
}

export async function openOnHub(hub?: string | null): Promise<void> {
  const url = `/api/fleet/open${hub ? `?hub=${encodeURIComponent(hub)}` : ""}`;
  const app = appWindow.api?.open_external;
  if (app) {
    const body = await fetch(url, { method: "POST" })
      .then((r) => r.json())
      .catch(() => ({}));
    const link = web(body.url);
    if (link) await app(link);
    return;
  }
  const tab = window.open("about:blank", "_blank");
  try {
    const r = await fetch(url, { method: "POST" });
    const body = await r.json();
    const link = web(body.url);
    if (link && tab) tab.location.href = link;
    else tab?.close();
  } catch {
    tab?.close();
  }
}

/** Fleet settings (spec decision 35): the hub's /manage page on one section ("account",
 * "wings", "admin", "admin/invites"...), signed in with a one-time link. The Windows app shows it
 * in a settings window of its own; a browser, in a new tab. */
export async function openSettings(hub: string | null | undefined, section: string, title: string): Promise<void> {
  const url = `/api/fleet/open${hub ? `?hub=${encodeURIComponent(hub)}` : ""}`;
  const next = (link: string) => `${link}?next=${encodeURIComponent(`/manage#${section}`)}`;
  const app = appWindow.api?.open_settings;
  if (app) {
    const body = await fetch(url, { method: "POST" })
      .then((r) => r.json())
      .catch(() => ({}));
    const link = web(body.url);
    if (link) await app(next(link), title);
    return;
  }
  const tab = window.open("about:blank", "_blank");
  try {
    const r = await fetch(url, { method: "POST" });
    const body = await r.json();
    const link = web(body.url);
    if (link && tab) tab.location.href = next(link);
    else tab?.close();
  } catch {
    tab?.close();
  }
}
