<script lang="ts">
  // What goes on the picked mount (decision 378.2): what's there now, what shops sell, then what
  // nobody sells. A part opens here too: its shops as in the Market, or what it does.
  import { untrack } from "svelte";
  import { age, finderItem, price, whereabouts, type FinderItem } from "../../../lib/finder.svelte";
  import { lists } from "../../../lib/lists.svelte";
  import type { Prefs } from "../../../lib/prefs.svelte";
  import { addParts, shopping, target, type ForShip } from "../../../lib/shopping.svelte";
  import { changeDock, dock } from "../../../lib/spacedock.svelte";
  import { dockFits, figures, findMount, gradeSaid, howMany, inOrder, inShort, mountName, sidesSaid, sortOf, sortParts, sortsFor, sortsOf, wantedAt, type DockShip, type FitPart, type Fitting } from "../../../lib/spacedock";
  import { pickTool } from "../../../lib/tools.svelte";
  import AddingTo from "../shopping/AddingTo.svelte";
  import FinderDetail from "../finder/FinderDetail.svelte";
  import ItemText from "../ItemText.svelte";
  import PartStats from "../PartStats.svelte";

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
    /** A part went in: into which loadout, and one of its places, to keep open. */
    onfit: (loadout: string, spot: string) => void;
    part: string; now: number; where: string; prefs: Prefs; back: boolean; adds: boolean; onmount: (at: string) => void; onclose: () => void } = $props();

  let fits = $state.raw<Fitting | null>(null);
  let failed = $state("");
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
      (f) => ((fits = f), (failed = "")),
      (e: Error) => e.name !== "AbortError" && (failed = e.message),
    );
    return () => stop.abort();
  });

  const found = $derived(findMount(ship.mounts, at));
  const own = $derived(found?.mount.has ?? null);
  const n = $derived(found ? howMany(found) : 1);
  /** The mounts it's on and those on it, to go to from here: the ship's other boxes aren't shown. */
  const near = $derived(found ? [...found.around.map((m) => ({ m, said: "It's on" })), ...found.mount.on.map((m) => ({ m, said: "On it" }))].filter((x) => !x.m.fixed) : []);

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
  async function fit(to: string) {
    const [first] = chosen;
    const made = await changeDock({ action: "fit", at: chosen, part: to, ...(loadout ? { id: loadout } : { cls, ...(mine ? { ship: mine } : {}) }) });
    if (made) onfit(made, first);
  }
  /** Back to what the ship comes with there: a part it has, or nothing. */
  const stock = $derived(fits?.at === at ? (fits.parts.find((p) => p.stock)?.cls ?? null) : null);
  const wants = $derived(loadout ? wantedAt(ship.wants, spots) : []);
  /** All of its mounts, to go through. */
  const every = $derived(inOrder(ship.mounts));
  const here = $derived(every.findIndex((x) => x.mount.at === at));
  const go = (by: number) => onmount(every[(here + by + every.length) % every.length].mount.at);
  const each = $derived(chosen.length > 1 ? ` ${chosen.length}` : "");

  const all = $derived(fits?.parts ?? []);
  const sorts = $derived(sortsFor(all));
  let by = $state("");
  const sort = $derived(sorts.some((s) => s.id === by) ? by : sorts[0].id);
  const got = (p: FitPart) => !!p.sold?.ways.length;
  // One damage or class (decision 397.1); on a mount that hasn't it, all of them again.
  const choices = $derived(sortsOf(all));
  let only = $state("");
  const sole = $derived(choices?.all.includes(only) ? only : "");
  const some = $derived(sole ? all.filter((p) => sortOf(p) === sole) : all);
  const inShops = $derived(sortParts(some.filter(got), sort));
  const others = $derived(sortParts(some.filter((p) => !got(p)), sort));
  // Opened by itself where there's nothing else; from then on it's as the player leaves it.
  let unsold = $state(false);
  let looked = "";
  $effect(() => {
    if (!fits || looked === fits.at) return;
    looked = fits.at;
    unsold = untrack(() => !inShops.length);
  });
  const open = $derived(all.find((p) => p.id === part) ?? null);
  // Through the parts, as they're listed.
  const order = $derived([...inShops, ...others]);
  const nth = $derived(open ? order.findIndex((p) => p.id === open.id) : -1);
  const step = (by: number) => (part = order[(nth + by + order.length) % order.length].id);
  const fitted = $derived(open && own && !open.now ? { name: own.name, stats: own.stats } : null);

  let item = $state.raw<FinderItem | null>(null);
  let itemFailed = $state("");
  const listed = $derived(open?.listed ? open.id : "");
  $effect(() => {
    void spot;
    void fetched;
    const id = listed;
    itemFailed = "";
    // The one that's open stays until the next is here, so going through them doesn't blink.
    if (!id) return void (item = null);
    const stop = new AbortController();
    finderItem(id, stop.signal).then(
      (i) => (item = i),
      (e: Error) => e.name !== "AbortError" && ((item = null), (itemFailed = e.message)),
    );
    return () => stop.abort();
  });
</script>

{#snippet fitButton(p: FitPart, big: boolean)}
  {#if can}<button type="button" class="set-btn" class:small={!big} class:primary={big} disabled={dock.busy || !chosen.length || (p.now && chosen.length === spots.length)} aria-label="Fit {p.name}" onclick={() => fit(p.cls)}>{p.now && chosen.length === spots.length ? "Fitted" : `Fit${each}`}</button>{/if}
{/snippet}

{#snippet through()}
  {#if order.length > 1 && nth >= 0}
    <span class="parts" role="group" aria-label="Go through the parts">
      <button type="button" class="set-btn small" aria-label="The part before" onclick={() => step(-1)}>‹</button>
      <span class="sub num">{nth + 1} of {order.length}</span>
      <button type="button" class="set-btn small" aria-label="The next part" onclick={() => step(1)}>›</button>
    </span>
  {/if}
{/snippet}

{#snippet which()}
  {#if can && spots.length > 1}
    <div class="which" role="group" aria-label="Which of them">
      <span class="label">Change</span>
      {#each spots as s, i (s)}<button type="button" class="set-btn small" class:on={!without.includes(s)} aria-pressed={!without.includes(s)} onclick={() => (without = without.includes(s) ? without.filter((x) => x !== s) : [...without, s])}>{said[i]}</button>{/each}
    </div>
  {/if}
{/snippet}

{#snippet row(p: FitPart)}
  <div class="withadd" class:nofit={!can}>
  <button type="button" class="item" data-part={p.id} onclick={() => (part = p.id)}>
    <span class="what">
      <span class="name">{p.name}</span>
      <span class="sub">{[`S${p.size}`, gradeSaid(p), p.now ? "On it now" : "", p.stock ? "Comes with it" : "", p.have ? `You have ${p.have > 1 ? p.have : "one"}` : "", p.wanted ? "On a list" : "", p.sold?.near ? `${p.sold.near.shop}, ${whereabouts(p.sold.near)}` : ""].filter(Boolean).join(" · ")}</span>
      <span class="figs">
        {#each figures(p, p.now ? null : own) as f (f.key)}
          <span class="fig" class:good={f.beside > 0} class:bad={f.beside < 0}
            ><span class="label">{back ? inShort(f.label) : f.label}</span> <span class="num">{f.value}</span>{#if f.beside}<span aria-label={f.beside > 0 ? "better than what's on it" : "worse than what's on it"} role="img">{f.beside > 0 ? "▲" : "▼"}</span>{/if}</span
          >
        {/each}
      </span>
    </span>
    {#if p.sold?.near}
      <span class="cost">
        <span class="price num">{price(p.sold.near.price)}</span>
        <span class="sub num" class:late={p.sold.near.old}>{age(p.sold.near.t, now)}</span>
        {#if p.sold.low !== null && p.sold.low < p.sold.near.price}<span class="sub num">from {price(p.sold.low)}</span>{/if}
      </span>
    {:else if p.sold?.ways.includes("craft")}<span class="chip waychip craft">Craft</span>{/if}
  </button>
  {@render fitButton(p, false)}
  </div>
{/snippet}

{#if open?.listed}
  <div class="top acts">{@render fitButton(open, true)}{#if adds}<AddingTo />{/if}{@render through()}</div>
  {@render which()}
  <FinderDetail {item} failed={itemFailed} {now} {prefs} patch={lists.state?.patch ?? null} back {adds} forShip={of} {fitted} way="" onclose={() => (part = "")} />
{:else if open}
  <!-- As over a part that's sold, so the way to the next one stays under the mouse. -->
  <div class="top acts">{@render fitButton(open, true)}{#if adds}<AddingTo />{/if}{@render through()}</div>
  {@render which()}
  <div class="top"><button type="button" class="set-btn" onclick={() => (part = "")}>Back to the results</button></div>
  <p class="sub">{found ? mountName(found.mount) : ""}</p>
  <h2 class="display">{open.name}</h2>
  <ItemText name={open.name} id={open.id} />
  <p class="sub">{fits?.prices ? "Not sold in any shop UEX knows." : "Switch on the Market's price lists to see whether a shop sells it."}</p>
  {#if adds}
    {@const n = Math.max(1, chosen.length)}
    <div class="top acts"><button type="button" class="set-btn" disabled={shopping.busy} onclick={() => addParts([{ cls: open.cls, n }], of, target(shopping.part, shopping.list)?.id ?? null)}>Add {n > 1 ? `${n} ` : ""}to a list</button></div>
  {/if}
  {#if open.stats}<PartStats stats={open.stats} {fitted} />{/if}
{:else}
  <div class="top walk">
    <button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? "Back to the ship" : "Close"}</button>
    {#if every.length > 1 && here >= 0}
      <span class="through">
        <button type="button" class="set-btn small" aria-label="The mount before" onclick={() => go(-1)}>‹</button>
        <select class="set-select" aria-label="Mount" value={at} onchange={(e) => onmount(e.currentTarget.value)}>
          {#each every as x (x.mount.at)}<option value={x.mount.at}>{"\u00a0\u00a0".repeat(x.deep)}{x.mount.n > 1 ? `${x.mount.n} × ` : ""}{mountName(x.mount)}{x.mount.has?.name ? `: ${x.mount.has.name}` : ""}</option>{/each}
        </select>
        <button type="button" class="set-btn small" aria-label="The next mount" onclick={() => go(1)}>›</button>
      </span>
    {/if}
  </div>
  {#if found}
    <p class="sub">{ship.name}</p>
    <h2 class="display">{n > 1 ? `${n} × ` : ""}{mountName(found.mount)}</h2>
    <p class="sub now">{own ? `${ship.whole && loadout ? "On it now:" : "Comes with"} ${own.name || "a part your game files don't name"}` : found.mount.unknown ? "Something your game files don't name is there" : loadout ? "Nothing on it" : "Comes empty"}{#if can && own}<button type="button" class="set-btn small out" disabled={dock.busy || !chosen.length} onclick={() => fit("")}>Take{each} out</button>{/if}{#if can && found.mount.changed && stock !== null && stock !== own?.cls}<button type="button" class="set-btn small out" disabled={dock.busy || !chosen.length} title="What the ship comes with there" onclick={() => fit(stock!)}>Back to stock</button>{/if}</p>
    {#if adds && wants.length}<p><button type="button" class="set-btn small" onclick={() => onlist(spots)}>Add to a list…</button></p>{/if}
    {@render which()}
  {/if}
  {#if near.length}
    <div class="near">
      {#each near as x (x.m.at)}<button type="button" class="set-btn small" onclick={() => onmount(x.m.at)}><span class="label">{x.said}</span> {x.m.has?.name || mountName(x.m)}</button>{/each}
    </div>
  {/if}
  {#if failed}
    <p class="set-alert warn">{failed}</p>
  {:else if !fits}
    <p class="note">Looking up what fits…</p>
  {:else if !all.length}
    <p class="none">Starglance can't tell what goes here, so it doesn't guess.</p>
  {:else}
    <div class="sorting">
      <span class="note" aria-live="polite">{sole ? `${some.length} of ` : ""}{all.length} part{all.length === 1 ? "" : "s"} fit{all.length === 1 ? "s" : ""}{inShops.length && others.length ? `, ${inShops.length} you can buy or craft` : ""}</span>
      {#if choices}<select class="set-select" aria-label="Show" value={sole} onchange={(e) => (only = e.currentTarget.value)}><option value="">{choices.any}</option>{#each choices.all as c (c)}<option value={c}>{c}</option>{/each}</select>{/if}
      <label class="sort"><span class="label">Sort</span> <select class="set-select" value={sort} onchange={(e) => (by = e.currentTarget.value)}>{#each sorts as s (s.id)}<option value={s.id}>{s.label}</option>{/each}</select></label>
    </div>
    {#if !fits.prices}
      <p class="note">There are no prices yet. <button type="button" class="set-btn small" onclick={() => pickTool("finder")}>Open the Market</button></p>
    {/if}
    {#each inShops as p (p.id)}{@render row(p)}{/each}
    {#if others.length}
      {#if fits.prices}
        <details bind:open={unsold}>
          <summary>{others.length} not sold in any shop UEX knows</summary>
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
  .out {
    margin-left: 10px;
  }
  .nofit {
    grid-template-columns: minmax(0, 1fr);
  }
  .walk,
  .through {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }
  .walk {
    flex-wrap: wrap;
    justify-content: space-between;
  }
  .through {
    flex: 0 1 320px;
  }
  .through select {
    flex: 1;
    min-width: 0;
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
</style>
