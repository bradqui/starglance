<script lang="ts">
  // One item or ship: every shop that sells it, then every place that rents it, nearest
  // first, each price with its age (decision 287.3). The nearest few, until asked for the
  // rest (decision 287.6).
  import { groupOffers, NEAREST, price, shopsFor, trust, whereabouts, type FinderItem, type Way } from "../../../lib/finder.svelte";
  import { addToList } from "../../../lib/shopping.svelte";
  import Amount from "../shopping/Amount.svelte";

  let {
    item,
    failed,
    now,
    patch,
    back,
    adds,
    onclose,
  }: {
    item: FinderItem | null;
    failed: string;
    now: number;
    /** The live version ("5.0"). */
    patch: string | null;
    /** It has the page to itself: closing goes back to the results. */
    back: boolean;
    /** It can be added to a list from here. */
    adds: boolean;
    onclose: () => void;
  } = $props();

  let amount = $state(1);
  const itemId = $derived(item?.id);
  $effect(() => {
    void itemId;
    amount = 1;
  });

  const WAYS: { way: Way; title: string }[] = [
    { way: "buy", title: "Buy" },
    { way: "rent", title: "Rent, per day" },
  ];
  /** The lists opened in full, by item, so another item starts short again. */
  let opened = $state<string[]>([]);
  function toggle(key: string) {
    opened = opened.includes(key) ? opened.filter((k) => k !== key) : [...opened, key];
  }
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
  {#if adds}
    <div class="addbar">
      <Amount label="How many" bind:value={amount} />
      <button type="button" class="set-btn primary" onclick={() => addToList({ item: item.id, amount })}>Add, from any shop</button>
    </div>
  {/if}
  {#each WAYS as { way, title } (way)}
    {@const key = `${item.id} ${way}`}
    {@const all = opened.includes(key)}
    {@const { shown, more, count, low } = shopsFor(item.offers, way, all)}
    {#if count}
      <section class="way">
        <h3>{title}</h3>
        {#each groupOffers(shown, way) as g (g.name)}
          <h4 class="label">{g.name}</h4>
          <ul>
            {#each g.offers as o, i (i)}
              <li>
                <span class="at"><b>{o.shop}</b><span class="sub">{whereabouts(o, true)}</span></span>
                <span class="cost">
                  <span class="price num">{price(o.price)}</span>
                  <span class="sub num" class:warn={o.old}>{trust(o, patch, now)}</span>
                </span>
                {#if low?.price === o.price && count > 1}<span class="chip on low">Lowest</span>{/if}
                {#if adds}<button type="button" class="set-btn small add" aria-label="Add it from {o.shop}, {o.place}" onclick={() => addToList({ item: item.id, amount, way, shop: o.at })}>+ Add</button>{/if}
              </li>
            {/each}
          </ul>
        {/each}
        {#if count > NEAREST}
          <div class="rest">
            {#if low && !shown.some((o) => o.price === low.price)}
              <p class="sub">Lowest of all: <b class="num">{price(low.price)}</b> at {low.shop}, {whereabouts(low)}</p>
            {/if}
            <button type="button" class="set-btn" aria-expanded={all} onclick={() => toggle(key)}
              >{all ? `Show only the ${item.located ? "nearest" : "first"} ${NEAREST}` : more === 1 ? "Show the other shop" : `Show the other ${more} shops`}</button
            >
          </div>
        {/if}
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
  .add {
    grid-column: 2;
    justify-self: end;
  }
  .addbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
    padding: 10px 0;
    border-block: 1px solid var(--line);
  }
  .rest {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
    padding: 10px 0 2px;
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
