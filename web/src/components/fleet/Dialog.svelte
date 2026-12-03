<script lang="ts">
  import type { Snippet } from "svelte";

  let {
    title,
    wide = false,
    inline = false,
    onClose,
    guard,
    footer,
    children,
  }: {
    title: string;
    wide?: boolean;
    /** On the Fleet settings page: a section of the page, not a pop-up (no scrim, no ×). */
    inline?: boolean;
    onClose: () => void;
    /** Asked before Esc, the × or a click outside closes it: false keeps it open (a form
     * with changes asks first, rather than losing them). */
    guard?: () => boolean;
    /** The dialog's buttons: a bar that stays at the bottom while the body scrolls. */
    footer?: Snippet;
    children: Snippet;
  } = $props();

  function close() {
    if (!guard || guard()) onClose();
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape" && !inline) close();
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
  <div class="scrim" onclick={close} role="presentation"></div>
  <div class="dialog panel-frame" class:wide class:footed={!!footer} role="dialog" aria-modal="true" aria-label={title}>
    <header>
      <h2>{title}</h2>
      <button class="x tap" style:--tap-x="10px" onclick={close} aria-label="Close">×</button>
    </header>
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
  .dialog.footed {
    grid-template-rows: auto minmax(0, 1fr) auto;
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
    .body :global(:is(.btn, .set-btn)),
    .foot :global(.set-btn) {
      position: relative;
    }
    .body :global(:is(.btn, .set-btn))::after,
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
  /* Shared bits for the dialogs' content (settings built from components/settings/ have
     their own: settings.css) */
  .body :global(section:where(:not(.set-group)) + section:where(:not(.set-group))) {
    margin-top: 16px;
  }
  .body :global(h3:where(:not(.set-title))) {
    margin: 0 0 6px;
    font-size: 0.66rem;
    font-weight: 800;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--text-3);
  }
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
  .body :global(.btn) {
    border: 1px solid var(--line-2);
    background: var(--bg-2);
    border-radius: var(--radius-sm);
    padding: 4px 10px;
    font-size: 0.8rem;
    cursor: pointer;
    white-space: nowrap;
  }
  @media (hover: hover) {
    .body :global(.btn:hover) {
      border-color: var(--accent);
    }
  }
  .body :global(.btn.primary) {
    background: var(--accent);
    border-color: var(--accent);
    color: var(--bg);
    font-weight: 800;
  }
  .body :global(.btn:disabled) {
    opacity: 0.4;
    cursor: default;
    border-color: var(--line-2);
  }
  @media (hover: hover) {
    .body :global(.btn.danger:hover) {
      border-color: var(--bad);
      color: var(--bad);
    }
  }
  .body :global(input[type="text"]:where(:not(.set-input))),
  .body :global(input[type="password"]:where(:not(.set-input))),
  .body :global(select:where(:not(.set-select))) {
    padding: 5px 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    font-size: 0.85rem;
    min-width: 0;
  }
  .body :global(.row) {
    display: flex;
    gap: 6px;
    align-items: center;
    flex-wrap: wrap;
  }
  .body :global(.list) {
    display: grid;
    gap: 3px;
  }
  .body :global(.item) {
    display: flex;
    align-items: center;
    gap: 9px;
    padding: 6px 9px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    font-size: 0.85rem;
  }
  .body :global(.item .grow) {
    flex: 1;
    min-width: 0;
  }
  .body :global(.item small) {
    color: var(--text-3);
    font-size: 0.76rem;
  }
  .body :global(.error) {
    color: var(--bad);
    font-size: 0.82rem;
  }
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
