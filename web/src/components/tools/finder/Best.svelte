<script lang="ts">
  // What an item's prices come down to (decision 287.8): the nearest and the cheapest, one
  // when they're the same, and only the cheapest when nobody knows where you are. Of what shops
  // pay, the highest in place of the cheapest (532.1).
  import { best, price, ringName, trust, whereabouts, type Offer } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import T from "../../T.svelte";

  let { offers, each = false, patch, now }: { /** All for one of it, or all by the SCU. */ offers: Offer[]; /** It can be had both ways, so a price for one says so. */ each?: boolean; patch: string | null | undefined; now: number } = $props();
  const sum = $derived(best(offers));
  /** Each one's label is `market.best.<id>`. */
  const shown = $derived.by((): { id: "near" | "low" | "both" | "high" | "both_high"; o: Offer }[] => {
    if (!sum) return [];
    const { near, top, way } = sum;
    const sell = way === "sell";
    if (near && near.price !== top.price)
      return [
        { id: "near", o: near },
        { id: sell ? "high" : "low", o: top },
      ];
    return [{ id: sell ? (near ? "both_high" : "high") : near ? "both" : "low", o: near ?? top }];
  });
</script>

{#if sum}
  <div class="sum">
    {#each shown as s (s.id)}
      <div>
        <span class="label">{t(`market.best.${s.id}`)}</span>
        <span>
          {#if sum.way === "rent"}
            <T id="market.best.rent" values={{ price: price(s.o.price) }}>
              {#snippet b(words: string)}<b class="price num">{words}</b>{/snippet}
              {#snippet day(words: string)}<span class="sub">{words}</span>{/snippet}
            </T>
          {:else}
            <b class="price num">{price(s.o.price)}</b>{#if s.o.box || each}&nbsp;<span class="sub">{s.o.box ? t("market.scu.per") : t("market.each")}</span>{/if}
          {/if}
        </span>
        <span class="sub">{t("market.offer.at", { shop: s.o.shop, where: whereabouts(s.o) })}</span>
        <span class="sub num" class:late={s.o.old}>{s.o.ring === null ? trust(s.o, patch, now) : t("market.best.where", { ring: ringName(s.o.ring), trust: trust(s.o, patch, now) })}</span>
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
