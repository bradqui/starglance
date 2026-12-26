/** Is this page on another device (Show on other devices: the agent's server on your
 * network) rather than the PC itself? Then the PC-only controls are hidden: Agent
 * settings, joining a fleet, opening the hub's page. The agent's hello says for certain;
 * until it arrives, the address is a good guess (the PC's own page is on 127.0.0.1).
 * `actions`: this device may use Actions (paired over HTTPS and switched on on the PC, spec
 * decision 63); `guarded` the guarded ones too; `paused`: the PC paused them for now. */
export const view = $state({
  // (No address at all is a test drawing a part of the page.)
  remote: typeof location !== "undefined" && !["127.0.0.1", "localhost", "[::1]"].includes(location.hostname),
  actions: false,
  guarded: false,
  /** Full control (spec decision 68): this device may act as the PC. */
  full: false,
  paused: false,
});

/** This page may do what the PC's own page does: it's the PC, or a device with Full
 * control (spec decision 68). Other devices, installing updates and the app's window stay
 * the PC's alone whatever this says. */
export function asPC(): boolean {
  return !view.remote || view.full;
}

/** A device the PC removed: its key no longer works, so back to the pairing page. */
export async function checkPaired(): Promise<void> {
  if (!view.remote) return;
  try {
    const r = await fetch("/api/mode", { cache: "no-store" });
    if (r.status === 401) location.assign("/pair");
  } catch {
    /* the PC is off or unreachable: keep trying to reconnect */
  }
}
