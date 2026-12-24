<script lang="ts">
  // The Finder's page (decision 287.3): a shop's layout. Sections and filters, the results,
  // and the picked item's prices, each scrolling on its own on a big screen; with less room
  // the sections become a list, and on a phone the filters fold away and the picked item
  // takes the page. With nothing looked for it shows the sections (decision 287.6). The agent
  // searches (lib/finder.svelte.ts); only the PC switches it on or off (decision 287.2).
  import { untrack } from "svelte";
  import {
    age,
    finderItem,
    PAGE,
    price,
    query,
    searchFinder,
    whereabouts,
    type FinderItem,
    type FinderResults,
    type Sort,
    type Way,
  } from "../../../lib/finder.svelte";
  import { lists, openLists, switchUex, UEX_URL } from "../../../lib/lists.svelte";
  import { phone } from "../../../lib/phone.svelte";
  import { view } from "../../../lib/remote.svelte";
  import type { ToolHostInfo } from "../../../lib/tools.svelte";
  import Ask from "../../settings/Ask.svelte";
  import Group from "../../settings/Group.svelte";
  import Row from "../../settings/Row.svelte";
  import Seg from "../../settings/Seg.svelte";
  import FinderDetail from "./FinderDetail.svelte";

  // It keeps no records, so its state is empty (decision 287.5).
  let { host }: { state?: unknown; host: ToolHostInfo } = $props();
  const now = $derived(host.now);
  /** Changes when the player gets somewhere else, so "nearest" is asked for again. */
  const where = $derived(host.where);
  /** The view fills the screen, and each part scrolls on its own (decision 293.4). */
  const framed = $derived(host.framed);
  const socket = $derived(host.socket);

  const s = $derived(lists.state);
  let failed = $state("");

  // Asked for on opening and when the agent is back. That's also when the PC checks
  // whether its lists are due.
  $effect(() => {
    if (socket !== "open") return;
    openLists("finder").then(
      () => (failed = ""),
      (e: Error) => (failed = e.message),
    );
  });

  let switching = $state(false);
  async function set(on: boolean) {
    switching = true;
    failed = "";
    try {
      await switchUex(on, "finder");
      if (!on) picked = null;
    } catch (e) {
      failed = (e as Error).message;
    } finally {
      switching = false;
    }
  }

  // ---------------------------------------------------------------- results
  let results = $state.raw<FinderResults | null>(null);
  let searchFailed = $state("");
  let more = $state(false);
  let list = $state<HTMLElement>();
  const asked = $derived(JSON.stringify(query));
  let lastAsked = "";

  $effect(() => {
    if (!s?.ready) {
      results = null;
      return;
    }
    void s.uex.fetched;
    void where;
    const next = asked;
    const changed = next !== lastAsked;
    const typing = changed && lastAsked !== "" && JSON.parse(lastAsked).q !== query.q;
    const stop = new AbortController();
    const timer = setTimeout(
      () => {
        lastAsked = next;
        searchFinder({ ...query }, 0, stop.signal).then(
          (r) => {
            results = r;
            searchFailed = "";
            if (changed) list?.scrollTo({ top: 0 });
          },
          (e: Error) => {
            if (e.name !== "AbortError") searchFailed = e.message;
          },
        );
      },
      typing ? 150 : 0,
    );
    return () => {
      clearTimeout(timer);
      stop.abort();
    };
  });

  async function showMore() {
    const from = results;
    if (!from || more) return;
    more = true;
    try {
      const next = await searchFinder({ ...query }, from.rows.length, new AbortController().signal);
      // Only when nothing else was asked for meanwhile.
      if (results === from) results = { ...from, total: next.total, rows: [...from.rows, ...next.rows] };
    } catch (e) {
      searchFailed = (e as Error).message;
    } finally {
      more = false;
    }
  }

  const located = $derived(results?.located ?? false);
  const narrowed = $derived(!!(query.q.trim() || query.section || query.way || query.here));
  /** With nothing looked for, the sections to pick from. */
  const browse = $derived(results?.sections?.length ? results.sections : null);
  let root = $state<HTMLElement>();
  function section(name: string, category = "") {
    query.section = name;
    query.category = category;
  }
  /** From the sections shown as results: what's picked starts at the top, on a page too. */
  function enter(name: string, category = "") {
    section(name, category);
    if (!framed) root?.scrollIntoView({ block: "start" });
  }
  function clear() {
    Object.assign(query, { q: "", section: "", category: "", way: "", here: false });
  }

  // ---------------------------------------------------------------- the picked item
  let picked = $state<string | null>(null);
  let item = $state.raw<FinderItem | null>(null);
  let itemFailed = $state("");
  $effect(() => {
    const id = picked;
    void where;
    void s?.uex.fetched;
    if (!id) {
      item = null;
      itemFailed = "";
      return;
    }
    const stop = new AbortController();
    finderItem(id, stop.signal).then(
      (i) => {
        item = i;
        itemFailed = "";
      },
      (e: Error) => {
        if (e.name === "AbortError") return;
        item = null;
        itemFailed = e.message;
      },
    );
    return () => stop.abort();
  });
  function pick(id: string) {
    picked = picked === id ? null : id;
  }
  function onkeydown(e: KeyboardEvent) {
    if (e.key !== "Escape" || !picked || e.defaultPrevented) return;
    // Esc in a search with something in it clears that first, as search fields do.
    if (e.target instanceof HTMLInputElement && e.target.value) return;
    const back = picked;
    picked = null;
    queueMicrotask(() => untrack(() => list?.querySelector<HTMLElement>(`[data-id="${back}"]`)?.focus()));
  }

  // ---------------------------------------------------------------- how much room there is
  let width = $state(0);
  const single = $derived(phone.on || (width > 0 && width < 700));
  const aside = $derived(!single && width >= 1000);
  const listShown = $derived(!single || !picked);
  // On a phone the filters fold behind a button, which says how many are on.
  let unfolded = $state(false);
  const filtersOn = $derived((query.way ? 1 : 0) + (query.here ? 1 : 0));

  const SORTS: { id: Sort; label: string }[] = [
    { id: "near", label: "Nearest" },
    { id: "price", label: "Cheapest" },
    { id: "name", label: "A–Z" },
  ];
  const WAYS: { id: "" | Way; label: string }[] = [
    { id: "", label: "Any" },
    { id: "buy", label: "Buy" },
    { id: "rent", label: "Rent" },
  ];
  const chosen = $derived(query.section ? `${query.section}|${query.category}` : "");
</script>

<svelte:window {onkeydown} />

{#snippet filters()}
  <div class="field">
    <span class="label">Get it by</span>
    <Seg label="Get it by" options={WAYS} bind:value={query.way} fill />
  </div>
  <button
    type="button"
    class="set-btn here"
    class:on={query.here}
    aria-pressed={query.here}
    disabled={!located && !query.here}
    title={located || query.here ? undefined : "Starglance doesn't know where you are right now."}
    onclick={() => (query.here = !query.here)}>Sold where you are</button
  >
{/snippet}

{#snippet off()}
  <Ask
    class="set-btn small"
    label="Switch UEX's prices off"
    question="Stop using UEX's price lists, in every tool, and delete them from this PC?"
    yes="Switch it off"
    onyes={() => set(false)}
  />
{/snippet}

<div class="finder" class:single class:page={framed} bind:clientWidth={width} bind:this={root}>
  {#if !s}
    <p class="wait">{failed || (socket === "open" ? "Waiting for the agent…" : view.remote ? "Can't reach the PC." : "Can't reach the agent.")}</p>
  {:else if !s.uex.on}
    <div class="set-page intro">
      <Group title="Finder" note="Search ship parts, weapons, armor, and ships, and see where each one is sold or rented, nearest to you first.">
        <Row
          label="Public price lists from UEX"
          hint="Your PC downloads the public price lists of uexcorp.space, a community site where players report prices, and searches them itself. UEX sees that a PC running Starglance took a list. It never sees what you look for or where you are. Other tools that show prices will use the same lists."
        >
          {#if !view.remote}
            <button type="button" class="set-btn primary" disabled={switching} onclick={() => set(true)}>Switch it on</button>
          {/if}
          {#snippet more()}
            {#if view.remote}<p class="small">You can switch this on at the PC.</p>{/if}
            {#if failed}<p class="set-alert warn">{failed}</p>{/if}
          {/snippet}
        </Row>
      </Group>
    </div>
  {:else if !s.ready}
    <div class="set-page intro">
      <Group title="Finder">
        <Row
          label={s.uex.fetching ? "Downloading the price lists…" : "No price lists yet"}
          hint={s.uex.fetching ? "This takes a few seconds." : `${s.uex.error ?? "They haven't been downloaded"}. Starglance tries again in a while, when you open the Finder.`}
        >
          {#if !view.remote}<button type="button" class="set-btn" disabled={switching} onclick={() => set(false)}>Switch it off</button>{/if}
        </Row>
      </Group>
    </div>
  {:else}
    {#if listShown}
      <div class="bar">
        <input
          class="set-input search"
          type="search"
          placeholder="Search items and ships"
          aria-label="Search items and ships"
          autocomplete="off"
          spellcheck="false"
          bind:value={query.q}
        />
        <p class="source small">
          Prices from <a href={UEX_URL} target="_blank" rel="noopener noreferrer">UEX</a>, reported by players{#if s.uex.fetched}. Downloaded {age(s.uex.fetched, now) === "today" ? "today" : `${age(s.uex.fetched, now)} ago`}{/if}.
          {#if s.uex.fetching}Updating…{:else if s.uex.error}<span class="warn">{s.uex.error}, so this copy stays for now.</span>{/if}
        </p>
        {#if !aside && !view.remote}{@render off()}{/if}
      </div>
    {/if}

    <div class="cols" class:aside class:open={!!picked && !single}>
      {#if aside}
        <nav class="card panel-frame side" aria-label="Sections and filters">
          {@render filters()}
          <div class="field">
            <span class="label">Sections</span>
            <button type="button" class="sec" class:on={!query.section} aria-current={!query.section} onclick={() => section("")}><span>Everything</span></button>
            {#each s.sections as sec (sec.name)}
              <button
                type="button"
                class="sec"
                class:on={query.section === sec.name && !query.category}
                aria-expanded={sec.categories.length > 1 ? query.section === sec.name : undefined}
                onclick={() => section(sec.name)}><span>{sec.name}</span><span class="n num">{sec.n}</span></button
              >
              {#if query.section === sec.name && sec.categories.length > 1}
                {#each sec.categories as c (c.name)}
                  <button type="button" class="sec sub" class:on={query.category === c.name} onclick={() => section(sec.name, c.name)}
                    ><span>{c.name}</span><span class="n num">{c.n}</span></button
                  >
                {/each}
              {/if}
            {/each}
          </div>
          {#if !view.remote}<div class="off">{@render off()}</div>{/if}
        </nav>
      {/if}

      {#if listShown}
        <section class="card panel-frame results" aria-label="Results">
          <div class="head">
            {#if !aside}
              <div class="pickers">
                <select class="set-select" aria-label="Section" value={chosen} onchange={(e) => section(...(e.currentTarget.value.split("|") as [string, string?]))}>
                  <option value="">Everything</option>
                  {#each s.sections as sec (sec.name)}
                    <option value="{sec.name}|">{sec.name} ({sec.n})</option>
                    {#if sec.categories.length > 1}
                      {#each sec.categories as c (c.name)}<option value="{sec.name}|{c.name}">&nbsp;&nbsp;{c.name} ({c.n})</option>{/each}
                    {/if}
                  {/each}
                </select>
                {#if single}
                  <button type="button" class="set-btn fold" class:on={filtersOn > 0} aria-expanded={unfolded} aria-controls="finder-filters" onclick={() => (unfolded = !unfolded)}
                    >{filtersOn ? `Filters: ${filtersOn} on` : "Filters"}</button
                  >
                {/if}
              </div>
              {#if !single || unfolded}<div class="tight" id="finder-filters">{@render filters()}</div>{/if}
            {/if}
            <div class="row">
              <h2 class="title">{query.category || query.section || "Everything"} <span class="muted num" aria-live="polite">{results ? price(results.total) : ""}</span></h2>
              {#if !browse}<Seg label="Sort by" options={SORTS} bind:value={query.sort} />{/if}
            </div>
            {#if results && !browse && !located && query.sort === "near"}
              <p class="small">Starglance doesn't know where you are right now, so the lowest price comes first.</p>
            {/if}
            {#if searchFailed}<p class="set-alert warn">{searchFailed}</p>{/if}
          </div>
          <div class="list" bind:this={list}>
            {#if browse}
              {#each browse as sec (sec.name)}
                <div class="sect">
                  <button type="button" class="item whole" onclick={() => enter(sec.name)}>
                    <span class="what">
                      <span class="name">{sec.name}</span>
                      {#if single && sec.categories.length > 1}<span class="sub">{sec.categories.map((c) => c.name).join(", ")}</span>{/if}
                    </span>
                    <span class="sub num">{price(sec.n)}</span>
                  </button>
                  {#if !single && sec.categories.length > 1}
                    <div class="cats">
                      {#each sec.categories as c (c.name)}
                        <button type="button" class="set-btn small" onclick={() => enter(sec.name, c.name)}>{c.name} <span class="muted num">{price(c.n)}</span></button>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/each}
            {:else}
              {#each results?.rows ?? [] as r (r.id)}
                <button type="button" class="item" class:on={picked === r.id} aria-pressed={picked === r.id} data-id={r.id} onclick={() => pick(r.id)}>
                  <span class="what">
                    <span class="name">{r.name}</span>
                    <span class="sub">{r.category}{#if r.ways.includes("rent")}<span class="chip way">{r.ways.length > 1 ? "Buy or rent" : "Rent"}</span>{/if}</span>
                    <span class="sub">{r.near.shop}, {whereabouts(r.near)}</span>
                  </span>
                  <span class="cost">
                    <span class="price num">{price(r.near.price)}</span>
                    <span class="sub num" class:warn={r.near.old}>{age(r.near.t, now)}</span>
                    {#if r.low < r.near.price}<span class="sub num">from {price(r.low)}</span>{/if}
                  </span>
                </button>
              {:else}
                {#if results}
                  <p class="none">
                    {query.here ? "Nothing like that is sold where you are." : "Nobody sells anything like that, as far as UEX knows."}
                    {#if narrowed}<button type="button" class="set-btn small" onclick={clear}>Start over</button>{/if}
                  </p>
                {/if}
              {/each}
              {#if results && results.rows.length < results.total}
                <div class="more">
                  <button type="button" class="set-btn" disabled={more} onclick={showMore}>Show {Math.min(PAGE, results.total - results.rows.length)} more</button>
                </div>
              {/if}
            {/if}
          </div>
        </section>
      {/if}

      {#if picked}
        <section class="card panel-frame detail" aria-label="The picked item">
          <FinderDetail {item} failed={itemFailed} {now} patch={s.patch} back={single} onclose={() => (picked = null)} />
        </section>
      {/if}
    </div>
  {/if}
</div>

<style>
  .finder {
    display: flex;
    flex-direction: column;
    gap: var(--gap);
    min-width: 0;
    min-height: 0;
  }
  .finder.page {
    flex: 1;
  }
  .wait,
  .none {
    color: var(--text-3);
    text-align: center;
  }
  .wait {
    margin-top: 18vh;
  }
  .none {
    padding: 32px 12px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
    grid-column: 1 / -1;
  }
  .intro {
    width: min(100%, 760px);
    margin: 14px auto;
  }
  p.small {
    margin: 0;
    font-size: 0.78rem;
    color: var(--text-3);
  }
  p.small a {
    color: var(--accent);
  }
  .muted {
    color: var(--text-3);
    font-weight: 400;
  }
  .warn {
    color: var(--warn);
  }
  .bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 14px;
  }
  .search {
    flex: 1 1 260px;
    max-width: 520px;
    padding: 8px 10px;
    font-size: 0.9rem;
  }
  .single .search {
    max-width: none;
  }
  .source {
    flex: 1 1 240px;
  }

  /* The columns: a frame as tall as the page leaves, each part scrolling on its own. */
  .cols {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--gap);
  }
  .cols.open {
    grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr);
  }
  .cols.aside {
    grid-template-columns: 230px minmax(0, 1fr);
  }
  .cols.aside.open {
    grid-template-columns: 230px minmax(0, 1.15fr) minmax(0, 1fr);
  }
  .card {
    min-width: 0;
    min-height: 0;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 12px;
  }
  .side,
  .detail {
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-gutter: stable;
  }
  .side {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .field {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .field > .label {
    margin-bottom: 3px;
  }
  .here {
    justify-content: center;
  }
  .off {
    margin-top: auto;
  }
  .sec {
    all: unset;
    box-sizing: border-box;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    padding: 5px 8px;
    border-radius: var(--radius-sm);
    color: var(--text-2);
    font-size: 0.84rem;
    cursor: pointer;
  }
  .sec.sub {
    padding-left: 20px;
    font-size: 0.8rem;
  }
  .sec .n {
    color: var(--text-3);
    font-size: 0.74rem;
  }
  @media (hover: hover) {
    .sec:hover,
    .item:hover {
      background: var(--panel-2);
      color: var(--text);
    }
  }
  .sec.on {
    background: var(--accent-dim);
    color: var(--text);
    font-weight: 600;
  }
  .sec:focus-visible,
  .item:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }

  .results {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding-bottom: 0;
  }
  .head {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .pickers {
    display: flex;
    gap: 8px;
  }
  .pickers > select {
    flex: 1 1 auto;
    min-width: 0;
  }
  .fold {
    flex: none;
  }
  .tight {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: 8px;
  }
  .tight .field {
    flex: 1 1 180px;
  }
  .tight .here {
    flex: 1 1 150px;
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 6px 12px;
  }
  .title {
    margin: 0;
    font-size: 0.98rem;
  }
  .list {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-gutter: stable;
    margin: 0 -6px;
    padding-bottom: 8px;
    border-top: 1px solid var(--line);
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr));
    grid-auto-rows: max-content;
    gap: 0 10px;
  }
  .item {
    all: unset;
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 4px 12px;
    padding: 9px 8px;
    border-bottom: 1px solid var(--line);
    cursor: pointer;
  }
  .item.on {
    background: var(--accent-dim);
    box-shadow: inset 3px 0 0 var(--accent);
  }
  .sect {
    border-bottom: 1px solid var(--line);
  }
  .item.whole {
    width: 100%;
    align-items: center;
    border-bottom: 0;
  }
  .cats {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    padding: 0 8px 12px;
  }
  .what,
  .cost {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
  }
  .cost {
    align-items: flex-end;
    text-align: right;
  }
  .name {
    color: var(--text);
    font-size: 0.9rem;
    font-weight: 600;
    overflow-wrap: anywhere;
  }
  .price {
    color: var(--text);
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 0.98rem;
  }
  .sub {
    color: var(--text-3);
    font-size: 0.76rem;
  }
  .sub.warn {
    color: var(--warn);
  }
  .way {
    margin-left: 6px;
    padding: 1px 5px;
  }
  .more {
    grid-column: 1 / -1;
    display: flex;
    justify-content: center;
    padding: 12px;
  }

  /* A phone, or a window too short to share, is one page that scrolls, not a frame. */
  .finder:not(.page) .side,
  .finder:not(.page) .detail,
  .finder:not(.page) .list {
    overflow: visible;
  }
  @media (pointer: coarse) {
    .sec {
      min-height: 44px;
    }
    .search {
      min-height: 44px;
    }
  }
</style>
