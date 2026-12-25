<script lang="ts">
  // One line of a list: how many, what you got for it, and where to get it (decision
  // 290.2). Every change applies at once; the result line has Undo.
  import { untrack } from "svelte";
  import { age, finderItem, groupOffers, NEAREST, picked, price, shopsFor, trust, whereabouts, type FinderItem, type Way } from "../../../lib/finder.svelte";
  import { lists } from "../../../lib/lists.svelte";
  import { changeShopping, parsePrice, shopping, type Line } from "../../../lib/shopping.svelte";
  import type { Prefs } from "../../../lib/prefs.svelte";
  import { pickTool } from "../../../lib/tools.svelte";
  import Best from "../finder/Best.svelte";
  import ItemPicture from "../ItemPicture.svelte";
  import SectionTile from "../SectionTile.svelte";
  import Amount from "./Amount.svelte";

  let {
    line,
    now,
    here,
    prefs,
    writes,
    back,
    where,
    onclose,
  }: { line: Line; now: number; here: string | null; prefs: Prefs; writes: boolean; back: boolean; where: string; onclose: () => void } = $props();

  // The list is asked for again after every change, anyone's: only another line, or another
  // number left, starts these over, never what's being typed.
  const lineId = $derived(line.id);
  const left = $derived(line.left);
  const itemId = $derived(line.item ?? null);

  let found = $state.raw<FinderItem | null>(null);
  /** What the Market has on it: never another line's, while this one's is looked up. */
  const item = $derived(found && found.id === itemId ? found : null);
  $effect(() => {
    void where;
    const id = itemId;
    if (!id) {
      found = null;
      return;
    }
    const stop = new AbortController();
    finderItem(id, stop.signal).then(
      (i) => (found = i),
      (e: Error) => {
        if (e.name !== "AbortError") found = null;
      },
    );
    return () => stop.abort();
  });

  // Got it: how many, where they are, what each cost. Filled in afresh for each line.
  let n = $state(1);
  let place = $state("");
  let paid = $state("");
  $effect(() => {
    void lineId;
    n = Math.max(1, left);
    untrack(() => {
      place = here ?? "";
      paid = "";
    });
  });
  const cost = $derived(parsePrice(paid));
  const badCost = $derived(Number.isNaN(cost));
  async function got() {
    if (badCost) return;
    await changeShopping({ action: "got", need: line.id, amount: n, place, ...(cost !== null ? { price: cost } : {}) });
  }

  const WAYS: { way: Way; title: string }[] = [
    { way: "buy", title: "Buy" },
    { way: "rent", title: "Rent" },
  ];
  /** The shops shown in full, by line and way: another line starts with the nearest again. */
  let opened = $state<string[]>([]);
  const at = (p: string | null) => (p ? `at ${p}` : "place not said");
</script>

<div class="top">
  <button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? "Back to the list" : "Close"}</button>
</div>
{#snippet words()}
  <p class="sub">{line.section}{line.category !== line.section ? ` › ${line.category}` : ""}</p>
  <h2 class="display">{line.what}</h2>
{/snippet}
<!-- A picture needs what the price lists know of it (its id and its maker): without that, the tile. -->
{#if item}
  <ItemPicture {item} {prefs}>{@render words()}</ItemPicture>
{:else}
  <header>
    <SectionTile section={line.section} big />
    <div>{@render words()}</div>
  </header>
{/if}

<div class="want">
  <span class="big num" class:met={!line.left}>{line.met} / {line.amount}</span>
  {#if writes}
    <Amount label="How many you want" value={line.amount} onchange={(amount) => changeShopping({ action: "amount", need: line.id, amount })} />
  {/if}
</div>

{#if item && line.left}<Best offers={item.offers} patch={lists.state?.patch} {now} />{/if}

{#if writes && line.left}
  <section>
    <h3>Got it</h3>
    <div class="form">
      <span class="set-field"><span>How many</span><Amount label="How many you got" bind:value={n} /></span>
      <label class="set-field"><span>Where they are</span><input class="set-input" maxlength="80" placeholder="Optional" bind:value={place} /></label>
      <label class="set-field"><span>Paid for each</span><input class="set-input num" inputmode="numeric" placeholder="Optional" bind:value={paid} /></label>
      <button type="button" class="set-btn primary" disabled={shopping.busy || badCost} onclick={got}>Got it</button>
    </div>
    {#if badCost}<p class="set-alert warn">What you paid is a whole number, or nothing.</p>{/if}
  </section>
{/if}

{#if line.have.length && line.left}
  <section>
    <h3>Yours already</h3>
    {#each line.have as h (h.id)}
      <div class="held">
        <span>{h.n} {at(h.place)} <span class="sub">· {age(h.t, now)}</span></span>
        {#if writes}
          <span class="btns">
            <button type="button" class="set-btn small" onclick={() => changeShopping({ action: "use", need: line.id, holding: h.id })}>Use {h.n > 1 ? "them" : "it"}</button>
            {#if h.entered}<button type="button" class="set-btn small" title="Entered by mistake: it's no longer recorded as yours" onclick={() => changeShopping({ action: "forget", holding: h.id })}>Remove</button>{/if}
          </span>
        {/if}
      </div>
    {/each}
  </section>
{/if}

{#if line.got.length}
  <section>
    <h3>Counted for this list</h3>
    {#each line.got as h (h.id)}
      <div class="held">
        <span>{h.n} {h.gone ? `${h.gone} since` : at(h.place)} <span class="sub">{h.price != null ? `· ${price(h.price)} each ` : ""}· {age(h.t, now)}</span></span>
        {#if writes && !h.gone}
          <span class="btns">
            <button type="button" class="set-btn small" title="It's still yours, and free for another list" onclick={() => changeShopping({ action: "release", need: line.id, holding: h.id })}>Not for this list</button>
            {#if h.entered}<button type="button" class="set-btn small" title="Entered by mistake: it's no longer recorded as yours" onclick={() => changeShopping({ action: "forget", holding: h.id })}>Remove</button>{/if}
          </span>
        {/if}
      </div>
    {/each}
  </section>
{/if}

{#if item}
  <section>
    <h3>Where to get it</h3>
    <button type="button" class="way" aria-pressed={!line.how} disabled={!writes} onclick={() => line.how && changeShopping({ action: "way", need: line.id })}>
      <span class="at"><b>Any shop</b><span class="sub">The plan picks one.</span></span>
    </button>
    {#each WAYS as { way, title } (way)}
      {@const key = `${line.id} ${way}`}
      {@const picks = line.how?.t === way ? item.offers.find((o) => o.way === way && o.at === line.how?.at) : undefined}
      {@const { shown, more, count } = shopsFor(item.offers, way, opened.includes(key))}
      {#if count}
        <h4><span class="chip waychip {way}">{title}</span>{#if way === "rent"}<span class="sub">per day</span>{/if}</h4>
        {#each groupOffers(picks && !shown.includes(picks) ? [...shown, picks] : shown, way) as g (g.name)}
          <p class="sub ring">{g.name}</p>
          {#each g.offers as o (o.at)}
            {@const on = line.how?.t === way && line.how.at === o.at}
            <button type="button" class="way" aria-pressed={on} disabled={!writes} onclick={() => !on && changeShopping({ action: "way", need: line.id, way, shop: o.at })}>
              <span class="at"><b>{o.shop}</b><span class="sub">{whereabouts(o, true)}</span></span>
              <span class="cost"><span class="price num">{price(o.price)}</span><span class="sub num" class:late={o.old}>{trust(o, lists.state?.patch, now)}</span></span>
            </button>
          {/each}
        {/each}
        {#if more}
          <button type="button" class="set-btn rest" onclick={() => (opened = [...opened, key])}>{more === 1 ? "Show the other shop" : `Show the other ${more} shops`}</button>
        {:else if count > NEAREST}
          <button type="button" class="set-btn rest" onclick={() => (opened = opened.filter((k) => k !== key))}>Show only the nearest {NEAREST}</button>
        {/if}
      {/if}
    {/each}
  </section>
{:else if line.how?.shop}
  <section>
    <h3>Where to get it</h3>
    <p class="sub">You picked {line.how.shop}, {line.how.place}. Its price isn't in the Market's lists right now.</p>
  </section>
{/if}

<div class="foot">
  {#if line.item}
    <button
      type="button"
      class="set-btn small"
      onclick={() => {
        picked.id = line.item ?? null;
        pickTool("finder");
      }}>See it in the Market</button
    >
  {/if}
  {#if writes}<button type="button" class="set-btn small danger" onclick={() => changeShopping({ action: "remove", need: line.id })}>Remove from the list</button>{/if}
</div>

<style>
  .top {
    margin-bottom: 10px;
  }
  header {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 0 0 12px;
  }
  header > div {
    min-width: 0;
  }
  .rest {
    margin: 8px 0 4px;
  }
  h2 {
    margin: 2px 0;
    font-size: 1.2rem;
    overflow-wrap: anywhere;
  }
  h3 {
    margin: 0 0 6px;
    font-size: 0.92rem;
  }
  h4 {
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 12px 0 0;
  }
  section {
    padding: 12px 0;
    border-top: 1px solid var(--line);
  }
  .sub {
    margin: 0;
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .ring {
    margin: 6px 0 2px;
  }
  .want {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px 14px;
    padding-bottom: 12px;
  }
  .big {
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.4rem;
  }
  .big.met {
    color: var(--good);
  }
  .form {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
    align-items: end;
    gap: 8px 10px;
  }
  .form .set-btn {
    justify-content: center;
  }
  .held {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 10px;
    padding: 5px 0;
    font-size: 0.85rem;
  }
  .btns,
  .foot {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .foot {
    justify-content: space-between;
    padding-top: 12px;
    border-top: 1px solid var(--line);
  }
  .way {
    all: unset;
    box-sizing: border-box;
    width: 100%;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 2px 12px;
    align-items: center;
    padding: 6px 8px;
    border-radius: var(--radius-sm);
    cursor: pointer;
  }
  .way:disabled {
    cursor: default;
  }
  .way[aria-pressed="true"] {
    background: var(--accent-dim);
    box-shadow: inset 3px 0 0 var(--accent);
  }
  @media (hover: hover) {
    .way:not(:disabled):hover {
      background-color: var(--panel-2);
    }
  }
  .way:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .at,
  .cost {
    display: flex;
    flex-direction: column;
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
    font-weight: 600;
  }
  @media (pointer: coarse) {
    .way {
      min-height: 44px;
    }
  }
</style>
