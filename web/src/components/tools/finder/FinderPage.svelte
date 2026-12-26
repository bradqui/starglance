<script lang="ts">
  // The Market's page (decision 287.3): a shop's layout. Sections and filters, the results,
  // and the picked item's prices, each scrolling on its own on a big screen; with less room
  // the sections become a list, and on a phone the filters fold away and the picked item
  // takes the page. With nothing looked for it shows the sections (decision 287.6). The agent
  // searches (lib/finder.svelte.ts); only the PC switches it on or off (decision 287.2).
  import { untrack } from "svelte";
  import {
    age,
    finderItem,
    finderShips,
    forgetRecent,
    goOn,
    PAGE,
    pickable,
    picked,
    price,
    query,
    recent,
    searchFinder,
    viewed,
    whereabouts,
    type FinderItem,
    type FinderRow,
    type FinderResults,
    type FitShips,
    type Get,
    type Shop,
    type Sort,
  } from "../../../lib/finder.svelte";
  import { FLEETYARDS_URL, lists, openLists, switchMounts, switchUex, UEX_URL } from "../../../lib/lists.svelte";
  import { lootLine } from "../../../lib/loot";
  import { phone } from "../../../lib/phone.svelte";
  import { view } from "../../../lib/remote.svelte";
  import { addToList, changeShopping, listedIds, shopping, wantedOn, type ShoppingPart } from "../../../lib/shopping.svelte";
  import type { ToolHostInfo } from "../../../lib/tools.svelte";
  import Ask from "../../settings/Ask.svelte";
  import Group from "../../settings/Group.svelte";
  import Row from "../../settings/Row.svelte";
  import Seg from "../../settings/Seg.svelte";
  import AddingTo from "../shopping/AddingTo.svelte";
  import Said from "../Said.svelte";
  import SectionTile from "../SectionTile.svelte";
  import FinderDetail from "./FinderDetail.svelte";
  import "../shop.css";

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
  /** How many things are crafted: more to find once the PC has read them. */
  const recipes = $derived(s?.recipes ?? 0);
  /** And how many are loot, the same way. */
  const loot = $derived(s?.loot ?? 0);

  // Asked for on opening and when the agent is back. That's also when the PC checks
  // whether its lists are due.
  $effect(() => {
    if (socket !== "open") return;
    openLists("finder").then(
      () => (failed = ""),
      (e: Error) => (failed = e.message),
    );
  });

  // Off deletes the lists, and what was viewed from them, on every device that hears it.
  $effect(() => {
    if (s && !s.uex.on && recent.ids.length) forgetRecent();
  });

  // ---------------------------------------------------------------- what goes on a ship
  let fleet = $state.raw<FitShips>({ ships: [], yours: [] });
  /** Changes when the PC has read them from the game's files. */
  const known = $derived(s?.ships ?? 0);
  $effect(() => {
    if (!known || socket !== "open") return;
    const stop = new AbortController();
    finderShips(stop.signal).then(
      (f) => (fleet = f),
      () => {}, // the rest of the Market works without
    );
    return () => stop.abort();
  });
  const yours = $derived(fleet.ships.filter((x) => fleet.yours.includes(x.cls)));
  const fitsOn = $derived(fleet.ships.find((x) => x.cls === query.fits)?.name ?? "");

  const mounts = $derived(s?.mounts ?? null);
  const mounted = $derived(!!mounts?.known.includes(query.fits));
  let mountsFailed = $state("");
  async function setMounts(on: boolean) {
    switching = true;
    mountsFailed = "";
    try {
      await switchMounts(on, query.fits);
    } catch (e) {
      mountsFailed = (e as Error).message;
    } finally {
      switching = false;
    }
  }

  let switching = $state(false);
  async function set(on: boolean) {
    switching = true;
    failed = "";
    try {
      await switchUex(on, "finder");
      if (!on) {
        picked.id = null;
        query.shop = "";
      }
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
  /** What's on your open lists, for its badges and its place in the Shop group. */
  const listed = $derived(listedIds(shopping.part));
  /** Yours, in the order it was kept: not sorted. */
  const kept = $derived(query.shop === "recent" || query.shop === "lists");
  /** What you viewed is only asked for again when that's what is shown. */
  const asked = $derived(JSON.stringify({ ...query, ids: query.shop === "recent" ? recent.ids : query.shop === "lists" ? listed : [] }));
  let lastAsked = "";
  /** The filters the last answer was for. */
  let answered = "";

  $effect(() => {
    if (!s?.ready) {
      results = null;
      return;
    }
    void s.uex.fetched;
    void recipes;
    void loot;
    void known;
    void mounted;
    void where;
    const next = asked;
    const changed = next !== lastAsked;
    const filters = [query.shop, query.way, query.fits].join("|");
    const typing = changed && lastAsked !== "" && JSON.parse(lastAsked).q !== query.q;
    const stop = new AbortController();
    const timer = setTimeout(
      () => {
        lastAsked = next;
        searchFinder({ ...query }, 0, stop.signal, listed).then(
          (r) => {
            results = r;
            searchFailed = "";
            if (changed) list?.scrollTo({ top: 0 });
            if (filters === answered) return;
            answered = filters;
            // A section picked before the filter, with nothing left in it, would only be empty.
            const next = goOn(r.within, query.section, query.category);
            if (next !== null) section(next);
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
      const next = await searchFinder({ ...query }, from.rows.length, new AbortController().signal, listed);
      // Only when nothing else was asked for meanwhile.
      if (results === from) results = { ...from, total: next.total, rows: [...from.rows, ...next.rows] };
    } catch (e) {
      searchFailed = (e as Error).message;
    } finally {
      more = false;
    }
  }

  const located = $derived(results?.located ?? false);
  const narrowed = $derived(!!(query.q.trim() || query.section || query.way || query.shop || query.fits));
  /** With nothing looked for, the sections to pick from. */
  const browse = $derived(results?.sections?.length ? results.sections : null);
  /** The ones to pick from: only those the filters leave something in. */
  /** A section's categories are only worth showing when there's a choice, or one is picked. */
  const parted = (sec: { name: string; categories: unknown[] }) => sec.categories.length > 1 || (query.section === sec.name && !!query.category);
  const sections = $derived(pickable(results?.within ?? s?.sections ?? [], query.section, query.category));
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
    Object.assign(query, { q: "", section: "", category: "", way: "", shop: "", fits: "" });
  }

  // ---------------------------------------------------------------- the picked item
  let item = $state.raw<FinderItem | null>(null);
  let itemFailed = $state("");
  $effect(() => {
    const id = picked.id;
    void where;
    void s?.uex.fetched;
    void recipes;
    void loot;
    void known;
    void mounts?.known.length;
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
    picked.id = picked.id === id ? null : id;
    if (picked.id) viewed(id);
  }
  function onkeydown(e: KeyboardEvent) {
    if (e.key !== "Escape" || !picked.id || e.defaultPrevented) return;
    // Esc in a search with something in it clears that first, as search fields do.
    if (e.target instanceof HTMLInputElement && e.target.value) return;
    const back = picked.id;
    picked.id = null;
    queueMicrotask(() => untrack(() => list?.querySelector<HTMLElement>(`[data-id="${back}"]`)?.focus()));
  }

  // ---------------------------------------------------------------- how much room there is
  let width = $state(0);
  const single = $derived(phone.on || (width > 0 && width < 700));
  const aside = $derived(!single && width >= 1000);
  /** Adding is Requisitions' to allow (decision 290.6). */
  const adds = $derived(host.may("shopping") && !!host.part("shopping"));
  $effect(() => {
    shopping.part = (host.part("shopping") as ShoppingPart | undefined) ?? null;
  });
  const listShown = $derived(!single || !picked.id);
  // On a phone the filters fold behind a button, which says how many are on.
  let unfolded = $state(false);
  const filtersOn = $derived((query.way ? 1 : 0) + (query.shop ? 1 : 0) + (query.fits ? 1 : 0));

  const SORTS: { id: Sort; label: string }[] = [
    { id: "near", label: "Nearest" },
    { id: "price", label: "Cheapest" },
    { id: "name", label: "A–Z" },
  ];
  const WAYS = $derived<{ id: "" | Get; label: string }[]>([
    { id: "", label: "Any" },
    { id: "buy", label: "Buy" },
    { id: "rent", label: "Rent" },
    ...(recipes || query.way === "craft" ? [{ id: "craft" as const, label: "Craft" }] : []),
    ...(loot || query.way === "loot" ? [{ id: "loot" as const, label: "Loot" }] : []),
  ]);
  /** How + Add puts it on a list: the way that's looked for, else a shop, else what's left. */
  function addBy(r: FinderRow): "craft" | "loot" | undefined {
    if (query.way === "craft" || query.way === "loot") return query.way;
    return r.near ? undefined : r.ways.includes("craft") ? "craft" : "loot";
  }
  const CHIPS: Record<Get, string> = { buy: "Buy", rent: "Rent", craft: "Craft", loot: "Loot" };
  /** The place's name once an answer said it, so the button says where "here" is. */
  const here = $derived(results?.here ?? null);
  const SHOPS = $derived<{ id: Shop; label: string; short: string }[]>([
    { id: "", label: "Everything", short: "Everything" },
    { id: "here", label: here ? `Sold here · ${here}` : "Sold here", short: "Sold here" },
    ...(listed.length || query.shop === "lists" ? [{ id: "lists" as const, label: "On your lists", short: "On lists" }] : []),
    { id: "recent", label: "Recently viewed", short: "Recent" },
  ]);
  const crumb = $derived(
    [
      query.shop || !query.section ? SHOPS.find((x) => x.id === query.shop)?.label : "",
      query.section,
      query.category !== query.section ? query.category : "",
      fitsOn && `Fits ${fitsOn}`,
    ]
      .filter(Boolean)
      .join(" › "),
  );
  const nothing = $derived(
    fitsOn
      ? `Nothing like that is known to go on the ${fitsOn}.`
      : query.shop === "recent" && !recent.ids.length
      ? "Nothing viewed yet. What you open shows here."
      : query.shop === "here" && !located
        ? "Starglance doesn't know where you are right now."
        : query.shop === "here"
          ? "Nothing like that is sold where you are."
          : query.shop === "recent"
            ? "Nothing like that among what you viewed."
            : query.shop === "lists"
              ? "Nothing like that on your open lists."
            : query.way === "craft"
              ? "Nothing like that can be crafted, as far as your game files say."
              : query.way === "loot"
              ? "Nothing like that turns up as loot, as far as your game files say."
              : "Nobody sells anything like that, as far as UEX knows.",
  );
  const chosen = $derived(query.section ? `${query.section}|${query.category}` : "");
</script>

<svelte:window {onkeydown} />

{#snippet filters()}
  <div class="field">
    <span class="label">Get it by</span>
    <Seg label="Get it by" options={WAYS} bind:value={query.way} fill />
  </div>
  {#if fleet.ships.length}
    <div class="field">
      <label class="label" for="finder-fits">Fits my ship</label>
      <select class="set-select" id="finder-fits" bind:value={query.fits}>
        <option value="">Any ship</option>
        {#if yours.length}
          <optgroup label="Yours">{#each yours as x (x.cls)}<option value={x.cls}>{x.name}</option>{/each}</optgroup>
        {/if}
        <optgroup label={yours.length ? "Other ships" : "Ships"}>
          {#each fleet.ships as x (x.cls)}{#if !fleet.yours.includes(x.cls)}<option value={x.cls}>{x.name}</option>{/if}{/each}
        </optgroup>
      </select>
    </div>
  {/if}
{/snippet}

{#snippet off()}
  <Ask
    class="set-btn small"
    label="Switch UEX's prices off"
    question="Stop using UEX's price lists, in every tool, and delete them from this PC?"
    yes="Switch it off"
    onyes={() => set(false)}
  />
  {#if mounts?.on}
    <Ask
      class="set-btn small"
      label="Stop getting ships' mounts"
      question="Stop asking FleetYards for ships' mounts, and delete them from this PC?"
      yes="Stop"
      onyes={() => setMounts(false)}
    />
  {/if}
{/snippet}

<div class="shop" class:single class:page={framed} bind:clientWidth={width} bind:this={root}>
  {#if !s}
    <p class="wait">{failed || (socket === "open" ? "Waiting for the agent…" : view.remote ? "Can't reach the PC." : "Can't reach the agent.")}</p>
  {:else if !s.uex.on}
    <div class="set-page intro">
      <Group title="Market" note="Search ship parts, weapons, armor, and ships, and see where each one is sold or rented, nearest to you first.">
        <Row
          label="Public price lists from UEX"
          hint="Your PC downloads the public price lists of uexcorp.space, a community site where players report prices, and searches them itself. UEX sees your IP address, and that a PC running this version of Starglance took a list. Starglance's maintainers see only totals there, like how many requests were made. Nobody sees what you look for or where you are. Other tools that show prices will use the same lists."
        >
          {#if !view.remote}
            <button type="button" class="set-btn primary" disabled={switching} onclick={() => set(true)}>Switch it on</button>
          {/if}
          {#snippet more()}
            {#if view.remote}<p class="note">You can switch this on at the PC.</p>{/if}
            {#if failed}<p class="set-alert warn">{failed}</p>{/if}
          {/snippet}
        </Row>
      </Group>
    </div>
  {:else if !s.ready}
    <div class="set-page intro">
      <Group title="Market">
        <Row
          label={s.uex.fetching ? "Downloading the price lists…" : "No price lists yet"}
          hint={s.uex.fetching ? "This takes a few seconds." : `${s.uex.error ?? "They haven't been downloaded"}. ${s.uex.refused ? "A newer version can bring them. " : ""}Starglance tries again in a while, when you open the Market.`}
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
        <p class="source note">
          Prices from <a href={UEX_URL} target="_blank" rel="noopener noreferrer">UEX</a>, reported by players{#if s.uex.fetched}. Downloaded {age(s.uex.fetched, now) === "today" ? "today" : `${age(s.uex.fetched, now)} ago`}{/if}.
          {#if s.uex.fetching}Updating…{:else if s.uex.error}<span class="late">{s.uex.error}, so this copy stays for now.{s.uex.refused ? " A newer version can bring new ones." : ""}</span>{/if}
        </p>
        {#if adds}<AddingTo />{/if}
        {#if !aside && !view.remote}{@render off()}{/if}
      </div>
    {/if}

    <div class="cols" class:aside class:open={!!picked.id && !single}>
      {#if aside}
        <nav class="card panel-frame side" aria-label="Sections and filters">
          <div class="field">
            <span class="label">Shop</span>
            {#each SHOPS as x (x.id)}
              <button type="button" class="sec" class:on={query.shop === x.id} aria-pressed={query.shop === x.id} onclick={() => (query.shop = x.id)}
                ><span>{x.label}</span>{#if x.id === "recent" && recent.ids.length}<span class="n num">{recent.ids.length}</span>{:else if x.id === "lists"}<span class="n num">{listed.length}</span>{/if}</button
              >
            {/each}
          </div>
          {@render filters()}
          <div class="field">
            <span class="label">Sections</span>
            <button type="button" class="sec" class:on={!query.section} aria-current={!query.section} onclick={() => section("")}><span>All sections</span></button>
            {#each sections as sec (sec.name)}
              <button
                type="button"
                class="sec"
                class:on={query.section === sec.name && !query.category}
                aria-expanded={parted(sec) ? query.section === sec.name : undefined}
                onclick={() => section(sec.name)}><span>{sec.name}</span><span class="n num">{sec.n}</span></button
              >
              {#if query.section === sec.name && parted(sec)}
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
                  <option value="">All sections</option>
                  {#each sections as sec (sec.name)}
                    <option value="{sec.name}|">{sec.name} ({sec.n})</option>
                    {#if parted(sec)}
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
              {#if !single || unfolded}
                <div class="tight" id="finder-filters">
                  <div class="field">
                    <span class="label">Shop</span>
                    <Seg label="Shop" options={SHOPS.map((x) => ({ id: x.id, label: x.short, title: x.label }))} bind:value={query.shop} fill />
                  </div>
                  {@render filters()}
                </div>
              {/if}
            {/if}
            <div class="row">
              <h2 class="title">{crumb} <span class="muted num" aria-live="polite">{results ? price(results.total) : ""}</span></h2>
              {#if !browse && !kept}<Seg label="Sort by" options={SORTS} bind:value={query.sort} />{/if}
            </div>
            {#if results?.rows.length && !browse && !located && query.sort === "near" && !kept}
              <p class="note">Starglance doesn't know where you are right now, so the lowest price comes first.</p>
            {/if}
            {#if fitsOn}
              {#if mounted}
                <p class="note">
                  What goes on it as it comes, by its mounts from <a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">FleetYards.net</a>. Liveries aren't in it.
                </p>
              {:else if mounts?.fetching === query.fits}
                <p class="note" aria-live="polite">What goes inside it. Getting its mounts from FleetYards.net, for the guns and the rest…</p>
              {:else}
                <p class="note">
                  Only what goes inside it: shields, coolers, power plants, quantum and jump drives.
                  {#if mounts?.on}{mounts.errors[query.fits] ? `${mounts.errors[query.fits]}, so guns, racks and the rest aren't shown.` : ""}{:else if mounts}Guns, racks and the rest need its mounts from <a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">FleetYards.net</a>, a community site. It then sees your IP address and which ships you pick here.{/if}
                </p>
                {#if mounts && !mounts.on}
                  {#if view.remote}<p class="note">You can switch this on at the PC.</p>
                  {:else}<div><button type="button" class="set-btn small" disabled={switching} onclick={() => setMounts(true)}>Get ships' mounts</button></div>{/if}
                {/if}
              {/if}
              {#if mountsFailed}<p class="set-alert warn">{mountsFailed}</p>{/if}
            {/if}
            {#if searchFailed}<p class="set-alert warn">{searchFailed}</p>{/if}
          </div>
          <div class="list" bind:this={list}>
            {#if browse}
              {#each browse as sec (sec.name)}
                <div class="sect">
                  <button type="button" class="item pictured whole" onclick={() => enter(sec.name)}>
                    <SectionTile section={sec.name} />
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
                {@const on = wantedOn(shopping.part, r)}
                <div class="withadd" class:on={picked.id === r.id}>
                  <button type="button" class="item pictured" aria-pressed={picked.id === r.id} data-id={r.id} onclick={() => pick(r.id)}>
                    <SectionTile section={r.section} />
                    <span class="what">
                      <span class="name">{r.name}</span>
                      <span class="sub">{r.category}</span>
                      <span class="sub">{query.way === "loot" && r.loot ? lootLine(r.loot) : r.near ? `${r.near.shop}, ${whereabouts(r.near)}` : r.loot ? lootLine(r.loot) : "Not sold in any shop"}</span>
                      <span class="tags">{#each r.ways as w (w)}<span class="chip waychip {w}">{CHIPS[w]}</span>{/each}{#if on.length}<span class="chip waychip listed" title={on.map((x) => `${x.list}: ${x.amount}`).join(", ")}>On list × {on.reduce((n, x) => n + x.amount, 0)}</span>{/if}</span>
                    </span>
                    {#if r.near}
                      <span class="cost">
                        <span class="price num">{price(r.near.price)}</span>
                        <span class="sub num" class:late={r.near.old}>{age(r.near.t, now)}</span>
                        {#if r.low !== null && r.low < r.near.price}<span class="sub num">from {price(r.low)}</span>{/if}
                      </span>
                    {/if}
                  </button>
                  {#if adds}{@const by = addBy(r)}<button type="button" class="set-btn small" aria-label="Add {r.name}" title={by ? `Add one, to ${by}` : "Add one, from any shop"} onclick={() => addToList({ item: r.id, amount: 1, ...(by ? { way: by } : {}) })}>+ Add</button>{/if}
                </div>
              {:else}
                {#if results}
                  <p class="none">
                    {nothing}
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

      {#if picked.id}
        <section class="card panel-frame detail" aria-label="The picked item">
          <FinderDetail {item} failed={itemFailed} {now} prefs={host.prefs} patch={s.patch} back={single} {adds} way={query.way} onclose={() => (picked.id = null)} />
        </section>
      {/if}
    </div>
    {#if adds}<Said tool={shopping} onundo={(rev) => changeShopping({ action: "undo", rev })} />{/if}
  {/if}
</div>
