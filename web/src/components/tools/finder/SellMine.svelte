<script lang="ts">
  // What you have, and the place that pays most for it (decision 535.1): in place of the Market's
  // results in Sell. The agent works it out from the Ledger and the lists on the PC.
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { price, trust, whereabouts, type Offer } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { categorySaid } from "../../../lib/sections";
  import { much } from "../../../lib/shopping.svelte";
  import { didSay } from "../../../lib/told";
  import { nameSaid } from "../../../lib/twins";
  import { askWorth, outletKey, sortedAt, type Owned, type Worth } from "../../../lib/worth";
  import SectionTile from "../SectionTile.svelte";

  let { part, rev, q, patch, now, picked, onpick }: { /** The Ledger's part: when it changes, this is asked again. */ part: unknown; /** And when this does: where you are, and the lists' age. */ rev: string; q: string; patch: string | null; now: number; picked: string | null; onpick: (id: string) => void } = $props();

  let worth = $state.raw<Worth | null>(null);
  let failed = $state.raw<Said | null>(null);
  $effect(() => {
    void [part, rev];
    let on = true;
    askWorth().then(
      (w) => on && ((worth = w), (failed = null)),
      (e: unknown) => on && (failed = sayOf(e)),
    );
    return () => (on = false);
  });

  /** "" for the best one, whichever that is by now. */
  let chosen = $state("");
  const best = $derived(worth?.places[0] ?? null);
  const place = $derived(worth?.places.find((p) => outletKey(p) === chosen) ?? best);
  const at = $derived(worth && sortedAt(worth, place, q));
  const per = (r: Owned) => (r.unit === "SCU" ? t("market.scu.per") : t("market.each"));
  const where = (r: Owned) => r.at.map((x, i) => didSay(r.at_told?.[i], x)()).join("; ");
  /** A place by its name, and its system where it isn't the one you're in. */
  const called = (p: { place: string; system: string }) => (worth?.near || !p.system ? p.place : `${p.place}, ${p.system}`);
</script>

{#snippet row(r: Owned, offer: Offer | null, sum: number | null)}
  <button type="button" class="item pictured" disabled={!r.id} aria-pressed={!!r.id && picked === r.id} data-id={r.id} onclick={() => r.id && onpick(r.id)}>
    <SectionTile section={r.section} />
    <span class="what">
      <span class="name">{nameSaid(r.name, categorySaid(r.section, r.category), r.twin)}</span>
      <span class="sub">{much(r.n, r.unit)} · {where(r)}</span>
      {#if offer && sum === null}<span class="sub">{t("market.have.top", { price: price(offer.price), where: whereabouts(offer) })}</span>{/if}
    </span>
    {#if offer && sum !== null}
      <span class="cost">
        <span class="price num">{price(sum)}</span>
        {#if r.n !== 1}<span class="sub num">{price(offer.price)} {per(r)}</span>{/if}
        <span class="sub num" class:late={offer.old}>{trust(offer, patch, now)}</span>
      </span>
    {/if}
  </button>
{/snippet}

{#if failed}<p class="set-alert warn">{failed()}</p>
{:else if !worth || !at}<p class="none">{t("market.item.looking")}</p>
{:else if !worth.rows.length}<p class="none">{t("market.have.empty")}</p>
{:else}
  {#if place}
    <div class="best">
      <span class="label">{place !== best ? t("market.have.place") : worth.near ? t("market.have.best_near") : t("market.have.best")}</span>
      <h3 class="display">{called(place)}</h3>
      <span class="price num">{t("market.have.total", { total: price(place.total) })}</span>
      {#if worth.places.length > 1}
        <select class="set-select" aria-label={t("market.have.place")} value={outletKey(place)} onchange={(e) => (chosen = e.currentTarget.value === outletKey(worth!.places[0]) ? "" : e.currentTarget.value)}>
          {#each worth.places as p (outletKey(p))}<option value={outletKey(p)}>{called(p)} · {price(p.total)}</option>{/each}
        </select>
      {/if}
    </div>
  {:else}<p class="none">{t("market.have.no_price")}</p>{/if}
  {#each at.here as x (x.row.key)}{@render row(x.row, x.offer, x.sum)}{/each}
  {#if at.elsewhere.length}
    <h4 class="label">{t("market.have.elsewhere")}</h4>
    {#each at.elsewhere as r (r.key)}{@render row(r, r.top, null)}{/each}
  {/if}
  {#if at.unlisted.length}
    <h4 class="label">{t("market.sell.none")}</h4>
    {#each at.unlisted as r (r.key)}{@render row(r, null, null)}{/each}
  {/if}
  <p class="foot">{t("market.have.foot")}</p>
{/if}

<style>
  .best {
    grid-column: 1 / -1;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 2px;
    margin-bottom: 8px;
    padding: 10px 12px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: var(--panel-2);
  }
  h3 {
    margin: 0;
    font-size: 1.1rem;
    overflow-wrap: anywhere;
  }
  .best .price {
    font-family: var(--font-display);
    font-weight: var(--display-weight);
  }
  .best select {
    max-width: 100%;
    margin-top: 6px;
  }
  h4 {
    grid-column: 1 / -1;
    margin: 14px 0 2px;
  }
  .item:disabled {
    cursor: default;
  }
  .late {
    color: var(--warn);
  }
  .foot {
    grid-column: 1 / -1;
    margin: 12px 0 0;
    color: var(--text-3);
    font-size: 0.78rem;
  }
</style>
