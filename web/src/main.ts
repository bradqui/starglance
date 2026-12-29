import { mount } from "svelte";
import "./app.css";
import "./designs.css";
import "./settings.css";
import { beatCss } from "./lib/beat-css";
import { installHints } from "./lib/hints";
import { home } from "./lib/lang/choose";
import { startLanguage } from "./lib/lang/lang.svelte";
import { view } from "./lib/remote.svelte";
import type { HubMode } from "./lib/types";

// One page, two homes: the agent serves it on 127.0.0.1 (your own cockpit view),
// the hub serves it to the org (the fleet). /api/mode says which, and on this PC whether
// this browser is connected to Starglance (spec decision 101): the agent answers only
// pages it opened itself, so a browser that wasn't gets told how.
let connected = true;
async function detectMode(): Promise<HubMode | null> {
  try {
    const r = await fetch("/api/mode", { cache: "no-store" });
    const body = await r.json();
    if (body?.mode === "local" && body.session === false) connected = false;
    return body?.mode === "fleet" ? (body as HubMode) : null;
  } catch {
    return null; // an older agent without /api/mode: local
  }
}

beatCss();
installHints();
const target = document.getElementById("app")!;
// The page's language is in hand before anything is drawn, so nothing shows in English first.
// (A language of the player's own is the PC's to give, so only a connected page of the
// agent's asks for one: decision 345.4.)
const mode = detectMode();
const [hub] = await Promise.all([mode, startLanguage(mode.then((fleet) => !fleet && connected))]);
// Only this PC's own cockpit page tells the agent which language its menus take (decision
// 344.4): a hub's page and a paired device each have their own, and no say over the PC's.
if (!hub && connected) {
  home.onPc = () => !view.remote;
  home.cockpit = () => true;
}
// Each home loads only its own code (the shared parts are split out by the build).
export default hub
  ? mount((await import("./components/fleet/FleetApp.svelte")).default, { target, props: { mode: hub } })
  : connected
    ? mount((await import("./App.svelte")).default, { target })
    : mount((await import("./components/NotConnected.svelte")).default, { target });
