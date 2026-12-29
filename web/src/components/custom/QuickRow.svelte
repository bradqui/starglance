<script lang="ts">
  import { slides } from "../../lib/motion";
  import { AUTO, type CustomLayout } from "../../lib/custom/model";
  import { t } from "../../lib/lang/lang.svelte";

  // The player's layouts, one tap each (issue 249): in the top bar, or on a bar of its own
  // under it. Auto, first, shows the one for what you're doing.
  let {
    list,
    auto = false,
    picked,
    showing,
    own = false,
    onPick,
  }: {
    list: CustomLayout[];
    /** Offer Auto: some of them say when they show. */
    auto?: boolean;
    /** The layout picked, or "auto". */
    picked: string;
    /** The one on show. */
    showing: string | null;
    /** On its own bar, under the top bar. */
    own?: boolean;
    onPick: (id: string) => void;
  } = $props();
  const isAuto = $derived(auto && picked === AUTO);
</script>

<div class="quick" class:own use:slides={isAuto || showing} role="radiogroup" aria-label={t("custom.quick.label")}>
  {#if auto}
    <button type="button" role="radio" class="tap" class:on={isAuto} aria-checked={isAuto} title={t("custom.auto.about")} onclick={() => onPick(AUTO)}>{t("style.auto.name")}</button>
  {/if}
  {#each list as l (l.id)}
    <button
      type="button"
      role="radio"
      class="tap"
      class:on={!isAuto && showing === l.id}
      class:now={isAuto && showing === l.id}
      aria-checked={!isAuto && showing === l.id}
      title={l.name}
      onclick={() => onPick(l.id)}>{l.name}</button
    >
  {/each}
</div>

<style>
  .quick {
    display: inline-flex;
    flex: none;
    min-width: 0;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip);
    background: var(--bg-2);
    overflow: hidden;
  }
  button {
    position: relative;
    z-index: 1;
    height: 24px;
    max-width: 18ch;
    padding: 0 10px;
    border: 0;
    border-left: 1px solid var(--line);
    background: none;
    color: var(--text-2);
    font: inherit;
    font-size: 0.76rem;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    cursor: pointer;
    --tap-x: 0px;
    transition:
      color var(--quick),
      background-color var(--quick);
  }
  button:first-child {
    border-left: 0;
  }
  button.on {
    z-index: 0;
    color: var(--text);
  }
  /* (slides over from the last pick: lib/motion.ts, `slides`) */
  button.on::before {
    content: "";
    position: absolute;
    inset: 0 0 0 -1px;
    z-index: -1;
    transform-origin: 0 0;
    background: color-mix(in srgb, var(--accent) 22%, var(--bg-2));
  }
  /* Auto's pick of the moment: marked, without the look of a pick of yours. */
  button.now {
    color: var(--accent);
    box-shadow: inset 0 -2px 0 var(--accent);
  }
  @media (hover: hover) {
    button:not(.on):hover {
      background: color-mix(in srgb, var(--accent) 10%, var(--bg-2));
      color: var(--text);
    }
  }
  button:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  /* Its own bar: the width of the page, scrolling sideways when there are many. */
  .own {
    display: flex;
    overflow-x: auto;
    scrollbar-width: none;
    border-radius: var(--radius-sm);
  }
  .own button {
    flex: 1 0 auto;
    height: 28px;
  }
  @media (pointer: coarse) {
    .own button {
      height: 44px;
      padding: 0 16px;
    }
  }
</style>
