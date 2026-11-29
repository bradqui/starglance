/** The hub's fleet page, signed in: the agent asks the hub for a one-time link (POST
 * /api/fleet/open on 127.0.0.1). For phones and other screens, your account, and admin;
 * the cockpit page shows the fleet itself too. In the Windows app (pywebview) the link
 * opens in the default browser; in a browser, in a new tab. */
import { appWindow } from "./appwin.svelte";

export async function openOnHub(hub?: string | null): Promise<void> {
  const url = `/api/fleet/open${hub ? `?hub=${encodeURIComponent(hub)}` : ""}`;
  const app = appWindow.api?.open_external;
  if (app) {
    const body = await fetch(url, { method: "POST" })
      .then((r) => r.json())
      .catch(() => ({}));
    if (body.url) await app(body.url);
    return;
  }
  const tab = window.open("about:blank", "_blank");
  try {
    const r = await fetch(url, { method: "POST" });
    const body = await r.json();
    if (body.url && tab) tab.location.href = body.url;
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
    if (body.url) await app(next(body.url), title);
    return;
  }
  const tab = window.open("about:blank", "_blank");
  try {
    const r = await fetch(url, { method: "POST" });
    const body = await r.json();
    if (body.url && tab) tab.location.href = next(body.url);
    else tab?.close();
  } catch {
    tab?.close();
  }
}
