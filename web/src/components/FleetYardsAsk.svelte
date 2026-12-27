<script lang="ts">
  // The one question about FleetYards (decisions 387.1 and 394.1), wherever something from there would
  // show first. `what` is what it would show here; the rest says what a yes covers, and what
  // FleetYards sees of it. (A device answers for itself, and never for what the PC asks for.)
  import { FLEETYARDS_URL } from "../lib/fleetyards";
  import { answer } from "../lib/fleetyardsyes";
  import type { Prefs } from "../lib/prefs.svelte";
  import { view } from "../lib/remote.svelte";

  let { what, prefs }: { /** "Show a picture?" */ what: string; prefs: Prefs } = $props();
  /** Somebody who said no isn't asked again: a button has the question behind it. */
  let open = $state(false);
</script>

{#if prefs.fleetyards === "off" && !open}
  <div><button type="button" class="set-btn small" aria-expanded="false" onclick={() => (open = true)}>Use FleetYards…</button></div>
{:else if prefs.fleetyards !== "on"}
  <div class="ask" role="group" aria-label="Show what comes from FleetYards">
    <span class="q"
      ><b>{what}</b> It comes from <a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">FleetYards.net</a>, a community site. A yes is for everything Starglance shows from there{view.remote ? " on this device: 3D ships, liveries, and pictures" : ": 3D ships, what fits them, liveries, and pictures"}. FleetYards.net then sees your IP address and which ships and items you
      open.</span
    >
    <span class="btns">
      <button type="button" class="set-btn small primary" onclick={() => answer(prefs, true)}>Yes, show them</button>
      <button type="button" class="set-btn small" onclick={() => (answer(prefs, false), (open = false))}>Not now</button>
    </span>
  </div>
{/if}

<style>
  .ask {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 12px;
    color: var(--text-2);
    font-size: 0.76rem;
  }
  .q {
    flex: 1 1 260px;
  }
  .q b {
    color: var(--text);
    font-weight: 600;
  }
  .q a {
    color: inherit;
  }
  .btns {
    display: inline-flex;
    gap: 8px;
  }
</style>
