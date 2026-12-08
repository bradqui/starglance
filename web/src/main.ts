import { mount } from "svelte";
import "./app.css";
import "./designs.css";
import "./settings.css";
import { beatCss } from "./lib/beat-css";
import { installHints } from "./lib/hints";
import type { HubMode } from "./lib/types";

// One page, two homes: the agent serves it on 127.0.0.1 (your own cockpit view),
// the hub serves it to the org (the fleet). /api/mode says which.
async function detectMode(): Promise<HubMode | null> {
  try {
    const r = await fetch("/api/mode", { cache: "no-store" });
    const body = await r.json();
    return body?.mode === "fleet" ? (body as HubMode) : null;
  } catch {
    return null; // an older agent without /api/mode: local
  }
}

beatCss();
installHints();
const target = document.getElementById("app")!;
const hub = await detectMode();
// Each home loads only its own code (the shared parts are split out by the build).
export default hub
  ? mount((await import("./components/fleet/FleetApp.svelte")).default, { target, props: { mode: hub } })
  : mount((await import("./App.svelte")).default, { target });
