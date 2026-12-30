<script lang="ts">
  // Through all of a ship's mounts, or straight to one of them: over what fits the one that's
  // open, or on a phone in the row under the ship (decision 460.1).
  import { t } from "../../../lib/lang/lang.svelte";
  import { inOrder, mountName, timesName, type DockShip } from "../../../lib/spacedock";

  let { ship, at, onmount }: { ship: DockShip; /** The one that's open. */ at: string; onmount: (at: string) => void } = $props();

  const every = $derived(inOrder(ship.mounts));
  const here = $derived(every.findIndex((x) => x.mount.at === at));
  const go = (by: number) => onmount(every[(here + by + every.length) % every.length].mount.at);
</script>

{#if every.length > 1 && here >= 0}
  <span class="through">
    <button type="button" class="set-btn small" aria-label={t("spacedock.mounts.before")} onclick={() => go(-1)}>‹</button>
    <select class="set-select" data-fit="cut" aria-label={t("spacedock.mounts.pick")} value={at} onchange={(e) => onmount(e.currentTarget.value)}>
      {#each every as x (x.mount.at)}{@const called = timesName(x.mount.n, mountName(x.mount))}<option value={x.mount.at}>{"  ".repeat(x.deep)}{x.mount.has?.name ? t("spacedock.mounts.with", { mount: called, name: x.mount.has.name }) : called}</option>{/each}
    </select>
    <button type="button" class="set-btn small" aria-label={t("spacedock.mounts.next")} onclick={() => go(1)}>›</button>
  </span>
{/if}

<style>
  .through {
    flex: 0 1 320px;
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }
  /* A phone on its side has it beside the ship. */
  :global(html.phone.sideways) .through {
    flex-basis: 270px;
  }
  select {
    flex: 1;
    min-width: 0;
  }
</style>
