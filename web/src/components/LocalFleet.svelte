<script lang="ts">
  // The fleet view in the cockpit page. In several fleets (one per org's hub), the one you
  // picked: switching makes a new view, with its own connection.
  import { fleetPick } from "../lib/fleetpick.svelte";
  import type { PrefsStore } from "../lib/prefs.svelte";
  import LocalFleetView from "./LocalFleetView.svelte";

  let {
    store,
    onBack,
    section,
    onSection,
  }: {
    store: PrefsStore;
    onBack?: () => void;
    section?: "roster" | "ops" | "hangar";
    /** On a phone, Fleet's Roster and Ops are one section (decision 292.1): pick between them. */
    onSection?: (s: "roster" | "ops") => void;
  } = $props();
</script>

{#key fleetPick.hub}
  <LocalFleetView {store} {onBack} {section} {onSection} hub={fleetPick.hub} />
{/key}
