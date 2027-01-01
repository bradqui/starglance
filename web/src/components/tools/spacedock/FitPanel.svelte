<script lang="ts">
  // What goes on the picked mount (decision 378.2): what's there now, what shops sell, then what
  // nobody sells. A part opens here too: its shops as in the Market, or what it does.
  import { untrack, type Snippet } from "svelte";
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { age, finderItem, price, whereabouts, type FinderItem } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { stays } from "../../../lib/leftoff.svelte";
  import { lists } from "../../../lib/lists.svelte";
  import { phone } from "../../../lib/phone.svelte";
  import type { Prefs } from "../../../lib/prefs.svelte";
  import { addPart, shopping, type ForShip } from "../../../lib/shopping.svelte";
  import { changeDock, dock } from "../../../lib/spacedock.svelte";
  import { dockFits, figures, findMount, gradeSaid, howMany, inShort, mountName, partsLike, sidesSaid, sortName, sortOf, sortParts, sortsFor, sortsOf, timesName, wantedAt, type DockShip, type FitPart, type Fitting, type Totals } from "../../../lib/spacedock";
  import { pickTool, toolName } from "../../../lib/tools.svelte";
  import { typing } from "../../../lib/typing";
  import T from "../../T.svelte";
  import AddingTo from "../shopping/AddingTo.svelte";
  import FinderDetail from "../finder/FinderDetail.svelte";
  import ItemText from "../ItemText.svelte";
  import PartStats from "../PartStats.svelte";
  import WayChip from "../WayChip.svelte";
  import MountWalk from "./MountWalk.svelte";

  let {
    ship,
    at,
    loadout,
    mine,
    fitting,
    rev,
    part = $bindable(),
    now,
    where,
    prefs,
    back,
    adds,
    of,
    onlist,
    onmount,
    onfit,
    led = false,
    changed = null,
    ontype,
    onclose,
  }: {
    ship: DockShip;
    at: string;
    /** The loadout on show, "" for the ship as it comes, and which ship of yours it's on. */
    loadout: string;
    mine: string;
    /** Parts can be changed from here. */
    fitting: boolean;
    /** Another with every change to what's on show. */
    rev: string;
    /** Which ship what's added to a list is for. */
    of: ForShip;
    /** What's still to get at these places, to put on a list. */
    onlist: (spots: string[]) => void;
    /** A part went in, or out: in which loadout, one of its places, to keep open, and what the
     * ship's totals were. */
    onfit: (loadout: string, spot: string, before: Totals) => void;
    /** The ship is over this, with the way back and through the mounts. */
    led?: boolean;
    /** What the last change did to the ship, where there's no ship over this to say it under. */
    changed?: Snippet | null;
    /** The search is typed in with a finger, or (null) isn't any more. */
    ontype?: (field: HTMLInputElement | null) => void;
    part: string; now: number; where: string; prefs: Prefs; back: boolean; adds: boolean; onmount: (at: string) => void; onclose: () => void } = $props();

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
    void rev;
    const [to, on, whose] = [at, loadout, mine];
    const stop = new AbortController();
    untrack(() => fits?.at !== to && (fits = null)); // watched, its own answer would ask again
    dockFits(cls, to, on, whose, stop.signal).then(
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

  // Several alike are changed together, or only the ones picked.
  const spots = $derived(found?.mount.spots ?? []);
  const said = $derived(sidesSaid(spots));
  const them = $derived(spots.join());
  let without = $state<string[]>([]);
  $effect(() => {
    void them;
    without = [];
  });
  const chosen = $derived(spots.filter((s) => !without.includes(s)));
  const can = $derived(fitting && !found?.mount.fixed && spots.length > 0);
  async function fit(to: string, e: MouseEvent) {
    // What's over the list is another height after it: what was pressed stays under the finger.
    const stay = phone.on ? stays((e.currentTarget as Element).closest(".withadd, .now, .acts")) : () => {};
    const [first] = chosen;
    const before = ship.totals;
    const made = await changeDock({ action: "fit", at: chosen, part: to, ...(loadout ? { id: loadout } : { cls, ...(mine ? { ship: mine } : {}) }) });
    if (made) onfit(made, first, before);
    stay();
  }
  /** Back to what the ship comes with there: a part it has, or nothing. */
  const stock = $derived(fits?.at === at ? (fits.parts.find((p) => p.stock)?.cls ?? null) : null);
  const wants = $derived(loadout ? wantedAt(ship.wants, spots) : []);
  /** Several are changed at once: the button says how many. */
  const each = $derived({ many: chosen.length > 1 ? "yes" : "no", n: chosen.length });
  /** Under the mount's name: what's on it now, or what it comes with. */
  const there = $derived.by(() => {
    if (!found) return "";
    if (!own) return found.mount.unknown ? t("spacedock.fits.unknown") : loadout ? t("spacedock.fits.nothing") : t("spacedock.fits.empty");
    if (ship.whole && loadout) return own.name ? t("spacedock.fits.now", { name: own.name }) : t("spacedock.fits.now_unnamed");
    return own.name ? t("spacedock.fits.stock", { name: own.name }) : t("spacedock.fits.stock_unnamed");
  });
  /** A part in a line, under its name. */
  const about = (p: FitPart): string =>
    [
      t("spacedock.size", { size: p.size }),
      gradeSaid(p),
      p.now && loadout ? t("spacedock.part.now") : "",
      p.stock ? t("spacedock.part.stock") : "",
      p.have ? t("spacedock.part.have", { n: p.have }) : "",
      p.wanted ? t("spacedock.part.listed") : "",
      p.sold?.near ? t("market.offer.at", { shop: p.sold.near.shop, where: whereabouts(p.sold.near) }) : "",
    ]
      .filter(Boolean)
      .join(" · ");

  const all = $derived(fits?.parts ?? []);
  const sorts = $derived(sortsFor(all));
  let by = $state("");
  const sort = $derived(sorts.some((s) => s.id === by) ? by : sorts[0].id);
  const got = (p: FitPart) => !!p.sold?.ways.length;
  // One damage or class (decision 397.1); on a mount that hasn't it, all of them again.
  const choices = $derived(sortsOf(all));
  let only = $state("");
  const sole = $derived(choices?.all.includes(only) ? only : "");
  // What's typed stays for the next mount too, where something goes by it.
  let q = $state("");
  const finding = $derived(!!q.trim());
  const some = $derived(partsLike(sole ? all.filter((p) => sortOf(p) === sole) : all, q));
  const inShops = $derived(sortParts(some.filter(got), sort));
  const others = $derived(sortParts(some.filter((p) => !got(p)), sort));
  /** How many fit, of which how many are shown and can be had. */
  const counted = $derived.by(() => {
    const [n, both, got] = [all.length, inShops.length && others.length ? "yes" : "no", String(inShops.length)];
    return (sole || finding) && some.length ? t("spacedock.fits.count_of", { shown: some.length, n, some: both, got }) : t("spacedock.fits.count", { n, some: both, got });
  });
  // Opened by itself where there's nothing else; from then on it's as the player leaves it.
  let unsold = $state(false);
  let looked = "";
  $effect(() => {
    if (!fits || looked === fits.at) return;
    looked = fits.at;
    if (untrack(() => !partsLike(all, q).length)) q = "";
    unsold = untrack(() => !inShops.length);
  });
  /** All that's found is among them, so they're shown. */
  const unfolded = $derived(unsold || (finding && !inShops.length));
  const open = $derived(all.find((p) => p.id === part) ?? null);
  // Through the parts, as they're listed.
  const order = $derived([...inShops, ...others]);
  const nth = $derived(open ? order.findIndex((p) => p.id === open.id) : -1);
  const step = (by: number) => (part = order[(nth + by + order.length) % order.length].id);
  const fitted = $derived(open && own && !open.now ? { name: own.name, stats: own.stats } : null);

  let item = $state.raw<FinderItem | null>(null);
  let itemFailed = $state.raw<Said | null>(null);
  const listed = $derived(open?.listed ? open.id : "");
  $effect(() => {
    void spot;
    void fetched;
    const id = listed;
    itemFailed = null;
    // The one that's open stays until the next is here, so going through them doesn't blink.
    if (!id) return void (item = null);
    const stop = new AbortController();
    finderItem(id, stop.signal).then(
      (i) => (item = i),
      (e: Error) => e.name !== "AbortError" && ((item = null), (itemFailed = sayOf(e))),
    );
    return () => stop.abort();
  });
</script>

{#snippet fitButton(p: FitPart, big: boolean)}
  {#if can}<button type="button" class="set-btn" class:small={!big} class:primary={big} disabled={dock.busy || !chosen.length || (p.now && chosen.length === spots.length)} aria-label={t("spacedock.fit.named", { name: p.name })} onclick={(e) => fit(p.cls, e)}>{p.now && chosen.length === spots.length ? t("spacedock.fit.fitted") : t("spacedock.fit.do", { many: each.many, n: each.n })}</button>{/if}
{/snippet}

{#snippet through()}
  {#if order.length > 1 && nth >= 0}
    <span class="parts" role="group" aria-label={t("spacedock.parts.through")}>
      <button type="button" class="set-btn small" aria-label={t("spacedock.parts.before")} onclick={() => step(-1)}>‹</button>
      <span class="sub num">{t("spacedock.parts.nth", { n: nth + 1, total: order.length })}</span>
      <button type="button" class="set-btn small" aria-label={t("spacedock.parts.next")} onclick={() => step(1)}>›</button>
    </span>
  {/if}
{/snippet}

{#snippet which()}
  {#if can && spots.length > 1}
    <div class="which" role="group" aria-label={t("spacedock.which.label")}>
      <span class="label">{t("spacedock.which.change")}</span>
      {#each spots as s, i (s)}<button type="button" class="set-btn small" class:on={!without.includes(s)} aria-pressed={!without.includes(s)} onclick={() => (without = without.includes(s) ? without.filter((x) => x !== s) : [...without, s])}>{said[i]}</button>{/each}
    </div>
  {/if}
{/snippet}

{#snippet row(p: FitPart)}
  <div class="withadd" class:nofit={!can}>
  <button type="button" class="item" data-part={p.id} onclick={() => (part = p.id)}>
    <span class="what">
      <span class="name">{p.name}</span>
      <span class="sub">{about(p)}</span>
      <span class="figs">
        {#each figures(p, p.now ? null : own) as f (f.key)}
          <span class="fig" class:good={f.beside > 0} class:bad={f.beside < 0}
            ><span class="label">{back ? inShort(f) : f.label}</span> <span class="num">{f.value}</span>{#if f.beside}<span aria-label={f.beside > 0 ? t("spacedock.beside.better") : t("spacedock.beside.worse")} role="img">{f.beside > 0 ? "▲" : "▼"}</span>{/if}</span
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
    {:else if p.sold?.ways.includes("craft")}<WayChip way="craft" word={t("market.way.craft")} />{/if}
  </button>
  {@render fitButton(p, false)}
  </div>
{/snippet}

{#if changed}<div class="news">{@render changed()}</div>{/if}
{#if open?.listed}
  <div class="top acts">{@render fitButton(open, true)}{#if adds}<AddingTo />{/if}{@render through()}</div>
  {@render which()}
  <FinderDetail {item} failed={itemFailed} {now} {prefs} patch={lists.state?.patch ?? null} back={led ? null : true} {adds} forShip={of} {fitted} way="" onclose={() => (part = "")} />
{:else if open}
  <!-- As over a part that's sold, so the way to the next one stays under the mouse. -->
  <div class="top acts">{@render fitButton(open, true)}{#if adds}<AddingTo />{/if}{@render through()}</div>
  {@render which()}
  {#if !led}<div class="top"><button type="button" class="set-btn" onclick={() => (part = "")}>{t("market.item.back")}</button></div>{/if}
  <p class="sub">{found ? mountName(found.mount) : ""}</p>
  <h2 class="display">{open.name}</h2>
  <ItemText name={open.name} id={open.id} />
  <p class="sub">{fits?.prices ? t("spacedock.part.unsold") : t("spacedock.part.no_prices", { tool: toolName("finder") })}</p>
  {#if adds}
    {@const n = Math.max(1, chosen.length)}
    <div class="top acts"><button type="button" class="set-btn" disabled={shopping.busy} onclick={() => addPart(open.cls, n, of)}>{t("spacedock.part.add", { many: n > 1 ? "yes" : "no", n })}</button></div>
  {/if}
  {#if open.stats}<PartStats stats={open.stats} {fitted} />{/if}
{:else}
  {#if !led}<div class="top walk">
    <button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("spacedock.fits.back") : t("kit.close")}</button>
    <MountWalk {ship} {at} {onmount} />
  </div>{/if}
  {#if found}
    {#if !led}<p class="sub">{ship.name}</p>{/if}
    <!-- (The row over it says it already, in the list of mounts.) -->
    <h2 class="display" class:heard={led}>{timesName(n, mountName(found.mount))}</h2>
    <p class="sub now"><span>{there}</span>{#if can && own}<button type="button" class="set-btn small" disabled={dock.busy || !chosen.length} onclick={(e) => fit("", e)}>{t("spacedock.fit.out", { many: each.many, n: each.n })}</button>{/if}{#if can && found.mount.changed && stock !== null && stock !== own?.cls}<button type="button" class="set-btn small" disabled={dock.busy || !chosen.length} title={t("spacedock.fit.stock_title")} onclick={(e) => fit(stock!, e)}>{t("spacedock.fit.stock")}</button>{/if}</p>
    {#if adds && wants.length}<p><button type="button" class="set-btn small" onclick={() => onlist(spots)}>{t("spacedock.list.add")}</button></p>{/if}
    {@render which()}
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
    {#if all.length > 1}<input class="set-input find" type="search" placeholder={t("spacedock.fits.find")} aria-label={t("spacedock.fits.find")} autocomplete="off" spellcheck="false" enterkeyhint="search" bind:value={q} use:typing={(field) => ontype?.(field)} />{/if}
    <div class="sorting">
      <span class="note" aria-live="polite">{counted}</span>
      {#if choices}<select class="set-select" aria-label={t("spacedock.only.label")} value={sole} onchange={(e) => (only = e.currentTarget.value)}><option value="">{choices.any}</option>{#each choices.all as c (c)}<option value={c}>{sortName(c)}</option>{/each}</select>{/if}
      <label class="sort"><span class="label">{t("spacedock.sort.label")}</span> <select class="set-select" value={sort} onchange={(e) => (by = e.currentTarget.value)}>{#each sorts as s (s.id)}<option value={s.id}>{s.label}</option>{/each}</select></label>
    </div>
    {#if !fits.prices}
      <p class="note">{t("spacedock.fits.no_prices")} <button type="button" class="set-btn small" onclick={() => pickTool("finder")}>{t("spacedock.fits.open", { tool: toolName("finder") })}</button></p>
    {/if}
    {#if !some.length}<p class="none">{t("spacedock.fits.find_none")}</p>{/if}
    {#each inShops as p (p.id)}{@render row(p)}{/each}
    {#if others.length}
      {#if fits.prices}
        <details bind:open={() => unfolded, (on) => on !== unfolded && (unsold = on)}>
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
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--line);
  }
  .acts,
  .which {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .which {
    margin-bottom: 10px;
  }
  .news {
    position: sticky;
    top: calc(var(--top-h, 46px) + 4px + var(--safe-top)); /* the top bar's foot, on a phone */
    z-index: 1;
  }
  .nofit {
    grid-template-columns: minmax(0, 1fr);
  }
  .walk {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    min-width: 0;
  }
  .heard {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  .parts {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    margin-left: auto;
  }
  .parts .num {
    min-width: 4.6em;
    text-align: center;
  }
  .near {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 10px;
  }
  .find {
    width: 100%;
    margin-bottom: 8px;
  }
  .sorting > .note {
    flex: 1 1 auto;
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
  /* On a phone, in a language whose words are longer than English's, a part's figures get the
     row's whole width, under the price too: beside the price and a long word on the button, the
     column its name has is narrower than one figure (never in English: spec decision 343.1). */
  :global(:root:not([lang="en"]) .shop.single) .withadd > .item {
    row-gap: 2px;
  }
  :global(:root:not([lang="en"]) .shop.single) .withadd > .item > .what {
    display: contents;
  }
  :global(:root:not([lang="en"]) .shop.single) .withadd > .item > .what > * {
    grid-column: 1;
  }
  :global(:root:not([lang="en"]) .shop.single) .withadd > .item > .what > .figs {
    grid-column: 1 / -1;
  }
  :global(:root:not([lang="en"]) .shop.single) .withadd > .item > .cost {
    grid-column: 2;
    grid-row: 1 / span 2;
  }
</style>
