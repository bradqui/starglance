<script lang="ts">
  // One faction's kind of work as a row: your rank and how far the next one is, or what your
  // contracts gave. In Reputation, and where Everything has it.
  import { age } from "../../../lib/finder.svelte";
  import { count, signed, toNext, way, type Gained } from "../../../lib/reputation";

  let { x, now, on, onpick }: { x: Gained; now: number; on: boolean; onpick: () => void } = $props();
  const at = $derived(x.standing);
  const part = $derived(at && x.ranks ? way(x.ranks, at) : null);
  const ago = (t: number) => (age(t, now) === "today" ? "today" : `${age(t, now)} ago`);
</script>

<button type="button" class="item" data-row={x.id} class:on aria-pressed={on} onclick={onpick}>
  <span class="what"><span class="name">{x.by}</span><span class="sub">{[x.work, x.contracts.length ? ago(x.contracts[0].t) : ""].filter(Boolean).join(" · ")}</span></span>
  <span class="cost">
    {#if at && x.ranks}
      <span class="name">{x.ranks[at.rank].name}</span><span class="sub num" class:late={at.should !== null}>{toNext(x.ranks, at)}</span>
    {:else if x.contracts.length}
      <span class="price num">{signed(x.gained)}</span><span class="sub num">{x.shared ? `${count(x.shared)} shared` : "Rank not set"}</span>
    {/if}
  </span>
  {#if part !== null}<span class="way" aria-hidden="true"><i style:width="{part * 100}%"></i></span>{/if}
</button>

<style>
  .way {
    grid-column: 1 / -1;
    height: 4px;
    border-radius: 2px;
    background: var(--line);
    overflow: hidden;
  }
  .way i {
    display: block;
    height: 100%;
    background: var(--accent);
  }
</style>
