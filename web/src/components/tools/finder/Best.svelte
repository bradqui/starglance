<script lang="ts">
  // What an item's prices come down to (decision 287.8): the nearest and the cheapest, one
  // when they're the same, and only the cheapest when nobody knows where you are.
  import { best, price, RINGS, trust, whereabouts, type Offer } from "../../../lib/finder.svelte";

  let { offers, patch, now }: { offers: Offer[]; patch: string | null | undefined; now: number } = $props();
  const sum = $derived(best(offers));
  const shown = $derived.by((): { label: string; o: Offer }[] => {
    if (!sum) return [];
    const { near, low } = sum;
    if (near && near.price > low.price)
      return [
        { label: "Nearest", o: near },
        { label: "Cheapest", o: low },
      ];
    return [{ label: near ? "Nearest and cheapest" : "Cheapest", o: near ?? low }];
  });
</script>

{#if sum}
  <div class="sum">
    {#each shown as s (s.label)}
      <div>
        <span class="label">{s.label}</span>
        <span><b class="price num">{price(s.o.price)}</b>{#if sum.way === "rent"}<span class="sub"> a day</span>{/if}</span>
        <span class="sub">{s.o.shop}, {whereabouts(s.o)}</span>
        <span class="sub num" class:late={s.o.old}>{s.o.ring === null ? "" : `${RINGS[s.o.ring]} · `}{trust(s.o, patch, now)}</span>
      </div>
    {/each}
  </div>
{/if}

<style>
  .sum {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 170px), 1fr));
    gap: 10px 14px;
    margin-bottom: 12px;
    padding: 10px 12px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: var(--panel-2);
  }
  .sum > div {
    display: flex;
    flex-direction: column;
    gap: 1px;
    min-width: 0;
  }
  .sum .price {
    font-size: 1.1rem;
  }
</style>
