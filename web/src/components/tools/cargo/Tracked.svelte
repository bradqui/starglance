<script lang="ts">
  // What goes in the Ledger by itself when you buy it (decision 408.2): a switch for each kind,
  // with the items that aren't as their kind is. It's about later purchases only. Below them, what
  // happens when a list wants one, and when you sell one (410.3).
  import { aboutKind, exceptions, nameOf, type BoughtState, type Own } from "../../../lib/bought";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import Seg from "../../settings/Seg.svelte";
  import TrackSwitch from "./TrackSwitch.svelte";

  let { s, writes, onclose }: { s: BoughtState; writes: boolean; onclose: () => void } = $props();

  const unnamed = $derived(exceptions(s, null));
  let lists = $derived(s.lists);
  async function forLists(how: "count" | "ask") {
    if (how !== s.lists && (await changeCargo({ action: "for_lists", how })) === undefined) lists = s.lists;
  }
</script>

{#snippet own(rows: Own[])}
  <div class="own">
    {#each rows as o (o.item)}
      <button type="button" class="set-btn small" disabled={!writes || cargo.busy} aria-label="{o.on ? 'But track' : 'But not'} {nameOf(o)}: remove this exception" title="Remove this exception" onclick={() => void changeCargo({ action: "track", item: o.item, on: null })}>
        <span>{o.on ? "But track" : "But not"} {nameOf(o)}</span>{#if writes}<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" /></svg>{/if}
      </button>
    {/each}
  </div>
{/snippet}

<div class="head">
  <div class="row">
    <h2 class="title">What's tracked</h2>
    <button type="button" class="set-btn small" onclick={onclose}>Back to Bought</button>
  </div>
  <p class="note">What's switched on goes in the Ledger when you buy it. Everything you buy is in Bought, on or off. A change counts from the next purchase: what you bought before stays as it is.</p>
</div>
<div class="list kinds">
  {#each s.kinds as k (k.id)}
    {@const but = exceptions(s, k.id)}
    <div class="kind">
      <TrackSwitch label={k.label} hint={aboutKind(k)} on={k.on} {writes} body={(on) => ({ action: "track_kind", kind: k.id, on })} />
      {#if but.length}{@render own(but)}{/if}
    </div>
  {/each}
  {#if unnamed.length}
    <div class="kind"><h3>Kind not known</h3>{@render own(unnamed)}</div>
  {/if}
  {#if s.sales}
    <div class="kind">
      <h3>When you sell an item</h3>
      <TrackSwitch label="Record the sale without asking" hint="It still asks when it can't tell which one went: you have it in more than one place, it's fitted to a ship, or a list counts on it. Commodities always ask, because the game never says that sale went through." on={s.sales === "auto"} {writes} body={(on) => ({ action: "for_sales", how: on ? "auto" : "ask" })} />
    </div>
  {/if}
  <div class="kind last">
    <h3>When a list wants what you bought</h3>
    <Seg options={[{ id: "count", label: "Count it" }, { id: "ask", label: "Ask me" }]} bind:value={lists} label="When a list wants what you bought" disabled={!writes || cargo.busy} onchange={(v) => void forLists(v)} />
  </div>
</div>

<style>
  /* Down one column, then the next: the kinds are in an order. */
  .list.kinds {
    display: block;
    columns: 2 320px;
    column-gap: 28px;
    padding: 0 8px 12px;
  }
  .kind {
    break-inside: avoid;
    border-bottom: 1px solid var(--line);
  }
  .last {
    border-bottom: 0;
    padding: 12px 0;
  }
  h3 {
    margin: 0 0 8px;
    font-size: 0.86rem;
  }
  .kind > h3:first-child {
    margin-top: 10px;
  }
  .own {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding: 0 0 10px;
  }
  .own .set-btn {
    max-width: 100%;
    white-space: normal;
    text-align: left;
  }
  .own span {
    overflow-wrap: anywhere;
  }
  .own svg {
    flex: none;
    width: 12px;
    height: 12px;
    stroke: currentColor;
    stroke-width: 1.8;
    fill: none;
  }
</style>
