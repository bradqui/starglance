<script lang="ts">
  // The fleet view in the cockpit page. In several fleets (one per org's hub), the one you
  // picked: switching makes a new view, with its own connection.
  import { fleetPick } from "../lib/fleetpick.svelte";
  import type { Snippet } from "svelte";
  import type { ActionsDock } from "../lib/actions/dock";
  import type { PrefsStore } from "../lib/prefs.svelte";
  import LocalFleetView from "./LocalFleetView.svelte";

  let {
    store,
    onBack,
    section,
    onSection,
    actions,
    actionsDock,
  }: {
    store: PrefsStore;
    onBack?: () => void;
    section?: "roster" | "ops" | "hangar";
    /** On a phone, Fleet's Roster and Ops are one section (decision 292.1): pick between them. */
    onSection?: (s: "roster" | "ops") => void;
    /** Your Actions, docked to an edge under the top bar (decision 364.3). */
    actions?: Snippet;
    actionsDock?: ActionsDock;
  } = $props();
</script>

{#key fleetPick.hub}
  <LocalFleetView {store} {onBack} {section} {onSection} {actions} {actionsDock} hub={fleetPick.hub} />
{/key}
