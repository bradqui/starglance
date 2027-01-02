<script lang="ts">
  // One thing you have: how much, where each part of it is, how that's known, and what's in
  // it. What another tool runs leads there (decision 356.1).
  import { age, finderItem, picked } from "../../../lib/finder.svelte";
  import { amount, around, called, emptyPods, goneSaid, isFitted, kindSaid, PIECE, placeSaid, runs, title, whereSaid, type Known, type Same, type Thing } from "../../../lib/cargo";
  import { t } from "../../../lib/lang/lang.svelte";
  import { qualityLabel } from "../../../lib/mining";
  import type { PartStats as Stats } from "../../../lib/partstats";
  import type { Prefs } from "../../../lib/prefs.svelte";
  import { pickTool, toolName } from "../../../lib/tools.svelte";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { aUEC, clock, dayOf, wayOf, waySaid, type Purchase } from "../../../lib/bought";
  import { shelfSaid } from "../../../lib/commodity";
  import { nameSaid } from "../../../lib/twins";
  import ItemPicture from "../ItemPicture.svelte";
  import ItemText from "../ItemText.svelte";
  import PartStats from "../PartStats.svelte";
  import Changes from "./Changes.svelte";
  import Mark from "./Mark.svelte";

  let {
    same,
    all,
    known,
    now,
    prefs,
    back,
    writes,
    ships,
    here,
    bought = [],
    onbought,
    onpick,
    onchanged,
    onclose,
  }: { same: Same; all: Thing[]; known: Known | undefined; now: number; prefs: Prefs; back: boolean; writes: boolean; ships: Thing[]; here: string; /** The purchases and the loot it came from. */ bought?: Purchase[]; onbought?: (id: string) => void; onpick: (t: Thing) => void; onchanged: (id: string | null) => void; onclose: () => void } = $props();

  const it = $derived(same.first);
  const by = $derived(new Map(all.map((x) => [x.id, x])));
  const inside = $derived(same.parts.length > 1 ? [] : all.filter((x) => x.in === it.id));
  const tool = $derived(runs(it));
  const gone = $derived(!by.has(it.id));
  const pods = $derived(gone ? null : emptyPods(same.parts, all));
  // What a ship's part does, as in the Market (decision 372.1). By value: only another thing asks.
  let stats = $state.raw<Stats | null>(null);
  const part = $derived(it.kind === "item" ? (known?.id ?? "") : "");
  $effect(() => {
    const id = part;
    stats = null;
    if (!id) return;
    const stop = new AbortController();
    finderItem(id, stop.signal).then(
      (i) => (stats = i.stats),
      () => {}, // the rest of what's known of it stands
    );
    return () => stop.abort();
  });
  /** Where what it's in is, "" when it's in nothing or nobody said. */
  const at = (x: Thing) => {
    const place = around(x, by)[0]?.place;
    return place ? placeSaid(place) : "";
  };
  /** How it's known, and since when: "Entered today", "Seen in the game 3 d ago". Under a day
   * is today, as the Market's ages have it. */
  const how = (x: Thing) => (!x.t ? t("ledger.how.plain", { source: x.source }) : now - x.t < 86400000 ? t("ledger.how.today", { source: x.source }) : t("ledger.how.ago", { source: x.source, age: age(x.t, now) }));
</script>

<div class="top">
  <button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("kit.back") : t("kit.close")}</button>
</div>
{#snippet words()}
  {#if it.kind !== "inert"}<p class="sub">{known ? shelfSaid(known.section, known.category, it.piece ? PIECE : it.kind) : kindSaid(it)}</p>{/if}
  <h2 class="display">{nameSaid(called(same), known?.category, known?.twin)}</h2>
  {#if same.parts.length === 1 && it.name && it.name !== it.what}<p class="sub">{it.what}</p>{/if}
{/snippet}
{#if known}
  <ItemPicture item={known} {prefs}>{@render words()}</ItemPicture>
{:else}
  <header>
    <Mark thing={it} {known} big />
    <div>{@render words()}</div>
  </header>
{/if}
{#if it.kind === "item" || it.kind === "ship"}<ItemText name={it.what} id={known?.id} ship={it.kind === "ship"} />{/if}
{#if stats}
  <p class="sub">{t("ledger.detail.size", { size: String(stats.size) })}</p>
  <PartStats {stats} />
{/if}

{#snippet listed(x: Thing)}
  {#if x.counted}<span class="chip waychip listed" title={t("ledger.listed.title", { tool: toolName("shopping") })}>{x.counted === x.n ? t("ledger.row.listed") : t("ledger.listed.some", { amount: amount(x, x.counted) })}</span>
  {:else if x.finished}<span class="chip">{t("ledger.listed.finished")}</span>{/if}
{/snippet}

{#if it.name === null || same.parts.length > 1}
  <p class="much num">{amount(it, same.n)}{#if it.quality !== null}<span class="sub">{t("ledger.detail.quality", { q: qualityLabel(it.quality) })}</span>{/if}</p>
{/if}

<section>
  <h3>{gone ? t("ledger.detail.gone") : t("ledger.detail.where")}</h3>
  {#each same.parts as x (x.id)}
    {#if x.name !== null && same.parts.length > 1}
      {@const full = all.filter((y) => y.in === x.id && y.unit === "SCU").reduce((n, y) => n + y.n, 0)}
      <button type="button" class="part" onclick={() => onpick(x)}>
        <span class="at"><b>{title(x)}</b><span class="sub">{whereSaid(x, by)}</span></span><span class="n num">{full ? amount({ unit: "SCU" }, full) : t("ledger.detail.empty")}</span>
      </button>
    {:else if writes && x.free && same.parts.length > 1}
      <button type="button" class="part" title={t("ledger.detail.change")} onclick={() => onpick(x)}>
        <span class="at"><b>{whereSaid(x, by)}</b><span class="sub">{[isFitted(x) && !gone ? t("ledger.row.fitted") : "", at(x), how(x)].filter(Boolean).join(" · ")}</span></span>
        <span class="n num">{amount(x, x.n)}{@render listed(x)}</span>
      </button>
    {:else}
    <div class="part">
      <span class="at"><b>{gone ? goneSaid(x.state) : whereSaid(x, by)}</b><span class="sub">{[isFitted(x) && !gone ? t("ledger.row.fitted") : "", at(x), how(x)].filter(Boolean).join(" · ")}</span></span>
      <span class="n num">{#if same.parts.length > 1 || gone}{amount(x, x.n)}{/if}{#if !gone}{@render listed(x)}{/if}</span>
    </div>
    {/if}
  {/each}
</section>

{#if it.rented && !gone}
  <section class="rented">
    <span class="at"><b>{t("ledger.rented.title")}</b><span class="sub">{t("ledger.rented.note")}</span></span>
    {#if writes}<button type="button" class="set-btn" disabled={cargo.busy} onclick={() => void changeCargo({ action: "owned_after_all", id: it.id })}>{t("ledger.boarded.yes")}</button>{/if}
  </section>
{/if}

{#if writes && it.free && !gone && same.parts.length === 1}
  <Changes thing={it} {all} {ships} {here} {onchanged} from={bought.length === 1 ? bought[0].place : undefined} way={bought.length === 1 ? wayOf(bought[0]) : undefined} />
{:else if writes && pods}
  <Changes thing={pods} {all} {ships} {here} {onchanged} />
{/if}

{#if bought.length}
  <section>
    <h3>{t("ledger.received.title")}</h3>
    {#each bought.slice(0, 5) as p (p.id)}
      <button type="button" class="part" title={t("ledger.detail.bought.see", { bought: t("ledger.received.title") })} onclick={() => onbought?.(p.id)}><span class="at"><b>{t("ledger.bought.when", { day: dayOf(p.t, now), time: clock(p.t) })}</b>{#if p.place}<span class="sub">{p.place}</span>{/if}</span><span class="n num">{wayOf(p) === "bought" ? aUEC(p.paid) : waySaid(wayOf(p))}</span></button>
    {/each}
    {#if bought.length > 5}<p class="sub">{t("ledger.detail.received.before", { n: bought.length - 5 })}</p>{/if}
  </section>
{/if}

{#if inside.length}
  <section>
    <h3>{t("ledger.detail.inside")}</h3>
    {#each inside as x (x.id)}
      <button type="button" class="part" onclick={() => onpick(x)}>
        <span class="at"><b>{title(x)}</b><span class="sub">{[kindSaid(x), isFitted(x) ? t("ledger.inside.fitted") : "", x.quality !== null ? t("ledger.row.quality", { q: qualityLabel(x.quality) }) : ""].filter(Boolean).join(" · ")}</span></span>
        <span class="n num">{x.name === null ? amount(x, x.n) : ""}</span>
      </button>
    {/each}
  </section>
{/if}

{#if tool || known}
  <div class="foot">
    {#if tool && !gone}<button type="button" class="set-btn small" title={it.free ? t("ledger.detail.listed", { tool: toolName(tool) }) : t("ledger.detail.runs", { tool: toolName(tool) })} onclick={() => pickTool(tool)}>{t("ledger.detail.open", { tool: toolName(tool) })}</button>{/if}
    {#if known}
      <button
        type="button"
        class="set-btn small"
        onclick={() => {
          picked.id = known.id;
          pickTool("finder");
        }}>{t("ledger.detail.market", { tool: toolName("finder") })}</button
      >
    {/if}
  </div>
{/if}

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
  p {
    margin: 0;
  }
  .much {
    display: flex;
    align-items: baseline;
    gap: 10px;
    padding-bottom: 12px;
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.4rem;
  }
  .much .sub {
    font-family: var(--font-body, inherit);
    font-weight: 400;
  }
  .part {
    all: unset;
    box-sizing: border-box;
    width: 100%;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 2px 12px;
    padding: 6px 0;
    font-size: 0.86rem;
  }
  button.part {
    padding: 6px 8px;
    margin: 0 -8px;
    width: calc(100% + 16px);
    border-radius: var(--radius-sm);
    cursor: pointer;
  }
  button.part:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  @media (hover: hover) {
    button.part:hover {
      background: var(--panel-2);
    }
  }
  @media (pointer: coarse) {
    button.part {
      min-height: 44px;
    }
  }
  .at {
    display: flex;
    flex-direction: column;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .at b {
    font-weight: 600;
  }
  .n {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 3px;
  }
  .rented {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px 12px;
    font-size: 0.86rem;
  }
  .foot {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding-top: 12px;
    border-top: 1px solid var(--line);
  }
</style>
