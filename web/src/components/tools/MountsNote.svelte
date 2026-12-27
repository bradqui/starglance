<script lang="ts">
  // A picked ship whose mounts aren't here, in Spacedock and in the Market's Fits my ship: what's
  // shown without them, and how they come. They come by themselves with FleetYards on (decision
  // 394.1), so this has no switch of its own: only the one question, or another try.
  import { untrack } from "svelte";
  import { canDraw, modelsAllowed } from "../../lib/holo/support.svelte";
  import { FLEETYARDS_URL, switchMounts, type MountsState } from "../../lib/lists.svelte";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { view } from "../../lib/remote.svelte";
  import FleetYardsAsk from "../FleetYardsAsk.svelte";

  let {
    cls,
    prefs,
    mounts,
    goes = false,
    kept = 0,
  }: {
    cls: string;
    prefs: Prefs;
    mounts: MountsState | null;
    /** It's about what goes in the ship, not what's in it. */
    goes?: boolean;
    /** Loadouts there are for it, which need its mounts. */
    kept?: number;
  } = $props();

  /** This page is the PC's own, and has a yes the PC hasn't heard of. */
  const comes = $derived(!view.remote && !!mounts && !mounts.on && prefs.fleetyards === "on");
  /** A yes would show the ship in 3D here too. */
  const solid = $derived(modelsAllowed.fleetyards && canDraw() && (prefs.shipModels === "ask" || prefs.shipModels === "real"));
  const why = $derived(mounts?.on ? (mounts.errors[cls] ?? "") : "");
  let busy = $state(false);
  let failed = $state("");
  async function get(again = false) {
    busy = true;
    failed = "";
    try {
      await switchMounts(true, cls, again);
    } catch (e) {
      failed = (e as Error).message;
    } finally {
      busy = false;
    }
  }
  $effect(() => {
    if (comes) untrack(() => void get());
  });
</script>

{#snippet site()}<a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">FleetYards.net</a>{/snippet}

{#if mounts?.fetching === cls || busy}
  <p class="note" aria-live="polite">{goes ? "What goes inside it" : "What's inside it"}. Its guns, racks and the rest are on their way from FleetYards.net…</p>
{:else}
  <p class="note">
    Only what{goes ? " goes" : "'s"} inside it: shields, coolers, power plants, quantum and jump drives.
    {#if mounts && !why && !failed && !(prefs.fleetyards === "ask" && !mounts.on && !view.remote)}<!-- (the question says it itself) -->Guns, racks and the rest come from {@render site()}, a community site.{/if}
    {#if mounts && !mounts.on && view.remote}You can switch it on at the PC, in Settings, under Display.{/if}
    {#if kept && mounts && !mounts.on}{kept === 1 ? "The loadout you made for it is kept, and needs" : `The ${kept} loadouts you made for it are kept, and need`} them.{/if}
  </p>
  {#if why || failed}
    <div class="failed">
      <p class="note" role="status">{why || failed.replace(/\.$/, "")}, so guns, racks and the rest aren't shown.</p>
      {#if !view.remote}<button type="button" class="set-btn small" onclick={() => get(true)}>Try again</button>{/if}
    </div>
  {:else if mounts && !mounts.on && !view.remote}
    <FleetYardsAsk
      what={goes ? "Show the guns, racks and the rest that go on it?" : solid ? "Show the ship in 3D, with its guns, racks and the rest?" : "Show its guns, racks and the rest?"}
      {prefs}
    />
  {/if}
{/if}

<style>
  .failed {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 12px;
  }
</style>
