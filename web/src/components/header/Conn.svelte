<script lang="ts">
  import { pop, QUICK } from "../../lib/motion";
  import type { Snippet } from "svelte";
  import { t } from "../../lib/lang/lang.svelte";

  // Live, Replay, Log only, Connecting, Offline: the page's connection, in the top bar. A short word,
  // last in the bar and only as wide as it is (decision 312.1), so no empty space is kept at the bar's end
  // (the buttons before it move over when the word changes); the details are in its title. With `details` (the cockpit, decision 278.1) it's a button that opens them in
  // a small panel under it: the game's connection and the server. Esc or a click outside
  // closes it.
  let {
    state: kind,
    label,
    title = "",
    details,
  }: {
    state: "live" | "replay" | "log" | "waiting" | "off";
    label: string;
    title?: string;
    details?: Snippet;
  } = $props();

  let open = $state(false);
  let box: HTMLElement | undefined = $state();
  let btn: HTMLButtonElement | undefined = $state();
  function outside(e: PointerEvent) {
    if (open && box && !box.contains(e.target as Node)) open = false;
  }
  function onKey(e: KeyboardEvent) {
    if (!open || e.key !== "Escape") return;
    open = false;
    btn?.focus();
    e.stopPropagation(); // Esc here doesn't also leave the fleet view
  }
</script>

<svelte:document onpointerdown={outside} />
<svelte:window onkeydown={onKey} />

{#if details}
  <span class="conn {kind} has-details" role="status" bind:this={box}>
    <button
      type="button"
      class="open tap"
      class:on={open}
      bind:this={btn}
      aria-haspopup="dialog"
      aria-expanded={open}
      {title}
      onclick={() => (open = !open)}
      ><span class="dot"></span>{label}<svg class="caret" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" /></svg></button
    >
    {#if open}
      <div class="panel" transition:pop={{ from: "top", duration: QUICK }} role="dialog" aria-label={t("conn.label")}>{@render details()}</div>
    {/if}
  </span>
{:else}
  <span class="conn {kind}" {title} role="status"><span class="dot"></span>{label}</span>
{/if}

<style>
  .conn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    flex: none;
    font-size: 0.8rem;
    font-weight: 600;
    white-space: nowrap;
    color: var(--warn);
  }
  .conn.has-details {
    position: relative;
  }
  .conn.off {
    color: var(--bad);
  }
  .live,
  .replay {
    color: var(--good);
  }
  .live .dot {
    box-shadow: 0 0 10px var(--good);
    animation: pulse var(--alive) ease-in-out infinite;
  }
  .open {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    margin: -4px -7px;
    padding: 4px 7px;
    border: 0;
    border-radius: var(--radius-sm);
    background: none;
    color: inherit;
    font: inherit;
    cursor: pointer;
  }
  .open.on {
    background: var(--bg-2);
    outline: 1px solid var(--line-2);
  }
  .open:focus-visible {
    outline: 2px solid var(--accent);
  }
  .caret {
    width: 10px;
    height: 10px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.6;
    opacity: 0.7;
  }
  /* The panel: the pick lists' look (header/PickList.svelte). */
  .panel {
    position: absolute;
    top: calc(100% + 10px);
    right: -6px;
    z-index: 30;
    width: 290px;
    max-width: calc(100vw / var(--z, 1) - 24px);
    padding: 6px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: var(--panel-2);
    box-shadow: 0 14px 40px -10px color-mix(in srgb, var(--shadow) 80%, transparent);
    font-size: 0.8rem; /* its own: the phone's dot sets the word's to 0 */
    font-weight: 400;
    color: var(--text);
    white-space: normal;
    cursor: auto;
    /* Holo's panels are see-through; a panel over the page can't be. */
    --holo-fill: var(--bg);
  }
</style>
