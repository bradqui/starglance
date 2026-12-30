<script lang="ts">
  // One of the materials a list's crafting takes (decisions 361.2 and 365.1 to 365.3): how much
  // and for what, filling it from what you have or what you got, how to get the rest, and the
  // quality to aim for. How much is the list's to work out.
  import { untrack } from "svelte";
  import type { Offer } from "../../../lib/finder.svelte";
  import { justBought, type Purchase } from "../../../lib/justbought";
  import { t, when } from "../../../lib/lang/lang.svelte";
  import { boxesFor, changeShopping, forName, lineName, much, oreComing, parsePrice, parseQuality, parseScu, progress, shopping, shopsOf, heldAt, type CameBy, type Coming, type Material } from "../../../lib/shopping.svelte";
  import { picked } from "../../../lib/finder.svelte";
  import { categorySaid } from "../../../lib/sections";
  import { pickTool } from "../../../lib/tools.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Toggle from "../../settings/Toggle.svelte";
  import T from "../../T.svelte";
  import PlaceField from "../PlaceField.svelte";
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
  /** On the list for itself, not for a craft: how much is the player's to say. */
  const own = $derived(!!m.goods);
  let want = $state("");
  const wanted = $derived(m.amount);
  $effect(() => {
    void id;
    want = String(wanted);
  });
  const wants = $derived(parseScu(want));
  function setWant() {
    if (Number.isNaN(wants)) want = String(wanted);
    else if (wants !== wanted) void changeShopping({ action: "amount", need: id, amount: wants });
  }
  const boxes = $derived(boxesFor(m.offer?.buys ?? 0, m.offer?.boxes));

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
    { id: "any", label: t("req.how.any") },
    ...(offers?.length || how === "buy" ? [{ id: "buy" as const, label: t("req.how.buy") }] : []),
    { id: "mine", label: t("req.how.mine") },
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
  const aims = $derived([{ id: least, label: least ? `${least}+` : t("req.aim.any") }, ...[500, 700].filter((q) => q > least).map((q) => ({ id: q, label: `${q}+` }))]);

  // What you got: how, how much, where, what all of it cost, and its quality. How much is never
  // filled in: it's hardly ever just what the list wants.
  const BY: CameBy[] = ["bought", "looted", "mined"];
  const ways = $derived(BY.map((id) => ({ id, label: t(`req.by.${id}`) })));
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
        ? t("req.wrong.scu")
        : t("req.wrong.count")
      : Number.isNaN(cost)
        ? t("req.wrong.paid")
        : Number.isNaN(grade)
          ? t("req.wrong.quality")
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
  const clock = (ms: number) => when(ms, { hour: "2-digit", minute: "2-digit" });
  /** Ore on its way: where it is, or how far along its refining is. */
  const comingSaid = (c: Coming) =>
    c.refining
      ? t("req.coming.refining", { at: c.place ? "yes" : "no", place: c.place ?? "", ready: !c.ready ? "unknown" : c.ready > now ? "later" : "now", time: clock(c.ready ?? 0) })
      : t("req.coming.ore", { where: heldAt(c) });
</script>

<div class="top">
  <button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("req.back") : t("kit.close")}</button>
</div>
<p class="sub">{own ? `${m.section} › ${categorySaid(m.section, m.category)}` : t("req.material.kind")}</p>
<h2 class="display">{own ? lineName(m) : m.what}</h2>
<p class="big num" class:met={!m.left}>{progress(m)}</p>
{#if m.amount}
  <div class="filled" class:full={!m.left} role="progressbar" aria-label={t("req.material.bar")} aria-valuemin="0" aria-valuemax={m.amount} aria-valuenow={Math.min(m.met, m.amount)}>
    <span style:transform="scaleX({Math.min(1, m.met / m.amount)})"></span>
  </div>
  <p class="sub">{m.left ? t("req.material.to_go", { amount: much(m.left, m.unit) }) : t("req.material.all_counted")}</p>
{/if}

{#if m.for.length}
  <section>
    <h3>{t("req.material.for")}</h3>
    {#each m.for as f (f.id)}
      <button type="button" class="pickway" onclick={() => onpick(f.id)}><span class="at"><b>{forName(f)}</b></span><span class="num">{much(f.n, m.unit)}</span></button>
    {/each}
  </section>
{:else if !own}
  <p class="sub">{t("req.material.unused")}</p>
{/if}
{#if own && writes}
  <label class="set-field want"><span>{t("market.scu.amount")}</span><input class="set-input num" inputmode="decimal" maxlength="9" bind:value={want} onchange={setWant} /></label>
{/if}

<JustBought need={id} unit={m.unit} rows={purchases} {now} {writes} />

<Yours line={m} loose={m.loose} {purchases} {now} {writes} />

{#if m.coming.length}
  <section>
    <h3><T id="req.coming.title" values={{ ore: much(oreComing(m), "SCU") }}>{#snippet s(words: string)}<span class="sub">{words}</span>{/snippet}</T></h3>
    {#each m.coming as c (c.id)}
      <p class="ore">{c.quality != null ? t("req.amount.quality", { amount: much(c.n, "SCU"), quality: String(c.quality) }) : much(c.n, "SCU")} <span class="sub">{comingSaid(c)}</span></p>
    {/each}
    <p class="sub">{t("req.coming.note")}</p>
    <button type="button" class="set-btn small" onclick={() => pickTool("refinery")}>{t("req.open.refinery", { tool: t("tool.refinery.name") })}</button>
  </section>
{/if}

{#if writes && m.left}
  <section>
    <h3>{t("req.enter.title")}</h3>
    <Seg label={t("req.enter.by")} options={ways} value={by} disabled={shopping.busy} fill onchange={setBy} />
    <div class="form">
      <label class="set-field"><span>{weighed ? t("req.unit.scu") : t("req.form.how_many")}</span><input bind:this={amountField} class="set-input num" inputmode="decimal" maxlength="9" placeholder={t("req.material.to_go", { amount: much(m.left, "count") })} bind:value={n} /></label>
      {#if weighed}<label class="set-field"><span>{t("req.form.quality")}</span><input class="set-input num" inputmode="numeric" maxlength="4" placeholder={m.quality ? t("req.form.quality_min", { quality: String(m.quality) }) : t("req.form.optional")} bind:value={quality} /></label>{/if}
      <PlaceField bind:value={place} label={t("req.form.where_it")} placeholder={t("req.form.optional")} />
      {#if priced}<label class="set-field"><span>{weighed ? t("req.form.paid_all") : t("req.form.paid_each")}</span><input class="set-input num" inputmode="numeric" placeholder={t("req.form.optional")} bind:value={paid} /></label>{/if}
    </div>
    <div class="keep"><Toggle label={t("req.enter.ledger", { tool: t("tool.cargo.name") })} hint={ledger ? t("req.enter.kept") : t("req.enter.loose")} bind:checked={ledger} /></div>
    {#if wrong}<p class="set-alert warn">{wrong}</p>{/if}
    <div class="enter">
      <button type="button" class="set-btn primary" disabled={shopping.busy || !!wrong || !n.trim()} onclick={sure}>{t("req.enter.button")}</button>
      {#if over && !wrong}<span class="sub">{ledger ? t("req.enter.over_kept", { counts: much(m.left, m.unit), over: much(over, m.unit) }) : t("req.enter.over_dropped", { counts: much(m.left, m.unit), over: much(over, m.unit) })}</span>{/if}
    </div>
    <JustBought question need={id} unit={m.unit} rows={purchases} {now} {writes} bind:asking onmore={got} />
  </section>
{/if}

{#if m.for.length || (own && m.left)}
  <section>
    <h3>{m.met ? t("req.how.get_rest") : t("req.how.get_it")}</h3>
    <Seg label={t("req.how.get_it")} options={HOWS} value={how} disabled={!writes || shopping.busy} fill onchange={setHow} />
    {#if how === "mine"}
      <div class="spot"><PlaceField bind:value={spot} label={t("req.how.spot")} placeholder={t("req.form.optional")} disabled={!writes} onsave={setSpot} /></div>
      <button type="button" class="set-btn small" onclick={() => pickTool("mining")}>{t("req.open.mining", { tool: t("tool.mining.name") })}</button>
    {:else if m.quality && weighed}
      <p class="sub">{t("req.how.no_quality", { quality: String(m.quality) })}</p>
    {:else if offers && !offers.length}
      <p class="sub">{t("req.how.unsold")}</p>
    {:else if !weighed}
      <p class="sub">{t("req.how.by_hand")}</p>
    {/if}
    {#if offers?.length && how !== "mine"}
      <p class="sub">{t("req.how.per_scu")}</p>
      {#if boxes}<p class="sub">{t("req.boxes.buy", { boxes })}</p>{/if}
      <button type="button" class="pickway" aria-pressed={m.how?.at === undefined} disabled={!writes} onclick={() => m.how?.at !== undefined && setHow("buy")}>
        <span class="at"><b>{t("req.how.any_shop")}</b><span class="sub">{t("req.how.any_shop_note")}</span></span>
      </button>
      <Shops key={id} {offers} way="buy" picked={m.how?.at} {now} disabled={!writes} onpick={(o) => changeShopping({ action: "material", need: id, way: "buy", shop: o.at })} />
    {/if}
  </section>

  {#if weighed && !own}
    <section>
      <h3>{t("req.aim.title")}</h3>
      <Seg label={t("req.aim.title")} options={aims} value={m.quality ?? least} disabled={!writes || shopping.busy} fill onchange={(q) => changeShopping({ action: "quality", need: id, quality: q === least ? null : q })} />
      <p class="sub">{t("req.aim.note")}</p>
    </section>
  {/if}
{/if}

{#if own}
  <div class="foot">
    <button
      type="button"
      class="set-btn small"
      onclick={() => {
        picked.id = m.item ?? m.ref;
        pickTool("finder");
      }}>{t("req.see.market", { tool: t("tool.finder.name") })}</button
    >
    {#if writes}<button type="button" class="set-btn small danger" disabled={shopping.busy} onclick={() => changeShopping({ action: "remove", need: id })}>{t("req.remove")}</button>{/if}
  </div>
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
  .want {
    max-width: 180px;
    margin: 8px 0 12px;
  }
  .foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
    padding-top: 12px;
    border-top: 1px solid var(--line);
  }
  .form {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
    align-items: end;
    gap: 8px 10px;
    margin: 10px 0 4px;
  }
</style>
