<script lang="ts">
  // The Market's page (decision 287.3): a shop's layout. Sections and filters, the results,
  // and the picked item's prices, each scrolling on its own on a big screen; with less room
  // the sections become a list, and on a phone the filters fold away and the picked item
  // takes the page. With nothing looked for it shows the sections (decision 287.6). The agent
  // searches (lib/finder.svelte.ts); only the PC switches it on or off (decision 287.2).
  import { untrack } from "svelte";
  import {
    age,
    days,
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
    searchRows,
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
  import { sayOf, type Said as Words } from "../../../lib/actions/said";
  import { t } from "../../../lib/lang/lang.svelte";
  import { FLEETYARDS_URL, lists, openLists, switchUex, UEX_URL } from "../../../lib/lists.svelte";
  import { lootLine } from "../../../lib/loot";
  import { leftOff } from "../../../lib/leftoff.svelte";
  import { phone } from "../../../lib/phone.svelte";
  import { view } from "../../../lib/remote.svelte";
  import { howMuch, addToList, changeShopping, much, listedIds, shopping, wantedOn, type ShoppingPart } from "../../../lib/shopping.svelte";
  import { beside } from "../../../lib/told";
  import type { ToolHostInfo } from "../../../lib/tools.svelte";
  import { nameSaid } from "../../../lib/twins";
  import Ask from "../../settings/Ask.svelte";
  import Group from "../../settings/Group.svelte";
  import Row from "../../settings/Row.svelte";
  import Seg from "../../settings/Seg.svelte";
  import T from "../../T.svelte";
  import AddingTo from "../shopping/AddingTo.svelte";
  import NameList from "../shopping/NameList.svelte";
  import MountsNote from "../MountsNote.svelte";
  import Said from "../Said.svelte";
  import { commoditySaid } from "../../../lib/commodity";
  import { categorySaid, MATERIALS } from "../../../lib/sections";
  import SectionTile from "../SectionTile.svelte";
  import WayChip from "../WayChip.svelte";
  import FinderDetail from "./FinderDetail.svelte";
  import SellMine from "./SellMine.svelte";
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
  /** What the agent said went wrong, kept as what to say: by its code where the page has the
   * words, and it follows the language. */
  let failed = $state.raw<Words | null>(null);
  /** How many things are crafted: more to find once the PC has read them. */
  const recipes = $derived(s?.recipes ?? 0);
  /** And how many are loot, the same way. */
  const loot = $derived(s?.loot ?? 0);
  const goods = $derived(s?.goods ?? 0);

  // Asked for on opening and when the agent is back. That's also when the PC checks
  // whether its lists are due.
  $effect(() => {
    if (socket !== "open") return;
    openLists("finder").then(
      () => (failed = null),
      (e: unknown) => (failed = sayOf(e)),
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

  let switching = $state(false);
  async function set(on: boolean) {
    switching = true;
    failed = null;
    try {
      await switchUex(on, "finder");
      if (!on) {
        picked.id = null;
        query.shop = "";
      }
    } catch (e) {
      failed = sayOf(e);
    } finally {
      switching = false;
    }
  }

  // ---------------------------------------------------------------- results
  let results = $state.raw<FinderResults | null>(null);
  let searchFailed = $state.raw<Words | null>(null);
  let more = $state(false);
  let list = $state<HTMLElement>();
  /** What's on your open lists, for its badges and its place in the Shop group. */
  const listed = $derived(listedIds(shopping.part));
  /** Yours, in the order it was kept: not sorted. */
  const kept = $derived(query.shop === "recent" || query.shop === "lists" || query.shop === "have");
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
    void [recipes, goods];
    void loot;
    void known;
    void mounted;
    void where;
    const next = asked;
    const changed = next !== lastAsked;
    const filters = [query.shop, query.sell, query.way, query.fits].join("|");
    const typing = changed && lastAsked !== "" && JSON.parse(lastAsked).q !== query.q;
    const stop = new AbortController();
    const timer = setTimeout(
      () => {
        lastAsked = next;
        // The same question again (a price came, you moved) keeps the rows Show more brought.
        searchRows({ ...query }, changed ? PAGE : untrack(() => results?.rows.length ?? PAGE), stop.signal, listed).then(
          (r) => {
            results = r;
            searchFailed = null;
            if (changed) list?.scrollTo({ top: 0 });
            if (filters === answered) return;
            answered = filters;
            // A section picked before the filter, with nothing left in it, would only be empty.
            const next = goOn(r.within, query.section, query.category);
            if (next !== null) section(next);
          },
          (e: Error) => {
            if (e.name !== "AbortError") searchFailed = sayOf(e);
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
      searchFailed = sayOf(e);
    } finally {
      more = false;
    }
  }

  const located = $derived(results?.located ?? false);
  const narrowed = $derived(!!(query.q.trim() || query.section || (query.way && !query.sell) || query.shop || query.fits));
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
  let itemFailed = $state.raw<Words | null>(null);
  $effect(() => {
    const id = picked.id;
    void where;
    void s?.uex.fetched;
    void [recipes, goods];
    void loot;
    void known;
    void mounts?.known.length;
    if (!id) {
      item = null;
      itemFailed = null;
      return;
    }
    const stop = new AbortController();
    finderItem(id, stop.signal).then(
      (i) => {
        item = i;
        itemFailed = null;
      },
      (e: Error) => {
        if (e.name === "AbortError") return;
        item = null;
        itemFailed = sayOf(e);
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
  // Not by its row in what you viewed last: that one is first there now.
  leftOff({ open: () => (single ? picked.id : null), row: (id) => (query.shop === "recent" ? null : root?.querySelector(`[data-id="${CSS.escape(id)}"]`)) });
  // On a phone the filters fold behind a button, which says how many are on.
  let unfolded = $state(false);
  const filtersOn = $derived((query.way && !query.sell ? 1 : 0) + (query.shop ? 1 : 0) + (query.fits ? 1 : 0));

  // (Made while drawing, so their words follow the language.)
  const SORTS = $derived<{ id: Sort; label: string }[]>([
    { id: "near", label: t("market.sort.near") },
    { id: "price", label: query.sell ? t("market.sort.highest") : t("market.sort.price") },
    { id: "name", label: t("market.sort.name") },
  ]);
  const WAYS = $derived<{ id: "" | Get; label: string }[]>([
    { id: "", label: t("market.way.any") },
    { id: "buy", label: t("market.way.buy") },
    { id: "rent", label: t("market.way.rent") },
    ...(recipes || query.way === "craft" ? [{ id: "craft" as const, label: t("market.way.craft") }] : []),
    ...(loot || query.way === "loot" ? [{ id: "loot" as const, label: t("market.way.loot") }] : []),
  ]);
  /** What you have, in place of the results: to sell only (535.1). */
  const mine = $derived(!!query.sell && query.shop === "have" && !!host.part("cargo"));
  function turn(side: string) {
    query.sell = side === "sell";
    if (!query.sell && query.shop === "have") query.shop = "";
  }
  /** What's looked for: where to get things, or where to sell them (532.1). */
  const SIDES = $derived([
    { id: "buy", label: t("market.way.buy") },
    { id: "sell", label: t("market.way.sell") },
  ]);
  /** How + Add puts it on a list: the way that's looked for, else a shop, else what's left. */
  function addBy(r: FinderRow): "craft" | "loot" | undefined {
    if (query.way === "craft" || query.way === "loot") return query.way;
    return r.near ? undefined : r.ways.includes("craft") ? "craft" : "loot";
  }
  /** The place's name once an answer said it, so the button says where "here" is. */
  const here = $derived(results?.here ?? null);
  const SHOPS = $derived<{ id: Shop; label: string; short: string }[]>([
    { id: "", label: t("market.shop.all"), short: t("market.shop.all") },
    query.sell
      ? { id: "here", label: here ? t("market.shop.sell_here_at", { place: here }) : t("market.shop.sell_here"), short: t("market.shop.sell_here") }
      : { id: "here", label: here ? t("market.shop.here_at", { place: here }) : t("market.shop.here"), short: t("market.shop.here") },
    ...(query.sell && host.part("cargo") ? [{ id: "have" as const, label: t("market.shop.have"), short: t("market.shop.have") }] : []),
    ...(listed.length || query.shop === "lists" ? [{ id: "lists" as const, label: t("market.shop.lists"), short: t("market.shop.lists_short") }] : []),
    { id: "recent", label: t("market.shop.recent"), short: t("market.shop.recent_short") },
  ]);
  const crumb = $derived(
    [
      query.shop || !query.section ? SHOPS.find((x) => x.id === query.shop)?.label : "",
      query.section,
      query.category !== query.section ? categorySaid(query.section, query.category) : "",
      fitsOn && t("market.crumb.fits", { ship: fitsOn }),
    ]
      .filter(Boolean)
      .join(" › "),
  );
  const nothing = $derived(
    fitsOn
      ? t("market.none.fits", { ship: fitsOn })
      : query.shop === "recent" && !recent.ids.length
      ? t("market.none.recent_empty")
      : query.shop === "here" && !located
        ? t("market.none.unlocated")
        : query.shop === "here"
          ? query.sell
            ? t("market.none.sell_here")
            : t("market.none.here")
          : query.shop === "recent"
            ? t("market.none.recent")
            : query.shop === "lists"
              ? t("market.none.lists")
            : query.sell
              ? t("market.none.sell")
            : query.way === "craft"
              ? t("market.none.craft")
              : query.way === "loot"
              ? t("market.none.loot")
              : t("market.none.sold"),
  );
  /** Why the last download failed, in the agent's sentence: by its code where the page has the
   * words (`lists.uex_busy`), else as it came. It starts the page's own sentence, so it has no
   * full stop of its own. */
  const uexError = $derived(beside(s?.uex, "error"));
  /** It, as the start of a sentence: without a full stop, should one come with it. */
  const uexSaid = () => (uexError?.() ?? "").trim().replace(/[.。]$/u, "");
  /** Why there are no price lists yet. */
  const noLists = $derived.by(() => {
    const tool = t("tool.finder.name");
    const error = uexSaid();
    if (error) return s?.uex.refused ? t("market.lists.failed_hint_newer", { error, tool }) : t("market.lists.failed_hint", { error, tool });
    return s?.uex.refused ? t("market.lists.none_hint_newer", { tool }) : t("market.lists.none_hint", { tool });
  });
  const chosen = $derived(query.section ? `${query.section}|${query.category}` : "");
</script>

<svelte:window {onkeydown} />

{#snippet filters()}
  {#if !query.sell}<div class="field">
    <span class="label">{t("market.way.label")}</span>
    <Seg label={t("market.way.label")} options={WAYS} bind:value={query.way} fill />
  </div>{/if}
  {#if fleet.ships.length}
    <div class="field">
      <label class="label" for="finder-fits">{t("market.fits.label")}</label>
      <select class="set-select" id="finder-fits" bind:value={query.fits}>
        <option value="">{t("market.fits.any")}</option>
        {#if yours.length}
          <optgroup label={t("market.fits.yours")}>{#each yours as x (x.cls)}<option value={x.cls}>{x.name}</option>{/each}</optgroup>
        {/if}
        <optgroup label={yours.length ? t("market.fits.others") : t("market.fits.ships")}>
          {#each fleet.ships as x (x.cls)}{#if !fleet.yours.includes(x.cls)}<option value={x.cls}>{x.name}</option>{/if}{/each}
        </optgroup>
      </select>
    </div>
  {/if}
{/snippet}

{#snippet off()}
  <Ask
    class="set-btn small"
    label={t("market.uex.off_label")}
    question={t("market.uex.off_ask")}
    yes={t("market.uex.off")}
    onyes={() => set(false)}
  />
{/snippet}

<div class="shop panels" class:single class:page={framed} bind:clientWidth={width} bind:this={root}>
  {#if !s}
    <p class="wait">{failed?.() || (socket === "open" ? t("market.wait.agent") : view.remote ? t("market.wait.no_pc") : t("market.wait.no_agent"))}</p>
  {:else if !s.uex.on}
    <div class="set-page intro">
      <Group title={t("tool.finder.name")} note={t("market.intro.note")}>
        <Row label={t("market.uex.label")} hint={t("market.uex.hint")}>
          {#if !view.remote}
            <button type="button" class="set-btn primary" disabled={switching} onclick={() => set(true)}>{t("market.uex.on")}</button>
          {/if}
          {#snippet more()}
            {#if view.remote}<p class="note">{t("market.uex.at_pc")}</p>{/if}
            {#if failed}<p class="set-alert warn">{failed()}</p>{/if}
          {/snippet}
        </Row>
      </Group>
    </div>
  {:else if !s.ready}
    <div class="set-page intro">
      <Group title={t("tool.finder.name")}>
        <Row label={s.uex.fetching ? t("market.lists.fetching") : t("market.lists.none")} hint={s.uex.fetching ? t("market.lists.fetching_hint") : noLists}>
          {#if !view.remote}<button type="button" class="set-btn" disabled={switching} onclick={() => set(false)}>{t("market.uex.off")}</button>{/if}
        </Row>
      </Group>
    </div>
  {:else}
    {#if listShown}
      <div class="bar">
        <Seg label={t("market.side.label")} options={SIDES} value={query.sell ? "sell" : "buy"} onchange={turn} />
        <input
          class="set-input search"
          type="search"
          placeholder={t("market.search")}
          aria-label={t("market.search")}
          autocomplete="off"
          spellcheck="false"
          bind:value={query.q}
        />
        <p class="source note">
          <T id={!s.uex.fetched ? "market.source.plain" : days(s.uex.fetched, now) < 1 ? "market.source.today" : "market.source.ago"} values={{ age: s.uex.fetched ? age(s.uex.fetched, now) : "" }}>
            {#snippet a(words: string)}<a href={UEX_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}
          </T>
          {#if s.uex.fetching}{t("market.source.updating")}{:else if uexError}<span class="late">{s.uex.refused ? t("market.source.late_newer", { error: uexSaid() }) : t("market.source.late", { error: uexSaid() })}</span>{/if}
        </p>
        {#if adds}<AddingTo />{/if}
        {#if !aside && !view.remote}{@render off()}{/if}
      </div>
    {/if}

    <div class="cols panels" class:aside class:open={!!picked.id && !single}>
      {#if aside}
        <nav class="card panel-frame side" aria-label={t("market.filters.aria")}>
          <div class="field">
            <span class="label">{t("market.shop.label")}</span>
            {#each SHOPS as x (x.id)}
              <button type="button" class="sec" class:on={query.shop === x.id} aria-pressed={query.shop === x.id} onclick={() => (query.shop = x.id)}
                ><span>{x.label}</span>{#if x.id === "recent" && recent.ids.length}<span class="n num">{recent.ids.length}</span>{:else if x.id === "lists"}<span class="n num">{listed.length}</span>{/if}</button
              >
            {/each}
          </div>
          {@render filters()}
          <div class="field">
            <span class="label">{t("market.sections.label")}</span>
            <button type="button" class="sec" class:on={!query.section} aria-current={!query.section} onclick={() => section("")}><span>{t("market.sections.all")}</span></button>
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
                    ><span>{categorySaid(sec.name, c.name)}</span><span class="n num">{c.n}</span></button
                  >
                {/each}
              {/if}
            {/each}
          </div>
          {#if !view.remote}<div class="off">{@render off()}</div>{/if}
        </nav>
      {/if}

      {#if listShown}
        <section class="card panel-frame results" aria-label={t("market.results.aria")}>
          <div class="head">
            {#if !aside}
              <div class="pickers">
                <select class="set-select" aria-label={t("market.sections.pick")} value={chosen} onchange={(e) => section(...(e.currentTarget.value.split("|") as [string, string?]))}>
                  <option value="">{t("market.sections.all")}</option>
                  {#each sections as sec (sec.name)}
                    <option value="{sec.name}|">{sec.name} ({sec.n})</option>
                    {#if parted(sec)}
                      {#each sec.categories as c (c.name)}<option value="{sec.name}|{c.name}">&nbsp;&nbsp;{categorySaid(sec.name, c.name)} ({c.n})</option>{/each}
                    {/if}
                  {/each}
                </select>
                {#if single}
                  <button type="button" class="set-btn fold" class:on={filtersOn > 0} aria-expanded={unfolded} aria-controls="finder-filters" onclick={() => (unfolded = !unfolded)}
                    >{filtersOn ? t("market.filters.fold_on", { n: filtersOn }) : t("market.filters.fold")}</button
                  >
                {/if}
              </div>
              {#if !single || unfolded}
                <div class="tight" id="finder-filters">
                  <div class="field">
                    <span class="label">{t("market.shop.label")}</span>
                    <Seg label={t("market.shop.label")} options={SHOPS.map((x) => ({ id: x.id, label: x.short, title: x.label }))} bind:value={query.shop} fill />
                  </div>
                  {@render filters()}
                </div>
              {/if}
            {/if}
            <div class="row">
              <h2 class="title">{crumb} <span class="muted num" aria-live="polite">{results && !mine ? price(results.total) : ""}</span></h2>
              {#if !mine && !browse && !kept}<Seg label={t("market.sort.label")} options={SORTS} bind:value={query.sort} />{/if}
            </div>
            {#if results?.rows.length && !browse && !located && query.sort === "near" && !kept}
              <p class="note">{t("market.note.unlocated")}</p>
            {/if}
            {#if fitsOn}
              {#if mounted}
                <p class="note">
                  <T id="market.mounts.note.known">{#snippet a(words: string)}<a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T>
                </p>
              {:else}<MountsNote cls={query.fits} prefs={host.prefs} {mounts} goes />{/if}
            {/if}
            {#if searchFailed}<p class="set-alert warn">{searchFailed()}</p>{/if}
          </div>
          <div class="list" bind:this={list}>
            {#if mine}
              <SellMine part={host.part("cargo")} rev={`${JSON.stringify(where)} ${s.uex.fetched} ${goods}`} q={query.q} patch={s.patch} {now} picked={picked.id} onpick={pick} />
            {:else if browse}
              {#each browse as sec (sec.name)}
                <div class="sect">
                  <button type="button" class="item pictured whole" onclick={() => enter(sec.name)}>
                    <SectionTile section={sec.name} />
                    <span class="what">
                      <span class="name">{sec.name}</span>
                      {#if single && sec.categories.length > 1}<span class="sub">{sec.categories.map((c) => categorySaid(sec.name, c.name)).join(", ")}</span>{/if}
                    </span>
                    <span class="sub num">{price(sec.n)}</span>
                  </button>
                  {#if !single && sec.categories.length > 1}
                    <div class="cats">
                      {#each sec.categories as c (c.name)}
                        <button type="button" class="set-btn small" onclick={() => enter(sec.name, c.name)}>{categorySaid(sec.name, c.name)} <span class="muted num">{price(c.n)}</span></button>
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
                      <span class="name">{nameSaid(r.name, categorySaid(r.section, r.category), r.twin)}</span>
                      <span class="sub">{r.section === MATERIALS ? commoditySaid(r.category, r.piece ? "piece" : r.form) : r.category}</span>
                      <span class="sub">{query.way === "loot" && !query.sell && r.loot ? lootLine(r.loot) : r.near ? t("market.offer.at", { shop: r.near.shop, where: whereabouts(r.near) }) : r.loot ? lootLine(r.loot) : t("market.row.unsold")}</span>
                      <span class="tags">{#each query.sell ? [] : r.ways as w (w)}<WayChip way={w} word={t(`market.way.${w}`)} />{/each}{#if on.length}<span class="chip waychip listed" title={on.map((x) => t("market.row.listed_on", { list: x.list, n: much(x.amount, x.unit) })).join(", ")}>{t("market.row.listed", { n: howMuch(on) })}</span>{/if}</span>
                    </span>
                    {#if r.near}
                      <span class="cost">
                        <span class="price num">{price(r.near.price)}</span>
                        {#if r.section === MATERIALS}<span class="sub">{r.near.box ? t("market.scu.per") : t("market.each")}</span>{/if}
                        <span class="sub num" class:late={r.near.old}>{age(r.near.t, now)}</span>
                        {#if r.low !== null && r.low < r.near.price}<span class="sub num">{t("market.row.from", { price: price(r.low) })}</span>{/if}
                        {#if r.high != null && r.high > r.near.price}<span class="sub num">{t("market.row.up_to", { price: price(r.high) })}</span>{/if}
                      </span>
                    {/if}
                  </button>
                  {#if query.sell}<!-- a list is for what to get -->{:else if adds && r.section === MATERIALS}<button type="button" class="set-btn small" aria-label={t("market.add.label", { name: r.name })} title={r.piece ? null : t("market.scu.add_one")} onclick={() => addToList({ item: r.id, amount: 1 })}>{t("market.add.button")}</button>{:else if adds}{@const by = addBy(r)}<button type="button" class="set-btn small" aria-label={t("market.add.label", { name: r.name })} title={by === "craft" ? t("market.add.craft_title") : by === "loot" ? t("market.add.loot_title") : t("market.add.shop_title")} onclick={() => addToList({ item: r.id, amount: 1, ...(by ? { way: by } : {}) })}>{t("market.add.button")}</button>{/if}
                </div>
              {:else}
                {#if results}
                  <p class="none">
                    {nothing}
                    {#if narrowed}<button type="button" class="set-btn small" onclick={clear}>{t("market.none.clear")}</button>{/if}
                  </p>
                {/if}
              {/each}
              {#if results && results.rows.length < results.total}
                <div class="more">
                  <button type="button" class="set-btn" disabled={more} onclick={showMore}>{t("market.more", { n: String(Math.min(PAGE, results.total - results.rows.length)) })}</button>
                </div>
              {/if}
            {/if}
          </div>
        </section>
      {/if}

      {#if picked.id}
        <section class="card panel-frame detail" aria-label={t("market.item.aria")}>
          <FinderDetail {item} failed={itemFailed} {now} prefs={host.prefs} patch={s.patch} back={single} {adds} way={query.way} selling={query.sell} onclose={() => (picked.id = null)} />
        </section>
      {/if}
    </div>
    {#if adds && shopping.naming}<NameList />{/if}
    {#if adds}<Said tool={shopping} onundo={(rev) => changeShopping({ action: "undo", rev })} />{/if}
  {/if}
</div>
