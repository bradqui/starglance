<script lang="ts">
  // One item or ship: every shop that sells it, then every place that rents it, nearest
  // first, each price with its age (decision 287.3). The nearest few, until asked for the
  // rest (decision 287.6), and what they come down to at the top (287.8).
  import type { Said } from "../../../lib/actions/said";
  import { best, fitLine, groupOffers, NEAREST, noteSaid, price, priced, shopsFor, trust, whereabouts, type FinderItem, type Deal, type Get, type Offer, type Way } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import type { PartStats as Stats } from "../../../lib/partstats";
  import type { Prefs } from "../../../lib/prefs.svelte";
  import { addToList, much, parseScu, shopping, wantedOn, type ForShip } from "../../../lib/shopping.svelte";
  import { SHIPS } from "../../../lib/pictures";
  import { shelfSaid } from "../../../lib/commodity";
  import { categorySaid, MATERIALS } from "../../../lib/sections";
  import { nameSaid } from "../../../lib/twins";
  import ItemPicture from "../ItemPicture.svelte";
  import ItemText from "../ItemText.svelte";
  import T from "../../T.svelte";
  import PartStats from "../PartStats.svelte";
  import WayChip from "../WayChip.svelte";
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
    selling = false,
    onclose,
  }: {
    item: FinderItem | null;
    /** What the agent said went wrong, as what to say. */
    failed: Said | null;
    now: number;
    prefs: Prefs;
    /** The live version ("5.0"). */
    patch: string | null;
    /** It has the page to itself: closing goes back to the results. null: the way back is elsewhere. */
    back: boolean | null;
    /** It can be added to a list from here. */
    adds: boolean;
    /** What's added is for this ship. */
    forShip?: ForShip;
    /** The part it would take the place of, to compare with. */
    fitted?: { name: string; stats: Stats | null } | null;
    /** What the results are found by: crafted or looted goes before the shops (360.3). */
    way: "" | Get;
    /** Looked for to sell: what shops pay goes before the rest (532.1). */
    selling?: boolean;
    onclose: () => void;
  } = $props();

  /** Sold by the SCU, in boxes (decision 454.1). */
  const goods = $derived(item?.section === MATERIALS);
  /** Mined by hand or harvested, so it goes on a list by the piece, and no shop has one (468.1). */
  const piece = $derived(!!item?.piece);
  /** It's had in boxes too, and those by the SCU. */
  const boxes = $derived(goods && (!piece || item?.boxes));
  let amount = $state(1);
  let scu = $state("");
  /** How much goes on a list by the SCU: 1 until it's said. */
  const many = $derived(scu.trim() ? parseScu(scu) : 1);
  const itemId = $derived(item?.id);
  $effect(() => {
    void itemId;
    amount = 1;
    scu = "";
  });

  /** Each one's word is `market.way.<id>`. */
  const WAYS: Way[] = ["buy", "rent"];
  /** One at a time, then by the SCU: each with its own shops and its own lowest price. */
  const kinds = $derived([false, true].map((scu) => ({ scu, offers: priced(item?.offers ?? [], scu) })).filter((k) => k.offers.length));
  /** And what shops pay, the same way. */
  const sells = $derived([false, true].map((scu) => ({ scu, offers: priced(item?.sells ?? [], scu) })).filter((k) => k.offers.length));
  /** The lists opened in full, by item, so another item starts short again. */
  let opened = $state<string[]>([]);
  function toggle(key: string) {
    opened = opened.includes(key) ? opened.filter((k) => k !== key) : [...opened, key];
  }
</script>

{#snippet shops(item: FinderItem, rows: { scu: boolean; offers: Offer[]; way: Deal }[])}
  {#each rows as { scu: weighed, offers, way } (`${way} ${weighed}`)}
    {@const key = `${item.id} ${way} ${weighed}`}
    {@const all = opened.includes(key)}
    {@const { shown, more, count, top } = shopsFor(offers, way, all)}
    {#if count}
      <section class="way">
        <h3>{#if way === "sell"}{t("market.sell.title")} {/if}<WayChip {way} word={t(`market.way.${way}`)} />{#if way === "rent"}<span class="sub">{t("market.way.per_day")}</span>{:else if goods}<span class="sub">{weighed ? t("market.scu.per") : t("market.each")}</span>{/if}</h3>
        {#each groupOffers(shown, way) as g (g.key)}
          <h4 class="label">{g.name}</h4>
          <ul>
            {#each g.offers as o, i (i)}
              <li>
                <span class="at"><b>{o.shop}</b><span class="sub">{whereabouts(o, true)}</span>{#if o.boxes?.length}<span class="sub num">{t("market.scu.boxes", { sizes: o.boxes.join(", ") })}</span>{/if}</span>
                <span class="cost">
                  <span class="price num">{price(o.price)}</span>
                  {#if goods}<span class="sub">{weighed ? t("market.scu.per") : t("market.each")}</span>{/if}
                  <span class="sub num" class:late={o.old}>{trust(o, patch, now)}</span>
                </span>
                {#if top?.price === o.price && count > 1}<span class="chip on low">{way === "sell" ? t("market.offer.highest") : t("market.offer.lowest")}</span>{/if}
                {#if adds && way !== "sell"}<button type="button" class="set-btn small add" disabled={weighed && Number.isNaN(many)} aria-label={t("market.add.from", { shop: o.shop, place: o.place })} onclick={() => addToList({ item: item.id, ...(forShip ? { for: forShip } : {}), amount: weighed ? many : amount, ...(weighed ? { unit: "SCU" } : {}), way, shop: o.at })}>{t("market.add.button")}</button>{/if}
              </li>
            {/each}
          </ul>
        {/each}
        {#if count > NEAREST}
          <div class="rest">
            {#if top && !shown.some((o) => o.price === top.price) && way !== best(offers)?.way}
              <p class="sub">
                <T id={way === "sell" ? "market.offer.highest_of_all" : "market.offer.lowest_of_all"} values={{ price: price(top.price), shop: top.shop, where: whereabouts(top) }}>{#snippet b(words: string)}<b class="num">{words}</b>{/snippet}</T>
              </p>
            {/if}
            <button type="button" class="set-btn" aria-expanded={all} onclick={() => toggle(key)}
              >{all ? (item.located ? t("market.shops.nearest", { n: String(NEAREST) }) : t("market.shops.first", { n: String(NEAREST) })) : t("market.shops.rest", { n: more })}</button
            >
          </div>
        {/if}
      </section>
    {/if}
  {/each}
{/snippet}

{#snippet pays(item: FinderItem)}
  {#if sells.length}{@render shops(item, sells.map((k) => ({ ...k, way: "sell" })))}
  {:else if selling || goods}<section><h3>{t("market.sell.title")}</h3><p class="sub">{t("market.sell.none")}</p></section>{/if}
{/snippet}

{#if back !== null}<div class="top">
  {#if back}
    <button type="button" class="set-btn" onclick={onclose}>{t("market.item.back")}</button>
  {:else}
    <button type="button" class="set-btn small close" title={t("market.item.close")} aria-label={t("kit.close")} onclick={onclose}>
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" /></svg>
    </button>
  {/if}
</div>{/if}
{#if failed}
  <p class="set-alert warn">{failed()}</p>
{:else if item}
  <ItemPicture {item} {prefs}>
    <p class="sub">{shelfSaid(item.section, item.category, piece ? "piece" : item.form)}</p>
    <h2 class="display">{nameSaid(item.name, categorySaid(item.section, item.category), item.twin)}</h2>
    {#if item.maker || item.note}<p class="sub">{[item.maker, noteSaid(item)].filter(Boolean).join(" · ")}</p>{/if}
  </ItemPicture>
  <ItemText name={item.name} id={item.id} ship={item.section === SHIPS} said />
  {#each selling ? sells : kinds as k (k.scu)}<Best offers={k.offers} each={goods} {patch} {now} />{/each}
  {#if selling}{@render pays(item)}{/if}
  {#if item.fits}
    {#if item.fits.all && item.fits.others.length}
      <details class="fits">
        <summary><span class="label">{t("market.goes.label", { size: String(item.fits.size) })}</span> {fitLine(item.fits)}</summary>
        <p class="sub">{item.fits.others.join(", ")}</p>
      </details>
    {:else}
      <p class="sub fits"><span class="label">{t("market.goes.label", { size: String(item.fits.size) })}</span> {fitLine(item.fits)}</p>
      {#if !item.fits.all}<p class="sub fits">{t("market.goes.only_picked", { label: t("market.fits.label") })}</p>{/if}
    {/if}
  {/if}
  {#if item.stats}
    {#if !item.fits}<p class="fits"><span class="label">{t("item.stat.size", { size: String(item.stats.size) })}</span></p>{/if}
    <PartStats stats={item.stats} {fitted} />
  {/if}
  {#each wantedOn(shopping.part, item) as w, i (i)}
    <p class="sub onlist"><span class="chip waychip listed">{t("market.listed.chip")}</span> {w.met ? t("market.listed.wanted_met", { list: w.list, n: much(w.amount, w.unit), met: much(w.met, w.unit) }) : t("market.listed.wanted", { list: w.list, n: much(w.amount, w.unit) })}</p>
  {/each}
  {#if !item.offers.length}<p class="sub">{t("market.item.unsold")}</p>{/if}
  {#if adds && piece}
    <div class="addbar">
      <Amount label={t("market.add.how_many")} bind:value={amount} />
      <button type="button" class="set-btn primary" onclick={() => addToList({ item: item.id, amount })}>{t("market.scu.add")}</button>
    </div>
  {/if}
  {#if adds && boxes}
    <form class="addbar" onsubmit={(e) => (e.preventDefault(), Number.isNaN(many) || void addToList({ item: item.id, amount: many, ...(piece ? { unit: "SCU" } : {}) }))}>
      <label class="scu"><span class="label">{t("market.scu.amount")}</span><input class="set-input num" inputmode="decimal" maxlength="9" placeholder="1" bind:value={scu} /></label>
      <button type="submit" class="set-btn" class:primary={!piece} disabled={shopping.busy || Number.isNaN(many)}>{t("market.scu.add")}</button>
    </form>
  {:else if adds && !goods && item.offers.length + Number(!!item.craft) + Number(!!item.loot)}
    <div class="addbar">
      <Amount label={t("market.add.how_many")} bind:value={amount} />
      {#if item.offers.length}<button type="button" class="set-btn primary" onclick={() => addToList({ item: item.id, ...(forShip ? { for: forShip } : {}), amount })}>{t("market.add.shop")}</button>{/if}
      {#if item.craft}<button type="button" class="set-btn" class:primary={!item.offers.length} onclick={() => addToList({ item: item.id, ...(forShip ? { for: forShip } : {}), amount, way: "craft" })}>{t("market.add.craft")}</button>{/if}
      {#if item.loot}<button type="button" class="set-btn" class:primary={!item.offers.length && !item.craft} onclick={() => addToList({ item: item.id, ...(forShip ? { for: forShip } : {}), amount, way: "loot" })}>{t("market.add.loot")}</button>{/if}
    </div>
  {/if}
  {#if item.craft && asked === "craft"}<Recipe recipe={item.craft} />{/if}
  {#if item.loot && asked === "loot"}<LootPlaces loot={item.loot} />{/if}
  {@render shops(item, kinds.flatMap((k) => WAYS.map((way) => ({ ...k, way }))))}
  {#if !selling}{@render pays(item)}{/if}
  {#if item.loot && asked !== "loot"}<LootPlaces loot={item.loot} />{/if}
  {#if item.craft && asked !== "craft"}<Recipe recipe={item.craft} />{/if}
  {#if item.offers.length || sells.length}<p class="foot">{patch && [...item.offers, ...(item.sells ?? [])].some((o) => o.before) ? t("market.item.foot_before", { patch }) : t("market.item.foot")}</p>{/if}
{:else}
  <p class="foot">{t("market.item.looking")}</p>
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
  .scu {
    display: inline-flex;
    align-items: center;
    gap: 8px;
  }
  .scu input {
    width: 6em;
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
