<script lang="ts">
  // One of the materials a list's crafting takes (decisions 361.2 and 365.1 to 365.3): how much
  // and for what, filling it from what you have or what you got, how to get the rest, and the
  // quality to aim for. How much is the list's to work out.
  import { untrack } from "svelte";
  import type { Offer } from "../../../lib/finder.svelte";
  import { justBought, type Purchase } from "../../../lib/justbought";
  import { changeShopping, much, oreComing, parsePrice, parseQuality, parseScu, progress, shopping, shopsOf, heldAt, type CameBy, type Material } from "../../../lib/shopping.svelte";
  import { pickTool } from "../../../lib/tools.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Toggle from "../../settings/Toggle.svelte";
  import JustBought from "./JustBought.svelte";
  import Shops from "./Shops.svelte";
  import Yours from "./Yours.svelte";

  let {
    m,
    purchases,
    now,
    here,
    writes,
    asks,
    back,
    where,
    enter = $bindable(false),
    onpick,
    onclose,
  }: {
    m: Material;
    /** What the game's log says you bought. */
    purchases: Purchase[];
    now: number;
    here: string | null;
    writes: boolean;
    /** The PC may be asked where it's sold. */
    asks: boolean;
    back: boolean;
    where: string;
    /** Opened to say what was got: straight to that. */
    enter?: boolean;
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

  // What you got: how, how much, where, what all of it cost, and its quality. How much is never
  // filled in: it's hardly ever just what the list wants.
  const BY: { id: CameBy; label: string }[] = [
    { id: "bought", label: "Bought" },
    { id: "looted", label: "Looted" },
    { id: "mined", label: "Mined" },
  ];
  let by = $state<CameBy>("bought");
  let n = $state("");
  let place = $state("");
  let paid = $state("");
  let quality = $state("");
  let ledger = $state(true);
  let amountField = $state<HTMLInputElement>();
  const clear = () => (n = paid = quality = "");
  $effect(() => {
    void id;
    untrack(() => {
      clear();
      ledger = true;
      by = how === "mine" ? "mined" : m.offer || how === "buy" ? "bought" : weighed ? "mined" : "looted";
      place = usually(by);
    });
  });
  /** Where it most likely is: at the plan's shop when it's bought, else where you are. */
  const usually = (how: CameBy) => (how === "bought" && m.offer?.place) || here || "";
  function setBy(to: CameBy) {
    if (place === usually(by)) place = usually(to);
    by = to;
  }
  $effect(() => {
    if (!enter || !amountField) return;
    amountField.focus();
    enter = false;
  });
  const priced = $derived(by === "bought" && ledger);
  const amount = $derived(weighed ? parseScu(n) : /^[1-9]\d{0,3}$/.test(n.trim()) ? Number(n) : NaN);
  const cost = $derived(priced ? parsePrice(paid) : null);
  const grade = $derived(weighed ? parseQuality(quality) : null);
  const wrong = $derived(
    n.trim() && Number.isNaN(amount)
      ? weighed
        ? "How much is in SCU, like 0.42."
        : "How many is a whole number."
      : Number.isNaN(cost)
        ? "What you paid is a whole number, or nothing."
        : Number.isNaN(grade)
          ? "Quality is a number from 0 to 1000, or nothing."
          : "",
  );
  const over = $derived(amount > m.left ? Math.round((amount - m.left) * 1000) / 1000 : 0);
  // Bought just now, and entered: is it the same? (407.2)
  let asking = $state<number | null>(null);
  $effect(() => {
    void id;
    asking = null;
  });
  function sure() {
    if (by === "bought" && justBought(purchases, id, now)) asking = amount;
    else void got();
  }
  async function got() {
    if (wrong || Number.isNaN(amount)) return;
    const from = id;
    const out = await changeShopping({ action: "got", need: from, amount, by, place, ledger, ...(cost !== null ? { price: cost } : {}), ...(grade !== null ? { quality: grade } : {}) });
    if (out && id === from) clear();
  }
  const when = (t: number) => new Date(t).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
</script>

<div class="top">
  <button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? "Back to the list" : "Close"}</button>
</div>
<p class="sub">Material for crafting</p>
<h2 class="display">{m.what}</h2>
<p class="big num" class:met={!m.left}>{progress(m)}</p>
{#if m.amount}
  <div class="filled" class:full={!m.left} role="progressbar" aria-label="How much of it you have" aria-valuemin="0" aria-valuemax={m.amount} aria-valuenow={Math.min(m.met, m.amount)}>
    <span style:transform="scaleX({Math.min(1, m.met / m.amount)})"></span>
  </div>
  <p class="sub">{m.left ? `${much(m.left, m.unit)} to go` : "All of it is counted for this list"}</p>
{/if}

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

<JustBought need={id} unit={m.unit} rows={purchases} {now} {writes} />

<Yours line={m} loose={m.loose} {purchases} {now} {writes} />

{#if m.coming.length}
  <section>
    <h3>On its way<span class="sub"> · {much(oreComing(m), "SCU")} of ore</span></h3>
    {#each m.coming as c (c.id)}
      <p class="ore">{much(c.n, "SCU")}{c.quality != null ? `, quality ${c.quality}` : ""} <span class="sub">{c.refining ? `being refined${c.place ? ` at ${c.place}` : ""}${c.ready ? (c.ready > now ? `, ready at ${when(c.ready)}` : ", ready to collect") : ""}` : `not refined yet, ${heldAt(c)}`}</span></p>
    {/each}
    <p class="sub">It counts once it's refined, and that gives less than the ore.</p>
    <button type="button" class="set-btn small" onclick={() => pickTool("refinery")}>Open the Refinery</button>
  </section>
{/if}

{#if writes && m.left}
  <section>
    <h3>Enter what I got</h3>
    <Seg label="How I got it" options={BY} value={by} disabled={shopping.busy} fill onchange={setBy} />
    <div class="form">
      <label class="set-field"><span>{weighed ? "SCU" : "How many"}</span><input bind:this={amountField} class="set-input num" inputmode="decimal" maxlength="9" placeholder="{much(m.left, 'count')} to go" bind:value={n} /></label>
      {#if weighed}<label class="set-field"><span>Quality</span><input class="set-input num" inputmode="numeric" maxlength="4" placeholder={m.quality ? `${m.quality} or more` : "Optional"} bind:value={quality} /></label>{/if}
      <label class="set-field"><span>Where it is</span><input class="set-input" maxlength="80" placeholder="Optional" bind:value={place} /></label>
      {#if priced}<label class="set-field"><span>{weighed ? "Paid in all" : "Paid for each"}</span><input class="set-input num" inputmode="numeric" placeholder="Optional" bind:value={paid} /></label>{/if}
    </div>
    <div class="keep"><Toggle label="Add to Ledger" hint={ledger ? "Recorded as yours, and what's over is free for another list." : "Counts for this list only, and what's over isn't kept."} bind:checked={ledger} /></div>
    {#if wrong}<p class="set-alert warn">{wrong}</p>{/if}
    <div class="enter">
      <button type="button" class="set-btn primary" disabled={shopping.busy || !!wrong || !n.trim()} onclick={sure}>Enter it</button>
      {#if over && !wrong}<span class="sub">{much(m.left, m.unit)} counts here, {much(over, m.unit)} {ledger ? "stays yours" : "isn't kept"}.</span>{/if}
    </div>
    <JustBought question need={id} unit={m.unit} rows={purchases} {now} {writes} bind:asking onmore={got} />
  </section>
{/if}

{#if m.for.length}
  <section>
    <h3>How to get {m.met ? "the rest" : "it"}</h3>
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
  .filled {
    height: 6px;
    overflow: hidden;
    border-radius: var(--radius-sm);
    background: var(--line);
  }
  .filled span {
    display: block;
    height: 100%;
    background: var(--data);
    transform-origin: left;
    transition: transform var(--usual) var(--come);
  }
  .filled.full span {
    background: var(--good);
  }
  /* The switch's row brings its own margin: in line with the fields above it. */
  .keep {
    margin: 0 -12px;
  }
  .ore {
    margin: 4px 0;
    font-size: 0.85rem;
  }
  .enter {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 12px;
    margin-top: 8px;
  }
  .spot {
    margin: 10px 0 8px;
  }
  .form {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
    align-items: end;
    gap: 8px 10px;
    margin: 10px 0 4px;
  }
</style>
