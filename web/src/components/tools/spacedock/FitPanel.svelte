<script lang="ts">
  // What goes on the picked mount (decision 378.2): what's there now, what shops sell, then what
  // nobody sells. A part opens here too: its shops as in the Market, or what it does.
  import { untrack } from "svelte";
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { age, finderItem, price, whereabouts, type FinderItem } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { lists } from "../../../lib/lists.svelte";
  import type { Prefs } from "../../../lib/prefs.svelte";
  import { dockFits, figures, findMount, howMany, mountName, sortParts, sortsFor, timesName, type DockShip, type FitPart, type Fitting } from "../../../lib/spacedock";
  import { pickTool, toolName } from "../../../lib/tools.svelte";
  import T from "../../T.svelte";
  import AddingTo from "../shopping/AddingTo.svelte";
  import FinderDetail from "../finder/FinderDetail.svelte";
  import ItemText from "../ItemText.svelte";
  import PartStats from "../PartStats.svelte";

  let {
    ship,
    at,
    part = $bindable(),
    now,
    where,
    prefs,
    back,
    adds,
    onmount,
    onclose,
  }: { ship: DockShip; at: string; part: string; now: number; where: string; prefs: Prefs; back: boolean; adds: boolean; onmount: (at: string) => void; onclose: () => void } = $props();

  let fits = $state.raw<Fitting | null>(null);
  /** What the agent said went wrong, as what to say. */
  let failed = $state.raw<Said | null>(null);
  // By value: what a prop comes from is made anew on every clock tick, and a tick isn't news.
  const cls = $derived(ship.cls);
  const spot = $derived(where);
  const fetched = $derived(lists.state?.uex.fetched);
  $effect(() => {
    void spot;
    void fetched;
    const to = at;
    const stop = new AbortController();
    untrack(() => fits?.at !== to && (fits = null)); // watched, its own answer would ask again
    dockFits(cls, to, stop.signal).then(
      (f) => ((fits = f), (failed = null)),
      (e: Error) => e.name !== "AbortError" && (failed = sayOf(e)),
    );
    return () => stop.abort();
  });

  const found = $derived(findMount(ship.mounts, at));
  const own = $derived(found?.mount.has ?? null);
  const n = $derived(found ? howMany(found) : 1);
  /** The mounts it's on and those on it, to go to from here: the ship's other boxes aren't shown. */
  const near = $derived(found ? [...found.around.map((m) => ({ m, id: "spacedock.near.around" as const })), ...found.mount.on.map((m) => ({ m, id: "spacedock.near.on" as const }))].filter((x) => !x.m.fixed) : []);
  const all = $derived(fits?.parts ?? []);
  const sorts = $derived(sortsFor(all));
  let by = $state("");
  const sort = $derived(sorts.some((s) => s.id === by) ? by : sorts[0].id);
  const got = (p: FitPart) => !!p.sold?.ways.length;
  const inShops = $derived(sortParts(all.filter(got), sort));
  const others = $derived(sortParts(all.filter((p) => !got(p)), sort));
  // Opened by itself where there's nothing else; from then on it's as the player leaves it.
  let unsold = $state(false);
  let looked = "";
  $effect(() => {
    if (!fits || looked === fits.at) return;
    looked = fits.at;
    unsold = untrack(() => !inShops.length);
  });
  const open = $derived(all.find((p) => p.id === part) ?? null);

  let item = $state.raw<FinderItem | null>(null);
  let itemFailed = $state.raw<Said | null>(null);
  const listed = $derived(open?.listed ? open.id : "");
  $effect(() => {
    void spot;
    void fetched;
    const id = listed;
    // The one that's open stays while it's looked up again.
    untrack(() => item?.id !== id && (item = null));
    itemFailed = null;
    if (!id) return;
    const stop = new AbortController();
    finderItem(id, stop.signal).then(
      (i) => (item = i),
      (e: Error) => e.name !== "AbortError" && (itemFailed = sayOf(e)),
    );
    return () => stop.abort();
  });
</script>

{#snippet row(p: FitPart)}
  <button type="button" class="item" data-part={p.id} onclick={() => (part = p.id)}>
    <span class="what">
      <span class="name">{p.name}</span>
      <span class="sub">{[t("spacedock.size", { size: p.size }), p.stock ? t("spacedock.part.stock") : "", p.sold?.near ? t("market.offer.at", { shop: p.sold.near.shop, where: whereabouts(p.sold.near) }) : ""].filter(Boolean).join(" · ")}</span>
      <span class="figs">
        {#each figures(p, p.stock ? null : own) as f (f.key)}
          <span class="fig" class:good={f.beside > 0} class:bad={f.beside < 0}
            ><span class="label">{f.label}</span> <span class="num">{f.value}</span>{#if f.beside}<span aria-label={f.beside > 0 ? t("spacedock.beside.better") : t("spacedock.beside.worse")} role="img">{f.beside > 0 ? "▲" : "▼"}</span>{/if}</span
          >
        {/each}
      </span>
    </span>
    {#if p.sold?.near}
      <span class="cost">
        <span class="price num">{price(p.sold.near.price)}</span>
        <span class="sub num" class:late={p.sold.near.old}>{age(p.sold.near.t, now)}</span>
        {#if p.sold.low !== null && p.sold.low < p.sold.near.price}<span class="sub num">{t("market.row.from", { price: price(p.sold.low) })}</span>{/if}
      </span>
    {:else if p.sold?.ways.includes("craft")}<span class="chip waychip craft">{t("market.way.craft")}</span>{/if}
  </button>
{/snippet}

{#if open?.listed}
  {#if adds}<div class="top"><AddingTo /></div>{/if}
  <FinderDetail {item} failed={itemFailed} {now} {prefs} patch={lists.state?.patch ?? null} back {adds} way="" onclose={() => (part = "")} />
{:else if open}
  <div class="top"><button type="button" class="set-btn" onclick={() => (part = "")}>{t("market.item.back")}</button></div>
  <p class="sub">{found ? mountName(found.mount) : ""}</p>
  <h2 class="display">{open.name}</h2>
  <ItemText name={open.name} id={open.id} />
  <p class="sub">{fits?.prices ? t("spacedock.part.unsold") : t("spacedock.part.no_prices", { tool: toolName("finder") })}</p>
  {#if open.stats}<PartStats stats={open.stats} />{/if}
{:else}
  <div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("spacedock.fits.back") : t("kit.close")}</button></div>
  {#if found}
    <p class="sub">{ship.name}</p>
    <h2 class="display">{timesName(n, mountName(found.mount))}</h2>
    <p class="sub now">{own ? (own.name ? t("spacedock.fits.stock", { name: own.name }) : t("spacedock.fits.stock_unnamed")) : found.mount.unknown ? t("spacedock.fits.unknown") : t("spacedock.fits.empty")}</p>
  {/if}
  {#if near.length}
    <div class="near">
      {#each near as x (x.m.at)}<button type="button" class="set-btn small" onclick={() => onmount(x.m.at)}><T id={x.id} values={{ name: x.m.has?.name || mountName(x.m) }}>{#snippet l(words: string)}<span class="label">{words}</span>{/snippet}</T></button>{/each}
    </div>
  {/if}
  {#if failed}
    <p class="set-alert warn">{failed()}</p>
  {:else if !fits}
    <p class="note">{t("spacedock.fits.looking")}</p>
  {:else if !all.length}
    <p class="none">{t("spacedock.fits.none")}</p>
  {:else}
    <div class="sorting">
      <span class="note" aria-live="polite">{t("spacedock.fits.count", { n: all.length, some: inShops.length && others.length ? "yes" : "no", got: String(inShops.length) })}</span>
      <label class="sort"><span class="label">{t("spacedock.sort.label")}</span> <select class="set-select" value={sort} onchange={(e) => (by = e.currentTarget.value)}>{#each sorts as s (s.id)}<option value={s.id}>{s.label}</option>{/each}</select></label>
    </div>
    {#if !fits.prices}
      <p class="note">{t("spacedock.fits.no_prices")} <button type="button" class="set-btn small" onclick={() => pickTool("finder")}>{t("spacedock.fits.open", { tool: toolName("finder") })}</button></p>
    {/if}
    {#each inShops as p (p.id)}{@render row(p)}{/each}
    {#if others.length}
      {#if fits.prices}
        <details bind:open={unsold}>
          <summary>{t("spacedock.fits.unsold", { n: others.length })}</summary>
          {#each others as p (p.id)}{@render row(p)}{/each}
        </details>
      {:else}
        {#each others as p (p.id)}{@render row(p)}{/each}
      {/if}
    {/if}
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
  p {
    margin: 0 0 8px;
  }
  .now {
    padding-bottom: 8px;
    border-bottom: 1px solid var(--line);
  }
  .near {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 10px;
  }
  .sorting {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 12px;
    margin-bottom: 4px;
  }
  .sort {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .item {
    width: 100%;
  }
  .figs {
    display: flex;
    flex-wrap: wrap;
    gap: 0 12px;
    font-size: 0.78rem;
    color: var(--text-2);
  }
  .fig {
    display: inline-flex;
    align-items: baseline;
    gap: 4px;
  }
  .good [role="img"] {
    color: var(--good);
  }
  .bad [role="img"] {
    color: var(--warn);
  }
  [role="img"] {
    font-size: 0.6rem;
  }
  summary {
    padding: 10px 8px;
    cursor: pointer;
    font-size: 0.84rem;
    color: var(--text-2);
  }
</style>
