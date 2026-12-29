<script lang="ts">
  // A picked ship whose mounts aren't here, in Spacedock and in the Market's Fits my ship: what's
  // shown without them, and how they come. They come by themselves with FleetYards on (decision
  // 394.1), so this has no switch of its own: only the one question, or another try.
  import { untrack } from "svelte";
  import { sayOf, type Said } from "../../lib/actions/said";
  import { canDraw, modelsAllowed } from "../../lib/holo/support.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { FLEETYARDS_URL, mountsWhy, switchMounts, type MountsState } from "../../lib/lists.svelte";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { view } from "../../lib/remote.svelte";
  import FleetYardsAsk from "../FleetYardsAsk.svelte";
  import T from "../T.svelte";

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
  /** Why its mounts aren't here, as the agent says it: by its code where the page has the words. */
  const why = $derived(mounts?.on ? mountsWhy(mounts, cls) : null);
  let busy = $state(false);
  /** Why asking for them didn't work, as what to say. */
  let failed = $state.raw<Said | null>(null);
  /** It starts a sentence of the page's, so it loses its own full stop. */
  const start = (said: Said) => said().replace(/[.。]$/, "");
  async function get(again = false) {
    busy = true;
    failed = null;
    try {
      await switchMounts(true, cls, again);
    } catch (e) {
      failed = sayOf(e);
    } finally {
      busy = false;
    }
  }
  $effect(() => {
    if (comes) untrack(() => void get());
  });
</script>

{#if mounts?.fetching === cls || busy}
  <p class="note" aria-live="polite">{goes ? t("fleetyards.mounts.coming.goes") : t("fleetyards.mounts.coming.has")}</p>
{:else}
  <p class="note">
    {goes ? t("market.mounts.note.inside") : t("fleetyards.mounts.only")}
    {#if mounts && !why && !failed && !(prefs.fleetyards === "ask" && !mounts.on && !view.remote)}<!-- (the question says it itself) --><T id="fleetyards.mounts.from">{#snippet a(words: string)}<a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T>{/if}
    {#if mounts && !mounts.on && view.remote}{t("fleetyards.mounts.at_pc", { settings: t("settings.title"), display: t("settings.tab.display") })}{/if}
    {#if kept && mounts && !mounts.on}{t("fleetyards.mounts.kept", { n: kept })}{/if}
  </p>
  {#if why || failed}
    <div class="failed">
      <p class="note" role="status">{t("market.mounts.failed", { error: why ? why() : failed ? start(failed) : "" })}</p>
      {#if !view.remote}<button type="button" class="set-btn small" onclick={() => get(true)}>{t("fleetyards.mounts.again")}</button>{/if}
    </div>
  {:else if mounts && !mounts.on && !view.remote}
    <FleetYardsAsk what={goes ? t("fleetyards.mounts.ask.goes") : solid ? t("fleetyards.mounts.ask.solid") : t("fleetyards.mounts.ask.has")} {prefs} />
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
