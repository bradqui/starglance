<script lang="ts">
  // One item or ship: every shop that sells it, then every place that rents it, nearest
  // first, each price with its age (decision 287.3).
  import { age, groupOffers, price, whereabouts, type FinderItem, type Offer, type Way } from "../../../lib/finder.svelte";

  let {
    item,
    failed,
    now,
    patch,
    back,
    onclose,
  }: {
    item: FinderItem | null;
    failed: string;
    now: number;
    /** The live version ("5.0"). */
    patch: string | null;
    /** It has the page to itself: closing goes back to the results. */
    back: boolean;
    onclose: () => void;
  } = $props();

  const WAYS: { way: Way; title: string }[] = [
    { way: "buy", title: "Buy" },
    { way: "rent", title: "Rent, per day" },
  ];
  const best = (way: Way) =>
    (item?.offers ?? []).filter((o) => o.way === way).reduce<Offer | null>((a, o) => (!a || o.price < a.price ? o : a), null);
</script>

<div class="top">
  {#if back}
    <button type="button" class="set-btn" onclick={onclose}>Back to the results</button>
  {:else}
    <button type="button" class="set-btn small close" title="Close (Esc)" aria-label="Close" onclick={onclose}>
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" /></svg>
    </button>
  {/if}
</div>
{#if failed}
  <p class="set-alert warn">{failed}</p>
{:else if item}
  <header>
    <p class="sub">{item.section}{item.category !== item.section ? `, ${item.category.toLowerCase()}` : ""}</p>
    <h2 class="display">{item.name}</h2>
    {#if item.maker || item.note}<p class="sub">{[item.maker, item.note].filter(Boolean).join(" · ")}</p>{/if}
  </header>
  {#each WAYS as { way, title } (way)}
    {@const groups = groupOffers(item.offers, way)}
    {@const low = best(way)}
    {#if groups.length}
      <section class="way">
        <h3>{title}</h3>
        {#each groups as g (g.name)}
          <h4 class="label">{g.name}</h4>
          <ul>
            {#each g.offers as o, i (i)}
              <li>
                <span class="at"><b>{o.shop}</b><span class="sub">{whereabouts(o, true)}</span></span>
                <span class="cost">
                  <span class="price num">{price(o.price)}</span>
                  <span class="sub num" class:warn={o.old}>{age(o.t, now)}{o.old ? ", old" : ""}{patch && o.before ? `, before ${patch}` : ""}</span>
                </span>
                {#if low && low.price === o.price && item.offers.filter((x) => x.way === way).length > 1}<span class="chip on low">Lowest</span>{/if}
              </li>
            {/each}
          </ul>
        {/each}
      </section>
    {/if}
  {/each}
  <p class="foot">Prices are in aUEC, with when a player last reported them. The shop in the game may differ{patch && item.offers.some((o) => o.before) ? `, most of all where the price is from before ${patch}` : ""}.</p>
{:else}
  <p class="foot">Looking it up…</p>
{/if}

<style>
  .top {
    display: flex;
    justify-content: flex-end;
    margin-bottom: 8px;
  }
  .top:has(.close) {
    margin-bottom: -10px;
  }
  .top > :global(.set-btn:not(.close)) {
    margin-right: auto;
  }
  header {
    margin: 0 0 12px;
  }
  h2 {
    margin: 2px 0;
    font-size: 1.25rem;
    overflow-wrap: anywhere;
  }
  h3 {
    margin: 14px 0 4px;
    font-size: 0.95rem;
  }
  h4 {
    margin: 10px 0 2px;
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  li {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 2px 12px;
    padding: 7px 0;
    border-bottom: 1px solid var(--line);
  }
  .at,
  .cost {
    display: flex;
    flex-direction: column;
    gap: 1px;
    min-width: 0;
  }
  .at b {
    font-size: 0.86rem;
    font-weight: 600;
  }
  .cost {
    align-items: flex-end;
  }
  .price {
    font-family: var(--font-display);
    font-weight: var(--display-weight);
  }
  .low {
    grid-column: 1;
    justify-self: start;
  }
  .sub,
  .foot {
    margin: 0;
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .sub.warn {
    color: var(--warn);
  }
  .foot {
    margin-top: 12px;
  }
</style>
