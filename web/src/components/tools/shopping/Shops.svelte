<script lang="ts">
  // The shops to pick one from, for a line or a material: the nearest few, until the rest are
  // asked for, and always the one that's picked.
  import { groupOffers, NEAREST, price, shopsFor, trust, whereabouts, type Offer, type Way } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { lists } from "../../../lib/lists.svelte";

  let {
    key,
    offers,
    each = false,
    way,
    picked,
    now,
    disabled,
    onpick,
  }: { /** Whose shops: another one starts with the nearest again. */ key: string; offers: Offer[]; /** It can be had by the SCU too, so a price for one says so. */ each?: boolean; way: Way; picked: number | undefined; now: number; disabled: boolean; onpick: (o: Offer) => void } = $props();

  let opened = $state<string | null>(null);
  const all = $derived(opened === key);
  const list = $derived(shopsFor(offers, way, all));
  const mine = $derived(offers.find((o) => o.way === way && o.at === picked));
  const shown = $derived(mine && !list.shown.includes(mine) ? [...list.shown, mine] : list.shown);
</script>

{#each groupOffers(shown, way) as g (g.key)}
  <p class="ring">{g.name}</p>
  {#each g.offers as o (o.at)}
    <button type="button" class="pickway" aria-pressed={picked === o.at} {disabled} onclick={() => picked !== o.at && onpick(o)}>
      <span class="at"><b>{o.shop}</b><span class="sub">{o.box && o.box > 1 ? t("req.shops.boxes", { where: whereabouts(o, true), box: String(o.box) }) : whereabouts(o, true)}</span></span>
      <span class="cost"><span class="price num">{price(o.price)}</span>{#if o.box || each}<span class="sub">{o.box ? t("market.scu.per") : t("market.each")}</span>{/if}<span class="sub num" class:late={o.old}>{trust(o, lists.state?.patch, now)}</span></span>
    </button>
  {/each}
{/each}
{#if list.more}
  <button type="button" class="set-btn rest" onclick={() => (opened = key)}>{t("req.shops.more", { n: list.more })}</button>
{:else if list.count > NEAREST}
  <button type="button" class="set-btn rest" onclick={() => (opened = null)}>{t("req.shops.nearest", { n: String(NEAREST) })}</button>
{/if}

<style>
  .ring {
    margin: 6px 0 2px;
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .rest {
    margin: 8px 0 4px;
  }
</style>
