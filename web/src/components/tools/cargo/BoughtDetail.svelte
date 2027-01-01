<script lang="ts">
  // One thing you received, or several of the same (decisions 408.1 and 492.1): what it is and where it went, put right with one press, and all
  // that can be said of any other thing of yours (`Changes`, 410.4). What's
  // about this one and what's about later ones are two headings, never mixed (408.2).
  import { alike, asksNew, aUEC, canAdd, choice, clock, countOf, dayOf, eachOf, idsOf, kindOf, muchOf, nameOf, sectionOf, sortOf, trackedBy, wayOf, waySaid, whenSaid, whyNot, type BoughtState, type Counted, type Purchase } from "../../../lib/bought";
  import { amount, whereSaid, type Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { toolName } from "../../../lib/tools.svelte";
  import { findThings } from "../../../lib/suggest.svelte";
  import Suggest from "../../settings/Suggest.svelte";
  import SectionTile from "../SectionTile.svelte";
  import Changes from "./Changes.svelte";
  import TrackSwitch from "./TrackSwitch.svelte";

  let {
    p,
    s,
    rows,
    all,
    now,
    back,
    writes,
    ships,
    here,
    onthing,
    onclose,
  }: {
    p: Purchase | undefined;
    s: BoughtState;
    /** Every one the page has, the older ones asked for too. */
    rows: Purchase[];
    all: Thing[];
    now: number;
    back: boolean;
    writes: boolean;
    ships: Thing[];
    here: string;
    /** Its own page in the Ledger. */
    onthing: (id: string) => void;
    onclose: () => void;
  } = $props();

  const by = $derived(new Map(all.map((x) => [x.id, x])));
  const ledger = $derived(toolName("cargo"));
  const kind = $derived(p ? kindOf(s, p.kind) : undefined);
  const parts = $derived((p?.entries ?? []).flatMap((id) => by.get(id) ?? []));
  const same = $derived(p ? alike(p, rows) : []);
  const one = $derived(parts.length === 1 ? parts[0] : null);
  const loot = $derived(!!p && wayOf(p) !== "bought");

  let name = $state("");
  const id = $derived(p?.id);
  $effect(() => {
    void id;
    name = "";
  });
  const say = (action: string, body: Record<string, unknown> = {}) => changeCargo({ action, id: p!.id, ...body });
  async function takeBack() {
    if ((await changeCargo({ action: "not_bought", ids: idsOf(p!) })) !== undefined) onclose();
  }
  /** Whether what was picked up is new; when it isn't, there's nothing left to show here. */
  async function sayNew(yes: boolean) {
    const ids = idsOf(p!);
    if ((await changeCargo({ action: "picked_up", new: yes ? ids : [], own: yes ? [] : ids })) !== undefined && !yes) onclose();
  }
  /** Counting for a list is Requisitions' to change. */
  const count = (x: Counted) => void changeCargo({ action: "count", need: x.need, purchase: p!.id }, "shopping");
  async function release(x: Counted) {
    for (const part of parts.filter((y) => y.counted)) if ((await changeCargo({ action: "release", need: x.need, holding: part.id }, "shopping")) === undefined) return;
  }
</script>

<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("kit.back") : t("kit.close")}</button></div>
{#if !p}
  <p class="sub">{t("ledger.buy.gone", { bought: t("ledger.received.title") })}</p>
{:else}
  <header>
    <SectionTile section={sectionOf(p)} big />
    <div>
      <p class="sub">{sortOf(s, p) || t("ledger.buy.kind_unknown")}</p>
      <h2 class="display">{nameOf(p)}</h2>
      <p class="sub">{p.place ? t("ledger.buy.when_at", { day: dayOf(p.t, now), time: clock(p.t), place: p.place }) : whenSaid(p.t, now)}</p>
    </div>
  </header>
  <dl>
    <div><dt>{p.unit === "SCU" ? t("ledger.buy.amount") : t("ledger.count.label")}</dt><dd class="num">{countOf(p)}</dd></div>
    {#if loot}
      <div><dt>{t("ledger.received.by.label")}</dt><dd>{waySaid(wayOf(p))}</dd></div>
    {:else}
      <div><dt>{t("ledger.buy.paid")}</dt><dd class="num">{aUEC(p.paid)}{#if p.n > 1 && p.unit === "count"}<span class="sub">{eachOf(p)}</span>{/if}</dd></div>
    {/if}
  </dl>
  {#if !p.sure}
    <p><span class="chip">{t("ledger.buy.worked_out")}</span></p>
    <p class="sub">{t("ledger.buy.worked_out_why")}</p>
  {/if}

  {#if p.name === null}
    <section>
      <h3>{t("ledger.add.what")}</h3>
      <p class="sub">{s.read ? t("ledger.buy.name.none") : t("ledger.buy.name.coming")}{#if writes}{" "}{t("ledger.buy.name.yours")}{/if}</p>
      {#if writes}
        <form
          class="acts"
          onsubmit={(e) => {
            e.preventDefault();
            if (name.trim()) void changeCargo({ action: "call", item: p.item, name: name.trim() });
          }}
        >
          <span class="name"><Suggest bare bind:value={name} label={t("ledger.buy.name.label")} placeholder={t("ledger.add.name")} wait={150} find={findThings} /></span>
          <button type="submit" class="set-btn" disabled={cargo.busy || !name.trim()}>{t("ledger.buy.name.save")}</button>
        </form>
      {/if}
    </section>
  {/if}

  {#if asksNew(p)}
    <div class="ask" role="group" aria-label={t("ledger.pickup.mark")}>
      <b>{p.n > 1 ? t("ledger.pickup.ask.many") : t("ledger.pickup.ask.one", { name: nameOf(p) })}</b>
      <p class="sub">{t("ledger.pickup.why")}</p>
      {#if writes}
        <div class="acts">
          <button type="button" class="set-btn primary" disabled={cargo.busy} onclick={() => void sayNew(true)}>{t("ledger.buy.add.one")}</button>
          <button type="button" class="set-btn" disabled={cargo.busy} onclick={() => void sayNew(false)}>{t("ledger.pickup.no.one")}</button>
        </div>
      {/if}
    </div>
  {:else if p.asks}
    <div class="ask" role="group" aria-label={t("ledger.bought.mark.asks")}>
      <b>{t("ledger.buy.asks.title", { name: nameOf(p) })}</b>
      <p class="sub">{t("ledger.buy.asks.why")}</p>
      {#if writes}
        <div class="acts">
          <button type="button" class="set-btn primary" disabled={cargo.busy} onclick={() => void say("mine")}>{t("ledger.buy.asks.mine")}</button>
          <button type="button" class="set-btn" disabled={cargo.busy} onclick={() => void say("rented")}>{t("ledger.buy.asks.rented")}</button>
        </div>
      {/if}
    </div>
  {/if}
  <!-- (whether it's new comes first: a yes gives it to the list) -->
  {#each asksNew(p) ? [] : p.wanted as x (x.need)}
    <div class="ask">
      <b>{p.n > 1 || p.unit === "SCU" ? t("ledger.buy.wanted.some", { amount: muchOf(p, x.n), list: x.list }) : t("ledger.buy.wanted.one", { list: x.list })}</b>
      {#if writes}<div class="acts"><button type="button" class="set-btn primary" disabled={cargo.busy} onclick={() => count(x)}>{t("ledger.buy.count")}</button><button type="button" class="set-btn" disabled={cargo.busy} onclick={() => void say("not_for_list")}>{t("ledger.buy.not_for_list")}</button></div>{/if}
    </div>
  {/each}

  <section>
    <h3>{loot ? t("ledger.received.this") : t("ledger.buy.this")}</h3>
    {#if parts.length}
      {#if p.left < p.n}<p>{t("ledger.buy.left", { left: muchOf(p, p.left), all: muchOf(p, p.n) })}</p>{/if}
      {#if one}
        {#if writes && one.free}
          <Changes thing={one} from={p.place} way={wayOf(p)} {all} {ships} {here} onchanged={() => {}} />
        {:else}
          <p>{whereSaid(one, by)}</p>
        {/if}
      {:else}
        {#each parts as part (part.id)}
          <button type="button" class="pickway" title={t("ledger.buy.see", { tool: ledger })} onclick={() => onthing(part.id)}><span class="at"><b>{whereSaid(part, by)}</b></span><span class="num">{amount(part, part.n)}</span></button>
        {/each}
      {/if}
      {#each p.counts as x (x.need)}
        <div class="counts">
          <span>{t("ledger.buy.counted", { amount: muchOf(p, x.n), list: x.done ? t("req.list.option.done", { name: x.list }) : x.list })}</span>
          {#if writes && !x.done}<button type="button" class="set-btn small" disabled={cargo.busy} onclick={() => void release(x)}>{t("ledger.buy.not_for_list")}</button>{/if}
        </div>
      {/each}
    {:else if p.became}
      <p>{t("ledger.buy.became", { how: p.became.replaceAll(" ", "_") })}</p>
    {:else if canAdd(p)}
      <p class="sub">{whyNot(s, p)}</p>
      {#if writes}
        <div class="acts">
          <button type="button" class="set-btn" disabled={cargo.busy} onclick={() => void changeCargo({ action: "keep", ids: idsOf(p) })}>{t("ledger.buy.add.one")}</button>
          {#if same.length > idsOf(p).length}<button type="button" class="set-btn" title={t("ledger.buy.add.all_title", { name: nameOf(p), tool: ledger })} disabled={cargo.busy} onclick={() => void changeCargo({ action: "keep", ids: same.map((x) => x.id) })}>{t("ledger.buy.add.all", { n: String(same.length) })}</button>{/if}
        </div>
      {/if}
    {:else if p.asks}
      <p class="sub">{asksNew(p) ? t("ledger.pickup.why_not", { tool: ledger }) : t("ledger.buy.why.asks", { tool: ledger })}</p>
    {:else}
      <p class="sub">{p.tracked ? t("ledger.buy.why.name_tracked", { tool: ledger }) : t("ledger.buy.why.name", { tool: ledger })}</p>
    {/if}
    {#if one}<div class="acts foot"><button type="button" class="set-btn small" onclick={() => onthing(one.id)}>{t("ledger.buy.see", { tool: ledger })}</button></div>{/if}
    {#if writes}
      <div class="never">
        <p class="sub">{loot ? t("ledger.received.never.why") : t("ledger.buy.never.why")}</p>
        <button type="button" class="set-btn small danger" disabled={cargo.busy} onclick={takeBack}>{loot ? t("ledger.received.never.button", { received: t("ledger.received.title") }) : t("ledger.buy.never.button")}</button>
      </div>
    {/if}
  </section>

  <section>
    <h3>{t("ledger.received.later")}</h3>
    <TrackSwitch label={p.name === null ? t("ledger.buy.track.this") : t("ledger.buy.track.named", { name: p.name })} hint={trackedBy(s, p)} on={p.tracked} {writes} body={(on) => ({ action: "track", item: p.item, on: choice(s, p, on) })} />
  </section>
{/if}

<style>
  .top {
    margin-bottom: 10px;
  }
  header {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  header > div {
    min-width: 0;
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
  p {
    margin: 0 0 8px;
    font-size: 0.86rem;
  }
  header p {
    margin: 0;
  }
  dl {
    margin: 12px 0;
    font-size: 0.88rem;
  }
  dl > div {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 12px;
    padding: 3px 0;
  }
  dt {
    color: var(--text-2);
  }
  dd {
    margin: 0;
    text-align: right;
    font-weight: 600;
  }
  dd .sub {
    display: block;
    font-weight: 400;
  }
  section {
    padding: 12px 0;
    border-top: 1px solid var(--line);
  }
  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .name {
    flex: 1 1 160px;
  }
  .foot {
    margin-top: 6px;
  }
  .never {
    margin-top: 14px;
  }
  .ask {
    margin: 0 0 12px;
    padding: 10px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-sm);
    font-size: 0.88rem;
  }
  .ask p {
    margin: 2px 0 0;
  }
  .ask .acts {
    margin-top: 10px;
  }
  .counts {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 6px 12px;
    margin-top: 8px;
    font-size: 0.86rem;
  }
</style>
