<script lang="ts">
  // One of the materials a list's crafting takes (decision 361.2): how much and for what, how to
  // get it, the quality to aim for, and what you have of it. How much is the list's to work out.
  import { untrack } from "svelte";
  import type { Offer } from "../../../lib/finder.svelte";
  import { changeShopping, much, parsePrice, parseQuality, parseScu, shopping, shopsOf, type Material } from "../../../lib/shopping.svelte";
  import { pickTool } from "../../../lib/tools.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Shops from "./Shops.svelte";
  import Yours from "./Yours.svelte";

  let {
    m,
    now,
    here,
    writes,
    asks,
    back,
    where,
    onpick,
    onclose,
  }: {
    m: Material;
    now: number;
    here: string | null;
    writes: boolean;
    /** The PC may be asked where it's sold. */
    asks: boolean;
    back: boolean;
    where: string;
    /** One of the lines it's for was picked. */
    onpick: (id: string) => void;
    onclose: () => void;
  } = $props();

  const id = $derived(m.id);
  const weighed = $derived(m.unit === "SCU");

  let found = $state.raw<{ id: string; offers: Offer[] } | null>(null);
  const offers = $derived(found?.id === id ? found.offers : null);
  $effect(() => {
    void where;
    const need = id;
    if (!asks || !weighed) return;
    let gone = false;
    shopsOf(need).then(
      (r) => {
        if (!gone) found = { id: need, offers: r.offers };
      },
      () => {},
    );
    return () => (gone = true);
  });

  type How = "any" | "buy" | "mine";
  const how = $derived<How>(m.how?.t === "mine" ? "mine" : m.how ? "buy" : "any");
  const HOWS: { id: How; label: string }[] = $derived([
    { id: "any", label: "Any way" },
    ...(offers?.length || how === "buy" ? [{ id: "buy" as const, label: "Buy" }] : []),
    { id: "mine", label: "Mine" },
  ]);
  const setHow = (to: How) => changeShopping({ action: "material", need: id, ...(to === "any" ? {} : { way: to }) });

  let spot = $state("");
  const kept = $derived(m.how?.t === "mine" ? (m.how.place ?? "") : "");
  $effect(() => {
    spot = kept;
  });
  function setSpot() {
    if (spot.trim() !== kept) void changeShopping({ action: "material", need: id, way: "mine", place: spot });
  }

  /** What a recipe asks for is the least; the player can aim higher. */
  const least = $derived(m.asked > 1 ? m.asked : 0);
  const aims = $derived([{ id: least, label: least ? `${least}+` : "Any" }, ...[500, 700].filter((q) => q > least).map((q) => ({ id: q, label: `${q}+` }))]);

  // Got some: how much, where, what all of it cost, and its quality.
  let n = $state("");
  let place = $state("");
  let paid = $state("");
  let quality = $state("");
  const suggested = $derived(m.offer?.buys ?? m.left);
  $effect(() => {
    void id;
    n = String(suggested);
    untrack(() => {
      place = m.offer?.place ?? here ?? "";
      paid = quality = "";
    });
  });
  const amount = $derived(weighed ? parseScu(n) : /^[1-9]\d{0,3}$/.test(n.trim()) ? Number(n) : NaN);
  const cost = $derived(parsePrice(paid));
  const grade = $derived(parseQuality(quality));
  const wrong = $derived(
    Number.isNaN(amount) ? (weighed ? "How much is in SCU, like 0.42." : "How many is a whole number.") : Number.isNaN(cost) ? "What you paid is a whole number, or nothing." : Number.isNaN(grade) ? "Quality is a number from 0 to 1000, or nothing." : "",
  );
  function got() {
    if (wrong) return;
    void changeShopping({ action: "got", need: id, amount, place, ...(cost !== null ? { price: cost } : {}), ...(weighed && grade !== null ? { quality: grade } : {}) });
  }
</script>

<div class="top">
  <button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? "Back to the list" : "Close"}</button>
</div>
<p class="sub">Material for crafting</p>
<h2 class="display">{m.what}</h2>
<p class="big num" class:met={!m.left}>{much(m.met, "count")} / {much(m.amount, m.unit)}</p>

{#if m.for.length}
  <section>
    <h3>For</h3>
    {#each m.for as f (f.id)}
      <button type="button" class="pickway" onclick={() => onpick(f.id)}><span class="at"><b>{f.what}</b></span><span class="num">{much(f.n, m.unit)}</span></button>
    {/each}
  </section>
{:else}
  <p class="sub">Nothing on this list takes it any more. What's counted here is still yours: let it go for another list.</p>
{/if}

{#if m.for.length}
  <section>
    <h3>How to get it</h3>
    <Seg label="How to get it" options={HOWS} value={how} disabled={!writes || shopping.busy} fill onchange={setHow} />
    {#if how === "mine"}
      <label class="set-field spot"
        ><span>Where to mine it</span><input
          class="set-input"
          maxlength="80"
          placeholder="Optional"
          disabled={!writes}
          bind:value={spot}
          onchange={setSpot}
        /></label
      >
      <button type="button" class="set-btn small" onclick={() => pickTool("mining")}>Open Quarry</button>
    {:else if m.quality && weighed}
      <p class="sub">Shops don't say what quality they sell, so the plan has none for quality {m.quality} or better.</p>
    {:else if offers && !offers.length}
      <p class="sub">No shop sells it, as far as UEX knows.</p>
    {:else if !weighed}
      <p class="sub">It's picked up by hand, not sold by the SCU.</p>
    {/if}
    {#if offers?.length && how !== "mine"}
      <p class="sub">Prices are for 1 SCU.</p>
      <button type="button" class="pickway" aria-pressed={m.how?.at === undefined} disabled={!writes} onclick={() => m.how?.at !== undefined && setHow("buy")}>
        <span class="at"><b>Any shop</b><span class="sub">The plan picks one.</span></span>
      </button>
      <Shops key={id} {offers} way="buy" picked={m.how?.at} {now} disabled={!writes} onpick={(o) => changeShopping({ action: "material", need: id, way: "buy", shop: o.at })} />
    {/if}
  </section>

  {#if weighed}
    <section>
      <h3>Quality to aim for</h3>
      <Seg label="Quality to aim for" options={aims} value={m.quality ?? least} disabled={!writes || shopping.busy} fill onchange={(q) => changeShopping({ action: "quality", need: id, quality: q === least ? null : q })} />
      <p class="sub">500 is average, and 700 or more is worth going for. Only material this good is offered for the list.</p>
    </section>
  {/if}
{/if}

{#if writes && m.left}
  <section>
    <h3>Got some</h3>
    <div class="form">
      <label class="set-field"><span>{weighed ? "SCU" : "How many"}</span><input class="set-input num" inputmode="decimal" maxlength="9" bind:value={n} /></label>
      <label class="set-field"><span>Where it is</span><input class="set-input" maxlength="80" placeholder="Optional" bind:value={place} /></label>
      <label class="set-field"><span>{weighed ? "Paid in all" : "Paid for each"}</span><input class="set-input num" inputmode="numeric" placeholder="Optional" bind:value={paid} /></label>
      {#if weighed}<label class="set-field"><span>Quality</span><input class="set-input num" inputmode="numeric" maxlength="4" placeholder={m.quality ? `${m.quality} or more` : "Optional"} bind:value={quality} /></label>{/if}
      <button type="button" class="set-btn primary" disabled={shopping.busy || !!wrong} onclick={got}>Got it</button>
    </div>
    {#if wrong}<p class="set-alert warn">{wrong}</p>{/if}
    <p class="sub">What you mine and refine is offered here by itself, from the Refinery.</p>
  </section>
{/if}

<Yours line={m} {now} {writes} />

<style>
  .top {
    margin-bottom: 10px;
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
  section {
    padding: 12px 0;
    border-top: 1px solid var(--line);
  }
  .sub {
    margin: 6px 0 4px;
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .top + .sub {
    margin: 0;
  }
  .big {
    margin: 4px 0 10px;
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.4rem;
  }
  .big.met {
    color: var(--good);
  }
  .spot {
    margin: 10px 0 8px;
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
</style>
