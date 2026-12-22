<script lang="ts">
  // The one result line, with a place of its own at the foot of the page: what the last
  // change did, with Undo, or why it couldn't be made.
  import { changeShopping, shopping } from "../../../lib/shopping.svelte";
  const said = $derived(shopping.said);
</script>

<div class="said" class:empty={!said} class:bad={said?.error} role="status">
  <span class="text">{said?.text ?? ""}</span>
  {#if said?.undo != null}
    <button type="button" class="set-btn small" disabled={shopping.busy} onclick={() => changeShopping({ action: "undo", rev: said.undo })}>Undo</button>
  {/if}
</div>

<style>
  .said {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 34px;
    box-sizing: border-box;
    padding: 4px 12px;
    border: 1px solid var(--line);
    border-left: 3px solid var(--good);
    border-radius: var(--radius-sm);
    background: var(--panel);
    font-size: 0.82rem;
    color: var(--text-2);
  }
  .said.empty {
    visibility: hidden;
  }
  .said.bad {
    border-left-color: var(--warn);
    color: var(--text);
  }
  .text {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  :global(html.phone) .said {
    position: sticky;
    bottom: calc(var(--phone-nav-h, 0px) + 8px);
    z-index: 2;
  }
  :global(html.phone) .said.empty {
    display: none;
  }
</style>
