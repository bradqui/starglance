<script lang="ts">
  import { pop, QUICK } from "../../lib/motion";
  import type { Snippet } from "svelte";

  // More actions in a list that opens under a button (settings.css .set-menu): what doesn't
  // fit a row, or what's used less. The items are <button role="menuitem">; each calls
  // `close` when it's done. Esc or a click outside closes it too.
  let {
    label = "More",
    small = false,
    children,
  }: {
    /** Read out, and the button's tooltip. */
    label?: string;
    small?: boolean;
    children: Snippet<[close: () => void]>;
  } = $props();

  let open = $state(false);
  let box: HTMLElement;
  const close = () => (open = false);

  function outside(e: PointerEvent) {
    if (open && !box.contains(e.target as Node)) open = false;
  }
  function onKey(e: KeyboardEvent) {
    // Esc with an item's question open (Ask) closes only the question.
    if (open && e.key === "Escape" && !box.querySelector(".set-ask")) open = false;
  }
</script>

<svelte:document onpointerdown={outside} onkeydown={onKey} />

<div class="set-menu-box" bind:this={box}>
  <button type="button" class="set-btn" class:small aria-haspopup="menu" aria-expanded={open} aria-label={label} title={label} onclick={() => (open = !open)}>
    <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 8h.01 M8 8h.01 M12.5 8h.01" /></svg>
  </button>
  {#if open}
    <div class="set-menu" transition:pop={{ from: "top", origin: "100% 0", duration: QUICK }} role="menu" aria-label={label}>{@render children(close)}</div>
  {/if}
</div>
