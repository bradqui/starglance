<script lang="ts">
  import { t } from "../../lib/lang/lang.svelte";
  import { fade, USUAL } from "../../lib/motion";
  import { phone } from "../../lib/phone.svelte";
  import type { Snapshot } from "../../lib/types";
  import ActionsDeck from "./ActionsDeck.svelte";

  // Actions on their own (#actions): the pop-out window beside the game, or a whole
  // screen. The tabs go to the bottom on a phone-sized screen, in thumb reach. In the phone
  // layout (spec decision 67) it's the Actions section: no back button (the sections' bar
  // is there), and upright the buttons flow in four columns across the screen (three on a
  // narrow one), scrolling down; on its side, the page's own grid fills the screen.
  let {
    snap,
    popout = false,
    replay = false,
    back,
    onBack,
  }: {
    snap: Snapshot | null;
    popout?: boolean;
    replay?: boolean;
    /** Where the back button goes (a ship on the fleet page); without one, the cockpit. */
    back?: string;
    onBack: () => void;
  } = $props();

  let w = $state(typeof window === "undefined" ? 1000 : innerWidth);
  // The app's pop-out never takes the keyboard (so the game keeps it): no editing there.
  const inAppPopout = new URLSearchParams(location.search).get("popout") === "app";
  const section = $derived(phone.on && !popout);
  const upright = $derived(section && !phone.sideways);
</script>

<svelte:window bind:innerWidth={w} />

<main class="page" in:fade={{ duration: USUAL }} class:popout class:replay class:section>
  {#if !popout && !section}
    <header>
      <button type="button" class="back" onclick={onBack}>◀ {back ?? t("view.cockpit.name")}</button>
      <h1 class="label">{t("panel.actions.title")}</h1>
    </header>
  {/if}
  <div class="box">
    <ActionsDeck
      {snap}
      fill
      tabs={w < 600 ? "bottom" : "top"}
      flow={upright ? { axis: "cols", n: w < 340 ? 3 : 4, stretch: true } : null}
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
  /* The phone layout's Actions section: above the sections' bar. */
  .page.section {
    height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom) - var(--phone-nav-h, 0px));
    grid-template-rows: minmax(0, 1fr);
    padding: 8px 10px;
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
    /* A row of page tabs wider than the screen scrolls by itself: it never widens the page. */
    min-width: 0;
  }
  /* Touch screens (spec decision 85): a finger's size. */
  @media (pointer: coarse) {
    .back {
      min-height: 44px;
    }
  }
</style>
