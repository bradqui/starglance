<script lang="ts">
  // A picked ship whose mounts aren't here, in Spacedock and in the Market's Fits my ship: what's
  // shown without them, and how they come. One yes to FleetYards is for its 3D ships and for the
  // mounts of the ships picked (decision 387.1): who said it to the first isn't asked again.
  import { untrack } from "svelte";
  import { canDraw, modelsAllowed, modelsChoice } from "../../lib/holo/support.svelte";
  import { FLEETYARDS_URL, switchMounts, type MountsState } from "../../lib/lists.svelte";
  import { asksBoth, followsModels } from "../../lib/mountsyes";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { view } from "../../lib/remote.svelte";

  let { cls, prefs, mounts, goes = false }: { cls: string; prefs: Prefs; mounts: MountsState | null; /** It's about what goes in the ship, not what's in it. */ goes?: boolean } = $props();

  const models = $derived(modelsChoice(prefs));
  const both = $derived(asksBoth(mounts, models, !view.remote, modelsAllowed.fleetyards && canDraw()));
  const follows = $derived(followsModels(mounts, models, !view.remote));
  let busy = $state(false);
  let failed = $state("");
  async function get() {
    busy = true;
    failed = "";
    try {
      await switchMounts(true, cls);
    } catch (e) {
      failed = (e as Error).message;
    } finally {
      busy = false;
    }
  }
  $effect(() => {
    if (follows) untrack(() => void get());
  });
</script>

{#snippet site()}<a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">FleetYards.net</a>{/snippet}

{#if mounts?.fetching === cls || (follows && busy)}
  <p class="note" aria-live="polite">{goes ? "What goes inside it" : "What's inside it"}. Getting its mounts from FleetYards.net, for the guns and the rest…</p>
{:else}
  <p class="note">
    Only what{goes ? " goes" : "'s"} inside it: shields, coolers, power plants, quantum and jump drives.
    {#if mounts?.on}{mounts.errors[cls] ? `${mounts.errors[cls]}, so guns, racks and the rest aren't shown.` : ""}
    {:else if mounts && !both}Guns, racks and the rest need its mounts from {@render site()}, a community site. {view.remote ? "You can switch this on at the PC." : "It then sees your IP address and which ships you pick here."}{/if}
  </p>
  {#if both}
    <p class="note">
      <b>Show {goes ? "the guns, racks and the rest that go on it" : "the ship in 3D, with its guns, racks and the rest"}?</b> That comes from {@render site()}, a community site, which then sees your IP address and which ships you pick. A yes is for {goes
        ? "real 3D ships too, in the cockpit and Spacedock."
        : "real ships in the cockpit too."}
    </p>
    <div class="yes">
      <button type="button" class="set-btn small primary" onclick={() => (prefs.shipModels = "real")}>Show {goes ? "them" : "it"}</button>
      <button type="button" class="set-btn small" onclick={() => (prefs.shipModels = "generic")}>Not now</button>
    </div>
  {:else if mounts && !mounts.on && !view.remote}
    <div><button type="button" class="set-btn small" disabled={busy} onclick={get}>Get ships' mounts</button></div>
  {/if}
{/if}
{#if failed}<p class="set-alert warn">{failed}</p>{/if}

<style>
  .yes {
    display: flex;
    gap: 6px;
  }
</style>
