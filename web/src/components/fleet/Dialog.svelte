<script lang="ts">
  import { dialog, fade, fold } from "../../lib/motion";
  import type { Snippet } from "svelte";
  import { t } from "../../lib/lang/lang.svelte";

  let {
    title,
    wide = false,
    inline = false,
    short = false,
    onClose,
    unsaved,
    footer,
    children,
  }: {
    title: string;
    wide?: boolean;
    /** On the Fleet settings page: a section of the page, not a pop-up (no scrim, no ×). */
    inline?: boolean;
    /** On a phone: only as tall as what's in it, the page still showing above. For a pick from
     * a list, under the thumb. */
    short?: boolean;
    onClose: () => void;
    /** Asked before Esc, the × or a click outside closes it: true (a form with changes not
     * yet saved) asks in the dialog first, rather than losing them. */
    unsaved?: () => boolean;
    /** The dialog's buttons: a bar that stays at the bottom while the body scrolls. */
    footer?: Snippet;
    children: Snippet;
  } = $props();

  // Closing with changes not saved: asked in the dialog, never with the browser's confirm().
  let leaving = $state(false);
  let keepBtn: HTMLButtonElement | undefined = $state();
  function close() {
    if (unsaved?.()) {
      leaving = true;
      return;
    }
    onClose();
  }
  $effect(() => {
    if (leaving) keepBtn?.focus();
  });

  function onKey(e: KeyboardEvent) {
    if (e.key !== "Escape" || inline) return;
    if (leaving) leaving = false;
    else close();
  }
</script>

<svelte:window onkeydown={onKey} />

{#if inline}
  <section class="dialog inline panel-frame" aria-label={title}>
    <header><h2>{title}</h2></header>
    <div class="body">{@render children()}</div>
    {#if footer}<footer class="foot">{@render footer()}</footer>{/if}
  </section>
{:else}
  <div class="scrim" transition:fade|global onclick={close} role="presentation"></div>
  <div class="dialog panel-frame" transition:dialog|global class:wide class:short class:footed={!!footer} class:leaving role="dialog" aria-modal="true" aria-label={title}>
    <header>
      <h2>{title}</h2>
      <button class="x tap" style:--tap-x="10px" onclick={close} aria-label={t("dialog.close")}>×</button>
    </header>
    {#if leaving}
      <div class="unsaved set-alert warn" transition:fold role="alertdialog" aria-label={t("dialog.unsaved.label")}>
        <span>{t("dialog.unsaved.text")}</span>
        <button type="button" class="set-btn danger" onclick={onClose}>{t("dialog.unsaved.discard")}</button>
        <button type="button" class="set-btn" bind:this={keepBtn} onclick={() => (leaving = false)}>{t("dialog.unsaved.keep")}</button>
      </div>
    {/if}
    <div class="body">{@render children()}</div>
    {#if footer}<footer class="foot">{@render footer()}</footer>{/if}
  </div>
{/if}

<style>
  .scrim {
    position: fixed;
    inset: 0;
    background: var(--scrim);
    z-index: 30;
  }
  .dialog {
    position: fixed;
    z-index: 31;
    top: calc(8vh / var(--z, 1) + var(--safe-top));
    top: calc(8dvh / var(--z, 1) + var(--safe-top));
    left: 50%;
    transform: translateX(-50%);
    width: min(520px, calc(calc(100vw / var(--z, 1)) - 32px));
    /* dvh: the screen as it is now, with Safari's bars showing (vh assumes they're gone) */
    max-height: calc(84vh / var(--z, 1) - var(--safe-top) - var(--safe-bottom));
    max-height: calc(84dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom));
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: var(--panel-2);
    /* Holo's panels are see-through; a pop-up over the dashboard can't be. */
    --holo-fill: var(--bg);
  }
  /* The phone layout (spec decision 67): a sheet covering the screen, its buttons at the
     bottom above the home indicator. */
  :global(html.phone) .dialog:not(.inline) {
    inset: 0;
    transform: none;
    width: auto;
    max-height: none;
    border: 0;
    border-radius: 0;
    padding: var(--safe-top) var(--safe-right) var(--safe-bottom) var(--safe-left);
  }
  :global(html.phone) .dialog.short:not(.inline) {
    inset: auto 0 0;
    max-height: calc(92vh / var(--z, 1) - var(--safe-top));
    max-height: calc(92dvh / var(--z, 1) - var(--safe-top));
    border-top: 1px solid var(--line-2);
    padding-top: 0;
    /* The dimmed page is right behind it: Glass is less see-through here, to be read. */
    --glass-solid: 90%;
  }
  .dialog.footed {
    grid-template-rows: auto minmax(0, 1fr) auto;
  }
  .dialog.leaving {
    grid-template-rows: auto auto minmax(0, 1fr);
  }
  .dialog.leaving.footed {
    grid-template-rows: auto auto minmax(0, 1fr) auto;
  }
  .unsaved {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    margin: 10px 16px 0;
  }
  .unsaved span {
    flex: 1 1 auto;
  }
  .foot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding: 10px 16px;
    border-top: 1px solid var(--line);
  }
  .dialog.inline .foot {
    position: sticky;
    bottom: 0;
    background: var(--panel-2);
  }
  .dialog.wide {
    width: min(860px, calc(calc(100vw / var(--z, 1)) - 32px));
  }
  .dialog.inline {
    position: static;
    transform: none;
    width: auto;
    max-height: none;
    z-index: auto;
  }
  .dialog.inline .body {
    overflow: visible;
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px 8px;
    border-bottom: 1px solid var(--line);
  }
  h2 {
    margin: 0;
    font-size: 1.05rem;
  }
  .x {
    border: 0;
    background: none;
    font-size: 1.4rem;
    line-height: 1;
    cursor: pointer;
    color: var(--text-2);
  }
  /* the buttons in the dialogs' rows: a bigger touch area on phones, as .tap does */
  @media (pointer: coarse) {
    .body :global(.set-btn),
    .foot :global(.set-btn) {
      position: relative;
    }
    .body :global(.set-btn)::after,
    .foot :global(.set-btn)::after {
      content: "";
      position: absolute;
      inset: -8px 0;
    }
  }
  .body {
    overflow-y: auto;
    padding: 12px 16px 16px;
  }
  /* Shared bits for the dialogs' content, which is built from the settings kit
     (components/settings/, settings.css) */
  .body :global(p:where(:not(.set-note, .set-alert))) {
    color: var(--text-2);
    font-size: 0.85rem;
    margin: 0 0 8px;
  }
  .body :global(code) {
    font-family: var(--mono);
    font-size: 0.82em;
    background: var(--bg-2);
    border: 1px solid var(--line);
    padding: 0 4px;
    border-radius: var(--radius-sm);
    overflow-wrap: anywhere;
  }
  /* A key or link shown once, to copy */
  .body :global(.secret) {
    display: flex;
    gap: 6px;
    align-items: center;
    padding: 8px 10px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--accent) 8%, var(--bg-2));
  }
  .body :global(.secret code) {
    flex: 1;
    border: 0;
    background: none;
    font-size: 0.85rem;
    color: var(--text);
  }
</style>
