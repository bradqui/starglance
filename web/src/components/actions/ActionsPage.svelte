<script lang="ts">
  import type { Snapshot } from "../../lib/types";
  import ActionsDeck from "./ActionsDeck.svelte";

  // Actions on their own (#actions): the pop-out window beside the game, or a whole
  // screen. The tabs go to the bottom on a phone-sized screen, in thumb reach.
  let {
    snap,
    popout = false,
    replay = false,
    back = "Cockpit",
    onBack,
  }: {
    snap: Snapshot | null;
    popout?: boolean;
    replay?: boolean;
    /** Where the back button goes (the cockpit, or a ship on the fleet page). */
    back?: string;
    onBack: () => void;
  } = $props();

  let w = $state(typeof window === "undefined" ? 1000 : innerWidth);
  // The app's pop-out never takes the keyboard (so the game keeps it): no editing there.
  const inAppPopout = new URLSearchParams(location.search).get("popout") === "app";
</script>

<svelte:window bind:innerWidth={w} />

<main class="page" class:popout class:replay>
  {#if !popout}
    <header>
      <button type="button" class="back" onclick={onBack}>◀ {back}</button>
      <h1 class="label">Actions</h1>
    </header>
  {/if}
  <div class="box">
    <ActionsDeck
      {snap}
      fill
      tabs={w < 600 ? "bottom" : "top"}
      where={popout ? "popout" : "page"}
      editable={!inAppPopout}
    />
  </div>
</main>

<style>
  .page {
    height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom));
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    gap: 10px;
    padding: 10px clamp(8px, 1.4vw, 16px) 12px;
    max-width: 1400px;
    margin: 0 auto;
  }
  /* Room for the replay bar (it says how tall it is). */
  .page.replay {
    height: calc(100dvh / var(--z, 1) - var(--dock, 108px) - 18px);
  }
  .page.popout {
    grid-template-rows: minmax(0, 1fr);
    padding: 8px;
  }
  header {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  h1 {
    margin: 0;
    font-size: 0.85rem;
  }
  .back {
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm, 6px);
    background: var(--panel-2);
    color: var(--text);
    font: inherit;
    font-size: 0.8rem;
    padding: 4px 10px;
    cursor: pointer;
  }
  .box {
    min-height: 0;
  }
</style>
