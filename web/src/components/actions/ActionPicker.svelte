<script lang="ts">
  import { dialog, fade } from "../../lib/motion";
  import { onMount } from "svelte";
  import { CONTEXTS, ICONS, iconFor, noList, search, shortName, shownCategory, shownLabel, type CatalogAction, type Context } from "../../lib/actions/info";
  import { actionsStore as store } from "../../lib/actions/store.svelte";
  import Toggle from "../settings/Toggle.svelte";

  // Pick the action a button sends: search in plain words ("gear", "flares", "talk"), filter
  // by where you'd use it, see each one's key from your bindings, or why it can't be pressed.
  let {
    current = null,
    title = "Pick an action",
    onPick,
    onClose,
  }: {
    current?: string | null;
    title?: string;
    onPick: (name: string) => void;
    onClose: () => void;
  } = $props();

  let query = $state("");
  let context = $state<Context>("all");
  let onlyPressable = $state(false);
  let input: HTMLInputElement | undefined = $state();
  onMount(() => {
    input?.focus();
    void store.refreshCatalog();
  });

  const all = $derived(store.catalog?.actions ?? []);
  const found = $derived(
    search(all, query, context).filter((a) => !onlyPressable || a.pressable),
  );
  const shown = $derived(found.slice(0, 200));
  const report = $derived(store.catalog?.report ?? null);

  function why(a: CatalogAction): string {
    if (a.api) return "Through the game";
    if (a.pressable) return a.keys ?? "";
    if (a.why === "stick") return "Only on a stick";
    if (a.why === "mouse") return "Only on the mouse";
    if (a.why === "unpressable") return `Can't send ${a.keys}`;
    return "No key bound";
  }
  function keydown(e: KeyboardEvent) {
    if (e.key === "Escape") {
      e.stopPropagation(); // the editor under it stays open
      onClose();
    }
    if (e.key === "Enter" && shown[0]) onPick(shown[0].name);
  }
</script>

<div class="scrim" transition:fade role="presentation" onclick={onClose}></div>
<div class="picker panel-frame" transition:dialog role="dialog" aria-modal="true" aria-label={title} tabindex="-1" onkeydown={keydown}>
  <header>
    <h2 class="label">{title}</h2>
    <button type="button" class="close" aria-label="Close" onclick={onClose}>✕</button>
  </header>
  <input
    bind:this={input}
    bind:value={query}
    class="q"
    type="search"
    placeholder="Search for gear, flares, talk, quantum…"
    aria-label="Search actions"
  />
  <div class="filters">
    {#each CONTEXTS as c (c.id)}
      <button type="button" class="chip" class:on={context === c.id} onclick={() => (context = c.id)}>{c.name}</button>
    {/each}
  </div>
  {#if report}
    {@const r = report}
    <div class="set-card">
      <Toggle label="Only ones I can use" bind:checked={onlyPressable}>
        {#snippet hint()}
          {r.pressable} of {r.total} can be used{#if r.api}: {r.api} through the game itself, the rest{/if} with your key bindings{#if r.stick}{` · ${r.stick} only on a stick`}{/if}{#if r.mouse}{` · ${r.mouse} only on the mouse`}{/if}.
          Bind a keyboard key in the game's Controls options to use the rest.
        {/snippet}
      </Toggle>
    </div>
  {/if}
  <ul class="list">
    {#each shown as a (a.name)}
      <li>
        <button type="button" class="row" class:current={a.name === current} class:dim={!a.pressable} onclick={() => onPick(a.name)}>
          <svg class="ic" viewBox="0 0 16 16" aria-hidden="true"><path d={ICONS[iconFor(a.name)]} /></svg>
          <span class="names">
            <b>{shortName(a.name, a.label, 60)}</b>
            <small>{shownLabel(a)} · {shownCategory(a)}</small>
          </span>
          <span class="key" class:none={!a.pressable}>{why(a)}</span>
        </button>
      </li>
    {:else}
      <li class="empty">{noList(store.catalog)?.note ?? (store.catalog ? "Nothing matches." : "Loading your bindings…")}</li>
    {/each}
  </ul>
  {#if found.length > shown.length}<p class="more">There are {found.length - shown.length} more. Search to narrow them down.</p>{/if}
</div>

<style>
  .scrim {
    position: fixed;
    inset: 0;
    z-index: 60;
    background: var(--scrim);
  }
  .picker {
    position: fixed;
    z-index: 61;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    width: min(640px, calc(100vw / var(--z, 1) - 24px));
    height: min(720px, calc(100dvh / var(--z, 1) - 24px));
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding: 14px;
    background: var(--panel);
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    box-shadow: 0 20px 60px var(--scrim);
  }
  /* The phone layout (spec decision 67): the whole screen. */
  :global(html.phone) .picker {
    inset: 0;
    transform: none;
    width: auto;
    height: auto;
    border: 0;
    border-radius: 0;
    padding: calc(12px + var(--safe-top)) calc(12px + var(--safe-right)) calc(12px + var(--safe-bottom)) calc(12px + var(--safe-left));
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  h2 {
    margin: 0;
    font-size: 0.8rem;
  }
  .close {
    border: 0;
    background: none;
    color: var(--text-3);
    font-size: 1rem;
    cursor: pointer;
  }
  .q {
    width: 100%;
    padding: 9px 12px;
    font: inherit;
    font-size: 0.95rem;
    color: var(--text);
    background: var(--bg-2);
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm, 6px);
  }
  .filters {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .filters .chip {
    cursor: pointer;
  }
  .list {
    list-style: none;
    margin: 0;
    padding: 0;
    overflow: auto;
    flex: 1;
    min-height: 0;
    display: grid;
    align-content: start;
    gap: 2px;
  }
  .row {
    width: 100%;
    display: grid;
    grid-template-columns: 22px minmax(0, 1fr) auto;
    align-items: center;
    gap: 10px;
    padding: 7px 8px;
    border: 1px solid transparent;
    border-radius: var(--radius-sm, 6px);
    background: none;
    color: var(--text);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .row:hover,
  .row:focus-visible {
    background: var(--bg-2);
    border-color: var(--line);
  }
  .row.current {
    border-color: var(--accent);
  }
  .row.dim .names b {
    color: var(--text-2);
  }
  .ic {
    width: 18px;
    height: 18px;
    fill: none;
    stroke: var(--accent);
    stroke-width: 1.4;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .names {
    display: grid;
    min-width: 0;
  }
  .names b {
    font-weight: 600;
    font-size: 0.88rem;
  }
  .names small {
    color: var(--text-3);
    font-size: 0.72rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .key {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--text-2);
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip, 4px);
    padding: 1px 6px;
    white-space: nowrap;
  }
  .key.none {
    font-family: inherit;
    color: var(--text-3);
    border-style: dashed;
  }
  .empty,
  .more {
    color: var(--text-3);
    font-size: 0.8rem;
    padding: 8px;
    margin: 0;
  }
</style>
