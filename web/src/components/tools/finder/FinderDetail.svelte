<script lang="ts">
  // One item or ship: every shop that sells it, then every place that rents it, nearest
  // first, each price with its age (decision 287.3). The nearest few, until asked for the
  // rest (decision 287.6), and what they come down to at the top (287.8).
  import { best, fitLine, groupOffers, NEAREST, price, shopsFor, trust, whereabouts, type FinderItem, type Get, type Way } from "../../../lib/finder.svelte";
  import type { PartStats as Stats } from "../../../lib/partstats";
  import type { Prefs } from "../../../lib/prefs.svelte";
  import { addToList, shopping, wantedOn, type ForShip } from "../../../lib/shopping.svelte";
  import { SHIPS } from "../../../lib/pictures";
  import ItemPicture from "../ItemPicture.svelte";
  import ItemText from "../ItemText.svelte";
  import PartStats from "../PartStats.svelte";
  import Amount from "../shopping/Amount.svelte";
  import Best from "./Best.svelte";
  import LootPlaces from "./LootPlaces.svelte";
  import Recipe from "./Recipe.svelte";

  let {
    item,
    failed,
    now,
    prefs,
    patch,
    back,
    adds,
    forShip,
    fitted = null,
    way: asked,
    onclose,
  }: {
    item: FinderItem | null;
    failed: string;
    now: number;
    prefs: Prefs;
    /** The live version ("5.0"). */
    patch: string | null;
    /** It has the page to itself: closing goes back to the results. */
    back: boolean;
    /** It can be added to a list from here. */
    adds: boolean;
    /** What's added is for this ship. */
    forShip?: ForShip;
    /** The part it would take the place of, to compare with. */
    fitted?: { name: string; stats: Stats | null } | null;
    /** What the results are found by: crafted or looted goes before the shops (360.3). */
    way: "" | Get;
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
    { way: "rent", title: "Rent" },
  ];
  /** The lowest price is said at the top already, for this way. */
  const said = $derived(best(item?.offers ?? [])?.way);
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
  <ItemPicture {item} {prefs}>
    <p class="sub">{item.section}{item.category !== item.section ? ` › ${item.category}` : ""}</p>
    <h2 class="display">{item.name}</h2>
    {#if item.maker || item.note}<p class="sub">{[item.maker, item.note].filter(Boolean).join(" · ")}</p>{/if}
  </ItemPicture>
  <ItemText name={item.name} id={item.id} ship={item.section === SHIPS} said />
  <Best offers={item.offers} {patch} {now} />
  {#if item.fits}
    {#if item.fits.all && item.fits.others.length}
      <details class="fits">
        <summary><span class="label">Size {item.fits.size}, goes on</span> {fitLine(item.fits)}</summary>
        <p class="sub">{item.fits.others.join(", ")}</p>
      </details>
    {:else}
      <p class="sub fits"><span class="label">Size {item.fits.size}, goes on</span> {fitLine(item.fits)}</p>
      {#if !item.fits.all}<p class="sub fits">Only the ships you've picked under Fits my ship are looked at.</p>{/if}
    {/if}
  {/if}
  {#if item.stats}
    {#if !item.fits}<p class="fits"><span class="label">Size {item.stats.size}</span></p>{/if}
    <PartStats stats={item.stats} {fitted} />
  {/if}
  {#each wantedOn(shopping.part, item) as w (w.list)}
    <p class="sub onlist"><span class="chip waychip listed">On list</span> {w.list}: {w.amount} wanted{w.met ? `, ${w.met} met` : ""}</p>
  {/each}
  {#if !item.offers.length}<p class="sub">Nobody sells it, as far as UEX knows.</p>{/if}
  {#if adds && item.offers.length + Number(!!item.craft) + Number(!!item.loot)}
    <div class="addbar">
      <Amount label="How many" bind:value={amount} />
      {#if item.offers.length}<button type="button" class="set-btn primary" onclick={() => addToList({ item: item.id, ...(forShip ? { for: forShip } : {}), amount })}>Add, from any shop</button>{/if}
      {#if item.craft}<button type="button" class="set-btn" class:primary={!item.offers.length} onclick={() => addToList({ item: item.id, ...(forShip ? { for: forShip } : {}), amount, way: "craft" })}>Add, to craft</button>{/if}
      {#if item.loot}<button type="button" class="set-btn" class:primary={!item.offers.length && !item.craft} onclick={() => addToList({ item: item.id, ...(forShip ? { for: forShip } : {}), amount, way: "loot" })}>Add, to loot</button>{/if}
    </div>
  {/if}
  {#if item.craft && asked === "craft"}<Recipe recipe={item.craft} />{/if}
  {#if item.loot && asked === "loot"}<LootPlaces loot={item.loot} />{/if}
  {#each WAYS as { way, title } (way)}
    {@const key = `${item.id} ${way}`}
    {@const all = opened.includes(key)}
    {@const { shown, more, count, low } = shopsFor(item.offers, way, all)}
    {#if count}
      <section class="way">
        <h3><span class="chip waychip {way}">{title}</span>{#if way === "rent"}<span class="sub">per day</span>{/if}</h3>
        {#each groupOffers(shown, way) as g (g.name)}
          <h4 class="label">{g.name}</h4>
          <ul>
            {#each g.offers as o, i (i)}
              <li>
                <span class="at"><b>{o.shop}</b><span class="sub">{whereabouts(o, true)}</span></span>
                <span class="cost">
                  <span class="price num">{price(o.price)}</span>
                  <span class="sub num" class:late={o.old}>{trust(o, patch, now)}</span>
                </span>
                {#if low?.price === o.price && count > 1}<span class="chip on low">Lowest</span>{/if}
                {#if adds}<button type="button" class="set-btn small add" aria-label="Add it from {o.shop}, {o.place}" onclick={() => addToList({ item: item.id, ...(forShip ? { for: forShip } : {}), amount, way, shop: o.at })}>+ Add</button>{/if}
              </li>
            {/each}
          </ul>
        {/each}
        {#if count > NEAREST}
          <div class="rest">
            {#if low && !shown.some((o) => o.price === low.price) && way !== said}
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
  {#if item.loot && asked !== "loot"}<LootPlaces loot={item.loot} />{/if}
  {#if item.craft && asked !== "craft"}<Recipe recipe={item.craft} />{/if}
  {#if item.offers.length}<p class="foot">Prices are in aUEC, with when a player last reported them. The shop in the game may differ{patch && item.offers.some((o) => o.before) ? `, most of all where the price is from before ${patch}` : ""}.</p>{/if}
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
  /* A picture goes the whole way across: under the button, not beside it. */
  .top:has(.close) + :global(.picture) {
    margin-top: 18px;
  }
  .top > :global(.set-btn:not(.close)) {
    margin-right: auto;
  }
  .fits {
    margin: 0 0 10px;
    font-size: 0.84rem;
    color: var(--text-2);
  }
  p.fits {
    margin: 0 0 8px;
  }
  .fits summary {
    cursor: pointer;
  }
  .fits .sub {
    margin-top: 6px;
    line-height: 1.5;
  }
  .onlist {
    margin: 0 0 8px;
  }
  h2 {
    margin: 2px 0;
    font-size: 1.25rem;
    overflow-wrap: anywhere;
  }
  h3 {
    display: flex;
    align-items: center;
    gap: 6px;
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
  .sub.late {
    color: var(--warn);
  }
  .foot {
    margin-top: 12px;
  }
</style>
